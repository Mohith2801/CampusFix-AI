"""Ticket business logic: normalisation, duplicate detection, safe creation.

Key rule: create_ticket() only returns after the row has been written AND read
back. If anything fails it raises TicketCreationError, and the conversation layer
must then tell the student the complaint was NOT registered.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from database import db
from database.db import Ticket

NOT_PROVIDED = "Not provided"
DUPLICATE_WINDOW_DAYS = 7
SAME_ROOM_SIMILARITY = 0.34     # same block + room + category: little overlap needed
SAME_BLOCK_SIMILARITY = 0.80    # same block, different room: must be nearly identical

_STOP = {
    "not", "no", "working", "work", "works", "is", "are", "the", "a", "an", "in", "at",
    "of", "my", "our", "room", "block", "hostel", "problem", "issue", "since", "from",
    "for", "to", "and", "with", "it", "there", "has", "have", "been", "be", "please",
    "broken", "stopped", "fault", "faulty", "properly", "completely", "yesterday",
    "today", "morning", "night", "days", "day", "again", "very", "too",
}


class TicketCreationError(Exception):
    """Raised when a ticket could not be durably stored."""


@dataclass
class TicketDraft:
    category: str
    summary: str
    block: str
    room: str
    urgency: str
    language: str = "en"
    original_text: str = ""
    summary_te: Optional[str] = None


def normalize_block(value: Optional[str]) -> str:
    if not value:
        return ""
    s = str(value).strip().lower()
    if s == NOT_PROVIDED.lower():
        return ""
    s = re.sub(r"\b(hostel|block|blk|building|bhavan|wing)\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s.upper()


def normalize_room(value: Optional[str]) -> str:
    if not value:
        return ""
    s = str(value).strip().lower()
    if s == NOT_PROVIDED.lower():
        return ""
    s = re.sub(r"\b(room|rm|no|number|num)\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s.upper()


def _subject_tokens(text: str) -> set[str]:
    toks = re.findall(r"[\w\u0C00-\u0C7F]+", (text or "").lower())
    return {t for t in toks if t not in _STOP}


def _similarity(a: str, b: str) -> float:
    ta, tb = _subject_tokens(a), _subject_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def find_possible_duplicate(draft: TicketDraft, db_path: Optional[str] = None) -> Optional[Ticket]:
    block = normalize_block(draft.block)
    if not block:
        return None  # without a location we cannot say anything useful
    room = normalize_room(draft.room)
    since = (datetime.now(timezone.utc) - timedelta(days=DUPLICATE_WINDOW_DAYS)).isoformat(timespec="seconds")
    for t in db.open_tickets_for(draft.category, block, since, db_path):
        sim = _similarity(draft.summary, t.summary)
        same_room = bool(room) and room == normalize_room(t.room)
        if (same_room and sim >= SAME_ROOM_SIMILARITY) or sim >= SAME_BLOCK_SIMILARITY:
            return t
    return None


def create_ticket(draft: TicketDraft, db_path: Optional[str] = None,
                  simulate_failure: bool = False) -> Ticket:
    if simulate_failure or os.getenv("CAMPUSFIX_SIMULATE_DB_FAILURE") == "1":
        raise TicketCreationError("Simulated database failure")
    try:
        ticket = db.insert_ticket(
            {
                "category": draft.category,
                "summary": draft.summary,
                "summary_te": draft.summary_te,
                "block": normalize_block(draft.block) or NOT_PROVIDED,
                "room": normalize_room(draft.room) or NOT_PROVIDED,
                "urgency": draft.urgency,
                "language": draft.language,
                "original_text": draft.original_text,
            },
            db_path,
        )
        verified = db.get_ticket(ticket.ticket_id, db_path)  # read-back from a fresh connection
    except Exception as exc:  # sqlite errors, disk full, locked DB, ...
        raise TicketCreationError(str(exc)) from exc
    if verified is None or verified.ticket_id != ticket.ticket_id:
        raise TicketCreationError("Ticket was not found after writing")
    return verified


def get_ticket(ticket_id: str, db_path: Optional[str] = None) -> Optional[Ticket]:
    return db.get_ticket(ticket_id, db_path)


def add_me_too(ticket_id: str, text: str, db_path: Optional[str] = None) -> None:
    if not db.increment_reports(ticket_id, text, db_path):
        raise TicketCreationError(f"Ticket {ticket_id} not found")
