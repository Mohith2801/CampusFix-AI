"""CampusFix conversation agent: a small, explicit state machine.

Division of labour (the main design decision):
  * The LLM only *understands* (one JSON-extraction call per turn) and optionally
    *phrases* follow-up questions.
  * Plain Python decides what happens next, owns all slots, runs duplicate detection,
    creates the ticket, and writes every sentence that states a fact (ticket ID,
    status, success/failure) from templates.
So the model can never claim a ticket exists that doesn't.

Stages:  collecting -> [confirm_duplicate] -> confirm_submit -> (ticket) -> collecting
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

from agent import issue_classifier as ic
from agent import llm
from agent import ticket_manager as tm
from agent.templates import render

log = logging.getLogger("campusfix.agent")

COLLECTING = "collecting"
CONFIRM_DUPLICATE = "confirm_duplicate"
CONFIRM_SUBMIT = "confirm_submit"
MAX_ASKS = 2  # ask for any single missing slot at most this many times, then move on
URGENCY_RANK = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}


@dataclass
class AgentReply:
    text: str
    lang: str = "en"
    action: str = ""
    ticket_id: Optional[str] = None
    ticket_created: bool = False
    degraded: bool = False  # True if the LLM failed and rules were used instead


@dataclass
class ConversationState:
    stage: str = COLLECTING
    category: Optional[str] = None
    summary: Optional[str] = None
    summary_te: Optional[str] = None
    issue_clear: bool = False
    clarify_options: list = field(default_factory=list)
    block: Optional[str] = None
    room: Optional[str] = None
    urgency: Optional[str] = None
    original_texts: list = field(default_factory=list)
    asked: dict = field(default_factory=lambda: {"detail": 0, "block": 0, "room": 0})
    duplicate_ticket_id: Optional[str] = None
    skip_duplicate_check: bool = False
    safety_flag: bool = False
    safety_notified: bool = False
    lang: str = "en"
    last_ticket_id: Optional[str] = None
    history: list = field(default_factory=list)


class ConversationAgent:
    def __init__(self, extractor: Optional[Callable] = None, phraser: Optional[Callable] = None,
                 db_path: Optional[str] = None, reply_language: str = "auto",
                 simulate_db_failure: bool = False):
        self.extractor = extractor or llm.extract
        self.phraser = phraser or llm.phrase
        self.db_path = db_path
        self.reply_language = reply_language  # "auto" | "en" | "te"
        self.simulate_db_failure = simulate_db_failure
        self.state = ConversationState()

    # ------------------------------------------------------------------ public
    def reset(self) -> None:
        self.state = ConversationState(lang=self.state.lang)

    def snapshot(self) -> dict:
        s = self.state
        expecting = {
            COLLECTING: "details of the problem (what, which block, which room)",
            CONFIRM_DUPLICATE: "yes/no: is it the same problem as the existing ticket (yes = add to it)",
            CONFIRM_SUBMIT: "yes/no confirmation of the ticket summary, or corrections",
        }[s.stage]
        return {"stage": s.stage, "expecting": expecting, "category": s.category, "summary": s.summary,
                "block": s.block, "room": s.room, "urgency": s.urgency, "last_ticket_id": s.last_ticket_id}

    def handle(self, user_text: str) -> AgentReply:
        user_text = (user_text or "").strip()
        if not user_text:
            return self._reply("not_understood", action="empty")
        ext, degraded = self._extract(user_text)
        self._update_language(ext, user_text)
        if ic.detect_safety(user_text):
            self.state.safety_flag = True
        self.state.history.append(("user", user_text))
        reply = self._route(user_text, ext)
        reply.degraded = degraded
        self.state.history.append(("assistant", reply.text))
        return reply

    # --------------------------------------------------------------- internals
    @property
    def reply_lang(self) -> str:
        if self.reply_language in ("en", "te"):
            return self.reply_language
        return "te" if self.state.lang in ("te", "mixed") else "en"

    def _reply(self, key: str, action: str = "", **kw) -> AgentReply:
        return self._finish(render(key, self.reply_lang, **kw), action or key)

    def _finish(self, text: str, action: str, **extra) -> AgentReply:
        s = self.state
        if s.safety_flag and not s.safety_notified and action.startswith(("ask", "confirm")):
            text = render("safety", self.reply_lang) + " " + text
            s.safety_notified = True
        return AgentReply(text=text, lang=self.reply_lang, action=action, **extra)

    def _extract(self, text: str) -> tuple[dict, bool]:
        try:
            raw = self.extractor(text, self.snapshot(), self.state.history[-6:])
            ext, degraded = ic.normalize_extraction(raw), False
        except Exception as exc:
            log.warning("LLM extraction failed (%s); using rule-based fallback", exc)
            ext, degraded = ic.normalize_extraction(ic.rule_based_extract(text, self.state.stage)), True
        regex_id = ic.find_ticket_id(text)  # regex beats the LLM for IDs
        if regex_id:
            ext["ticket_id"] = regex_id
        return ext, degraded

    def _update_language(self, ext: dict, text: str) -> None:
        detected = ic.detect_language(text)
        if detected == "te":
            self.state.lang = "te"
        elif len(ic.tokenize(text)) >= 3:
            lang = "mixed" if detected == "mixed" else (ext["language"] or detected)
            if lang in ("en", "te", "mixed"):
                self.state.lang = lang

    # ----------------------------------------------------------------- routing
    def _route(self, text: str, ext: dict) -> AgentReply:
        s = self.state
        intent = ext["intent"]
        if intent == "check_status" or (ext["ticket_id"] and intent not in ("confirm", "deny")):
            return self._status(ext)
        if intent == "cancel":
            self._reset_draft()
            return self._reply("cancelled")
        if s.stage == CONFIRM_DUPLICATE:
            return self._on_duplicate_answer(text, ext)
        if s.stage == CONFIRM_SUBMIT:
            return self._on_submit_answer(text, ext)
        return self._collect(text, ext)

    def _collect(self, text: str, ext: dict) -> AgentReply:
        s = self.state
        intent = ext["intent"]
        if intent in ("greeting", "thanks") and not (s.category or s.summary or ext["category"] or ext["issue_summary"]):
            return self._reply(intent)
        if intent in ("confirm", "deny") and not (s.category or s.summary):
            return self._reply("not_understood")
        self._merge(text, ext)
        if not (s.category or s.summary):
            return self._reply("not_understood")
        return self._advance()

    def _slots(self) -> tuple:
        s = self.state
        return (s.category, s.summary, tm.normalize_block(s.block), tm.normalize_room(s.room))

    def _merge(self, text: str, ext: dict) -> None:
        s = self.state
        degraded_like = ext["category"] is None and ext["block"] is None and ext["room"] is None
        s.original_texts.append(text)
        if ext["category"]:
            s.category = ext["category"]
        elif not s.category:
            s.category = ic.classify_category(text)
        if ext["issue_summary"]:
            s.summary = ext["issue_summary"]
        if ext["issue_summary_te"]:
            s.summary_te = ext["issue_summary_te"]
        if ext["issue_clear"] is not None:
            s.issue_clear = ext["issue_clear"]
        if ext["clarify_options"]:
            s.clarify_options = ext["clarify_options"]
        block, room = ext["block"], ext["room"]
        if not block and (s.asked["block"] > 0 or degraded_like):
            block = ic.extract_block(text)
        if not room:
            room = ic.extract_room(text, bare_ok=s.asked["room"] > 0 and bool(s.block or block))
        if block:
            s.block = block
        if room:
            s.room = room
        urgency = ext["urgency"] or ic.classify_urgency(" ".join(s.original_texts))
        best = max(filter(None, [s.urgency, urgency]), key=lambda u: URGENCY_RANK[u])
        s.urgency = "Critical" if s.safety_flag else best

    def _advance(self) -> AgentReply:
        """Decide the next move once slots have been updated."""
        s = self.state
        needs = []
        if not (s.category and s.summary and s.issue_clear) and s.asked["detail"] < MAX_ASKS:
            needs.append("detail")
        if not tm.normalize_block(s.block) and s.asked["block"] < MAX_ASKS:
            needs.append("block")
        if not tm.normalize_room(s.room) and s.asked["room"] < MAX_ASKS:
            needs.append("room")
        if needs:
            for n in needs:
                s.asked[n] += 1
            return self._ask(needs)
        return self._after_collection()

    def _ask(self, needs: list) -> AgentReply:
        s = self.state
        options = s.clarify_options or ic.DEFAULT_OPTIONS.get(s.category or "Other", [])
        directive = {"needs": needs, "summary": s.summary_te if self.reply_lang == "te" and s.summary_te else s.summary,
                     "options": options if "detail" in needs else []}
        text = None
        try:
            text = self.phraser(directive, self.reply_lang)
        except Exception as exc:
            log.info("phraser unavailable (%s); using template", exc)
        if not text:
            text = self._template_question(needs, directive["summary"], options)
        return self._finish(text, "ask:" + ",".join(needs))

    def _template_question(self, needs: list, summary: Optional[str], options: list) -> str:
        lang = self.reply_lang
        parts = []
        if summary:
            parts.append(render("understood", lang, summary=summary))
        if "detail" in needs:
            parts.append(render("ask_detail_opts", lang, options=", ".join(options)) if options
                         else render("ask_detail", lang))
        if "block" in needs and "room" in needs:
            parts.append(render("ask_block_room", lang))
        elif "block" in needs:
            parts.append(render("ask_block", lang))
        elif "room" in needs:
            parts.append(render("ask_room", lang))
        return "".join(parts).strip()

    # --------------------------------------------------------------- drafting
    def _draft(self) -> tm.TicketDraft:
        s = self.state
        joined = " | ".join(s.original_texts)
        return tm.TicketDraft(
            category=s.category or "Other",
            summary=s.summary or joined[:160] or "Issue reported by voice",
            summary_te=s.summary_te,
            block=tm.normalize_block(s.block) or tm.NOT_PROVIDED,
            room=tm.normalize_room(s.room) or tm.NOT_PROVIDED,
            urgency=s.urgency or ic.classify_urgency(joined),
            language=s.lang,
            original_text=joined,
        )

    def _display_summary(self, d: tm.TicketDraft) -> str:
        return d.summary_te if self.reply_lang == "te" and d.summary_te else d.summary

    def _after_collection(self) -> AgentReply:
        s = self.state
        draft = self._draft()
        if not s.skip_duplicate_check:
            try:
                dup = tm.find_possible_duplicate(draft, self.db_path)
            except Exception as exc:  # duplicate check is best-effort
                log.warning("duplicate check failed: %s", exc)
                dup = None
            if dup:
                s.stage = CONFIRM_DUPLICATE
                s.duplicate_ticket_id = dup.ticket_id
                return self._reply("duplicate", action="duplicate_found", tid=dup.ticket_id,
                                   summary=dup.summary_te if self.reply_lang == "te" and dup.summary_te else dup.summary,
                                   status=dup.status)
        return self._confirm_summary(draft)

    def _confirm_summary(self, draft: Optional[tm.TicketDraft] = None) -> AgentReply:
        draft = draft or self._draft()
        self.state.stage = CONFIRM_SUBMIT
        return self._reply("confirm_summary", action="confirm_summary", summary=self._display_summary(draft),
                           block=draft.block, room=draft.room, urgency=draft.urgency)

    # --------------------------------------------------- confirmation stages
    def _on_duplicate_answer(self, text: str, ext: dict) -> AgentReply:
        s = self.state
        if ext["intent"] == "confirm":
            tid = s.duplicate_ticket_id
            try:
                tm.add_me_too(tid, text, self.db_path)
            except Exception as exc:
                log.error("could not merge into %s: %s", tid, exc)
                return self._reply("merge_failed", action="merge_failed", tid=tid)
            s.last_ticket_id = tid
            self._reset_draft()
            return self._reply("merged", action="merged", tid=tid)
        if ext["intent"] == "deny":
            s.skip_duplicate_check = True
            return self._confirm_summary()
        return self._reply("duplicate", action="duplicate_found", tid=s.duplicate_ticket_id,
                           summary=self._existing_summary(), status=self._existing_status())

    def _existing_ticket(self):
        try:
            return tm.get_ticket(self.state.duplicate_ticket_id, self.db_path)
        except Exception:
            return None

    def _existing_summary(self) -> str:
        t = self._existing_ticket()
        return t.summary if t else "a similar issue"

    def _existing_status(self) -> str:
        t = self._existing_ticket()
        return t.status if t else "Open"

    def _on_submit_answer(self, text: str, ext: dict) -> AgentReply:
        s = self.state
        corrected = False
        if ext["intent"] == "confirm":
            # "yes, but room 205" must not be silently filed with the old room
            for new, old, norm in ((ext["block"], s.block, tm.normalize_block), (ext["room"], s.room, tm.normalize_room)):
                if new and norm(new) != norm(old):
                    corrected = True
        else:
            before = self._slots()
            self._merge(text, ext)
            corrected = self._slots() != before
        if corrected:
            if ext["intent"] == "confirm":
                self._merge(text, ext)
            s.stage = COLLECTING
            s.skip_duplicate_check = False
            return self._advance()
        if ext["intent"] == "confirm":
            return self._create_ticket()
        if ext["intent"] == "deny":
            s.stage = COLLECTING
            return self._reply("what_to_change")
        return self._confirm_summary()

    def _create_ticket(self) -> AgentReply:
        s = self.state
        draft = self._draft()
        try:
            ticket = tm.create_ticket(draft, self.db_path, simulate_failure=self.simulate_db_failure)
        except Exception as exc:  # TicketCreationError or anything unexpected
            log.error("ticket creation failed: %s", exc)
            # stay in CONFIRM_SUBMIT: a later "yes" retries; the draft is kept
            return self._reply("ticket_failed", action="ticket_failed")
        s.last_ticket_id = ticket.ticket_id
        text = render("ticket_created", self.reply_lang, tid=ticket.ticket_id, summary=self._display_summary(draft),
                      block=ticket.block, room=ticket.room, urgency=ticket.urgency)
        self._reset_draft()
        return self._finish(text, "ticket_created", ticket_id=ticket.ticket_id, ticket_created=True)

    # ------------------------------------------------------------------ status
    def _status(self, ext: dict) -> AgentReply:
        tid = ext["ticket_id"] or self.state.last_ticket_id
        if not tid:
            return self._reply("ask_ticket_id", action="ask_ticket_id")
        try:
            t = tm.get_ticket(tid, self.db_path)
        except Exception as exc:
            log.error("status lookup failed: %s", exc)
            return self._reply("status_error", action="status_error")
        if t is None:
            return self._reply("status_not_found", action="status_not_found")
        summary = t.summary_te if self.reply_lang == "te" and t.summary_te else t.summary
        note = render("status_note", self.reply_lang, note=t.admin_note) if t.admin_note else ""
        return self._reply("status", action="status", tid=t.ticket_id, status=t.status, summary=summary, note=note)

    def _reset_draft(self) -> None:
        old = self.state
        self.state = ConversationState(lang=old.lang, last_ticket_id=old.last_ticket_id, history=old.history)
