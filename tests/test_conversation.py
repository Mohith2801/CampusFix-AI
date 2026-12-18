"""Scripted conversations with a fake LLM, covering the five scenarios from the brief."""
import pytest

from agent import llm
from agent.conversation import ConversationAgent
from database import db


def make_agent(tmp_path, script, **kw):
    """script: {user text: partial extraction dict}. Unknown text -> intent 'other'."""
    def extractor(text, snapshot, history):
        return script.get(text, {"intent": "other"})
    return ConversationAgent(extractor=extractor, phraser=lambda d, lang: None,
                             db_path=str(tmp_path / "t.db"), **kw)


FAN = {"intent": "report_issue", "category": "Electrical", "issue_summary": "Ceiling fan not working",
       "issue_clear": True, "user_language": "mixed"}
LOC = {"intent": "report_issue", "block": "B", "room": "204"}
YES = {"intent": "confirm"}
NO = {"intent": "deny"}


def file_fan_ticket(agent):
    agent.handle("fan")
    agent.handle("loc")
    return agent.handle("yes")


def test_scenario1_incomplete_info_asks_followups(tmp_path):
    a = make_agent(tmp_path, {"water": {"intent": "report_issue", "category": "Water & Plumbing",
                                         "issue_summary": "Water problem in hostel", "issue_clear": False,
                                         "clarify_options": ["no water supply", "leaking tap"]}})
    r = a.handle("water")
    assert r.action == "ask:detail,block,room"
    assert "no water supply" in r.text and "block" in r.text.lower()
    assert db.list_tickets(db_path=str(tmp_path / "t.db")) == []


def test_scenario2_ambiguous_complaint_asks_what_kind(tmp_path):
    a = make_agent(tmp_path, {"elec": {"intent": "report_issue", "category": "Electrical",
                                        "issue_summary": "Electricity problem", "issue_clear": False}})
    r = a.handle("elec")
    assert "detail" in r.action
    assert "power outage" in r.text  # default options for the category


def test_scenario3_tenglish_full_flow_creates_ticket(tmp_path):
    a = make_agent(tmp_path, {"fan": FAN, "loc": LOC, "yes": YES})
    r1 = a.handle("fan")
    assert r1.action == "ask:block,room"
    r2 = a.handle("loc")
    assert r2.action == "confirm_summary"
    r3 = a.handle("yes")
    assert r3.ticket_created and r3.ticket_id == "CF-1001"
    assert "CF-1001" in r3.text
    t = db.get_ticket("CF-1001", str(tmp_path / "t.db"))
    assert (t.category, t.block, t.room, t.status) == ("Electrical", "B", "204", "Open")


def test_scenario3_telugu_reply_language(tmp_path):
    te_text = "నా గదిలో ఫ్యాన్ పనిచేయడం లేదు"
    a = make_agent(tmp_path, {te_text: dict(FAN, user_language="te", issue_summary_te="సీలింగ్ ఫ్యాన్ పనిచేయడం లేదు"),
                              "loc": LOC, "yes": YES})
    r = a.handle(te_text)
    assert a.reply_lang == "te"
    assert "బ్లాక్" in r.text          # follow-up question is in Telugu
    r = a.handle("loc")
    assert "సీలింగ్ ఫ్యాన్" in r.text  # Telugu summary is used in the confirmation
    r = a.handle("yes")
    assert r.ticket_created and "CF-1001" in r.text


def test_scenario4_duplicate_detected_then_merged(tmp_path):
    a = make_agent(tmp_path, {"fan": FAN, "loc": LOC, "yes": YES})
    file_fan_ticket(a)
    r = a.handle("fan")
    r = a.handle("loc")
    assert r.action == "duplicate_found" and "CF-1001" in r.text
    r = a.handle("yes")
    assert r.action == "merged"
    dbp = str(tmp_path / "t.db")
    assert len(db.list_tickets(db_path=dbp)) == 1
    assert db.get_ticket("CF-1001", dbp).reports_count == 2


def test_scenario4_user_can_insist_on_new_ticket(tmp_path):
    a = make_agent(tmp_path, {"fan": FAN, "loc": LOC, "yes": YES, "no": NO})
    file_fan_ticket(a)
    a.handle("fan")
    a.handle("loc")
    r = a.handle("no")
    assert r.action == "confirm_summary"
    r = a.handle("yes")
    assert r.ticket_id == "CF-1002"


def test_scenario5_db_failure_never_claims_success(tmp_path):
    a = make_agent(tmp_path, {"fan": FAN, "loc": LOC, "yes": YES}, simulate_db_failure=True)
    a.handle("fan")
    a.handle("loc")
    r = a.handle("yes")
    assert r.action == "ticket_failed" and not r.ticket_created and r.ticket_id is None
    assert "NOT" in r.text and "CF-" not in r.text
    assert db.list_tickets(db_path=str(tmp_path / "t.db")) == []
    # recovery: the database comes back, "yes" retries with the draft intact
    a.simulate_db_failure = False
    r = a.handle("yes")
    assert r.ticket_created and r.ticket_id == "CF-1001"


def test_status_check_by_id_and_by_context(tmp_path):
    script = {"fan": FAN, "loc": LOC, "yes": YES,
              "status": {"intent": "check_status"},
              "cf": {"intent": "check_status"}}
    a = make_agent(tmp_path, script)
    file_fan_ticket(a)
    db.update_ticket("CF-1001", "In Progress", "Electrician assigned", str(tmp_path / "t.db"))
    r = a.handle("status")  # no ID given -> uses the ticket just filed
    assert "In Progress" in r.text and "Electrician assigned" in r.text
    r = a.handle("what is the status of C F 1 0 0 1")  # regex finds the ID even if the LLM doesn't
    assert r.action == "status" and "CF-1001" in r.text
    r = a.handle("status of CF-9999")
    assert r.action == "status_not_found"


def test_status_without_any_id_asks_for_it(tmp_path):
    a = make_agent(tmp_path, {"status": {"intent": "check_status"}})
    assert a.handle("status").action == "ask_ticket_id"


def test_llm_outage_falls_back_to_rules(tmp_path):
    def broken(text, snapshot, history):
        raise llm.LLMError("boom")
    a = ConversationAgent(extractor=broken, phraser=lambda d, l: None, db_path=str(tmp_path / "t.db"))
    r = a.handle("Room lo fan work avvatledu")
    assert r.degraded and r.action == "ask:block,room"
    r = a.handle("block B room 204")
    assert r.action == "confirm_summary"
    r = a.handle("yes")
    assert r.ticket_created


def test_gives_up_asking_after_max_asks(tmp_path):
    a = make_agent(tmp_path, {"fan": FAN, "idk": {"intent": "other"}})
    assert a.handle("fan").action == "ask:block,room"
    assert a.handle("idk").action == "ask:block,room"      # second (last) attempt
    assert a.handle("idk").action == "confirm_summary"      # proceeds with "Not provided"
    assert "Not provided" in a.state.history[-1][1]


def test_correction_at_confirmation_is_not_filed_with_old_room(tmp_path):
    script = {"fan": FAN, "loc": LOC, "fix": {"intent": "confirm", "room": "205"}, "yes": YES}
    a = make_agent(tmp_path, script)
    a.handle("fan")
    a.handle("loc")
    r = a.handle("fix")  # "yes, but room 205"
    assert r.action == "confirm_summary" and "205" in r.text
    a.handle("yes")
    assert db.get_ticket("CF-1001", str(tmp_path / "t.db")).room == "205"


def test_safety_keywords_escalate_and_warn(tmp_path):
    a = make_agent(tmp_path, {"spark": {"intent": "report_issue", "category": "Electrical",
                                         "issue_summary": "Sparks from socket", "issue_clear": True}})
    r = a.handle("sparks from the socket")
    assert "warden" in r.text.lower()
    assert a.state.urgency == "Critical"


def test_cancel_resets_draft(tmp_path):
    a = make_agent(tmp_path, {"fan": FAN, "c": {"intent": "cancel"}})
    a.handle("fan")
    a.handle("c")
    assert a.state.category is None and a.state.stage == "collecting"


def test_empty_input_is_handled(tmp_path):
    a = make_agent(tmp_path, {})
    assert a.handle("   ").action == "empty"
