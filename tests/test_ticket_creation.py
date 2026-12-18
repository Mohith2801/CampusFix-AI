import pytest

from agent import ticket_manager as tm
from database import db


@pytest.fixture
def dbp(tmp_path):
    return str(tmp_path / "test.db")


def draft(**kw):
    base = dict(category="Electrical", summary="Ceiling fan not working", block="Block A",
                room="Room 204", urgency="Medium", language="en", original_text="fan not working")
    base.update(kw)
    return tm.TicketDraft(**base)


def test_ticket_is_created_with_sequential_ids(dbp):
    t1 = tm.create_ticket(draft(), dbp)
    t2 = tm.create_ticket(draft(room="305"), dbp)
    assert t1.ticket_id == "CF-1001" and t2.ticket_id == "CF-1002"
    assert t1.status == "Open" and t1.block == "A" and t1.room == "204"


def test_failure_raises_and_stores_nothing(dbp):
    with pytest.raises(tm.TicketCreationError):
        tm.create_ticket(draft(), dbp, simulate_failure=True)
    assert db.list_tickets(db_path=dbp) == []


def test_env_flag_simulates_failure(dbp, monkeypatch):
    monkeypatch.setenv("CAMPUSFIX_SIMULATE_DB_FAILURE", "1")
    with pytest.raises(tm.TicketCreationError):
        tm.create_ticket(draft(), dbp)


def test_real_db_error_is_wrapped(tmp_path):
    bad = str(tmp_path)  # a directory is not a valid database file
    with pytest.raises(tm.TicketCreationError):
        tm.create_ticket(draft(), bad)


def test_normalisation():
    assert tm.normalize_block("Block A") == tm.normalize_block("a block") == tm.normalize_block("A") == "A"
    assert tm.normalize_room("Room No. 204") == "204"
    assert tm.normalize_block("Not provided") == ""


def test_duplicate_same_room(dbp):
    tm.create_ticket(draft(), dbp)
    dup = tm.find_possible_duplicate(draft(summary="Fan not working"), dbp)
    assert dup is not None and dup.ticket_id == "CF-1001"


def test_ac_is_not_duplicate_of_fan_in_same_room(dbp):
    tm.create_ticket(draft(), dbp)
    assert tm.find_possible_duplicate(draft(summary="AC not cooling"), dbp) is None


def test_block_wide_outage_is_duplicate_across_rooms(dbp):
    tm.create_ticket(draft(category="Water & Plumbing", summary="No water supply", room="101"), dbp)
    d = draft(category="Water & Plumbing", summary="No water supply in block", room="305")
    assert tm.find_possible_duplicate(d, dbp) is not None


def test_resolved_tickets_are_not_duplicates(dbp):
    t = tm.create_ticket(draft(), dbp)
    db.update_ticket(t.ticket_id, "Resolved", "fixed", dbp)
    assert tm.find_possible_duplicate(draft(), dbp) is None


def test_no_location_means_no_duplicate_check(dbp):
    tm.create_ticket(draft(), dbp)
    assert tm.find_possible_duplicate(draft(block="Not provided"), dbp) is None
