"""SQLite persistence for CampusFix AI.

Deliberately tiny: one table, plain SQL, no ORM. Swap for Postgres if this ever
needs more than one writer process (see README, "If it had to serve 1,000 people").
"""
from __future__ import annotations

import contextlib
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

OPEN_STATUSES = ("Open", "In Progress")
ALL_STATUSES = ("Open", "In Progress", "Resolved", "Closed")
DEFAULT_DB_PATH = "data/campusfix.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id      TEXT UNIQUE,
    category       TEXT NOT NULL,
    summary        TEXT NOT NULL,
    summary_te     TEXT,
    location_block TEXT NOT NULL,
    location_room  TEXT NOT NULL,
    urgency        TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'Open',
    language       TEXT,
    original_text  TEXT,
    reports_count  INTEGER NOT NULL DEFAULT 1,
    admin_note     TEXT,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tickets_lookup
    ON tickets(category, location_block, status);
"""


@dataclass
class Ticket:
    ticket_id: str
    category: str
    summary: str
    summary_te: Optional[str]
    block: str
    room: str
    urgency: str
    status: str
    language: Optional[str]
    original_text: Optional[str]
    reports_count: int
    admin_note: Optional[str]
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Ticket":
        return cls(
            ticket_id=row["ticket_id"],
            category=row["category"],
            summary=row["summary"],
            summary_te=row["summary_te"],
            block=row["location_block"],
            room=row["location_room"],
            urgency=row["urgency"],
            status=row["status"],
            language=row["language"],
            original_text=row["original_text"],
            reports_count=row["reports_count"],
            admin_note=row["admin_note"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolve_path(db_path: Optional[str] = None) -> str:
    return db_path or os.getenv("CAMPUSFIX_DB_PATH") or DEFAULT_DB_PATH


@contextlib.contextmanager
def connect(db_path: Optional[str] = None) -> Iterator[sqlite3.Connection]:
    path = resolve_path(db_path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None) -> None:
    with connect(db_path):
        pass


def insert_ticket(fields: dict, db_path: Optional[str] = None) -> Ticket:
    """Insert a ticket and assign its public ID (CF-1001, CF-1002, ...)."""
    now = now_iso()
    with connect(db_path) as conn:
        cur = conn.execute(
            """INSERT INTO tickets
               (ticket_id, category, summary, summary_te, location_block,
                location_room, urgency, status, language, original_text,
                reports_count, created_at, updated_at)
               VALUES (NULL, ?, ?, ?, ?, ?, ?, 'Open', ?, ?, 1, ?, ?)""",
            (
                fields["category"], fields["summary"], fields.get("summary_te"),
                fields["block"], fields["room"], fields["urgency"],
                fields.get("language"), fields.get("original_text"), now, now,
            ),
        )
        row_id = cur.lastrowid
        public_id = f"CF-{1000 + row_id}"
        conn.execute("UPDATE tickets SET ticket_id=? WHERE id=?", (public_id, row_id))
        row = conn.execute("SELECT * FROM tickets WHERE id=?", (row_id,)).fetchone()
        return Ticket.from_row(row)


def get_ticket(ticket_id: str, db_path: Optional[str] = None) -> Optional[Ticket]:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM tickets WHERE ticket_id=?", (ticket_id,)).fetchone()
        return Ticket.from_row(row) if row else None


def list_tickets(status: Optional[str] = None, db_path: Optional[str] = None) -> list[Ticket]:
    with connect(db_path) as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM tickets WHERE status=? ORDER BY id DESC", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
        return [Ticket.from_row(r) for r in rows]


def open_tickets_for(category: str, block: str, since_iso: str,
                     db_path: Optional[str] = None) -> list[Ticket]:
    placeholders = ",".join("?" for _ in OPEN_STATUSES)
    with connect(db_path) as conn:
        rows = conn.execute(
            f"""SELECT * FROM tickets
                WHERE category=? AND location_block=? AND created_at>=?
                  AND status IN ({placeholders})
                ORDER BY id DESC""",
            (category, block, since_iso, *OPEN_STATUSES),
        ).fetchall()
        return [Ticket.from_row(r) for r in rows]


def increment_reports(ticket_id: str, extra_text: str, db_path: Optional[str] = None) -> bool:
    with connect(db_path) as conn:
        cur = conn.execute(
            """UPDATE tickets
               SET reports_count = reports_count + 1,
                   original_text = COALESCE(original_text, '') || ' || ' || ?,
                   updated_at = ?
               WHERE ticket_id = ?""",
            (extra_text, now_iso(), ticket_id),
        )
        return cur.rowcount == 1


def update_ticket(ticket_id: str, status: str, admin_note: Optional[str],
                  db_path: Optional[str] = None) -> bool:
    if status not in ALL_STATUSES:
        raise ValueError(f"Invalid status: {status}")
    with connect(db_path) as conn:
        cur = conn.execute(
            "UPDATE tickets SET status=?, admin_note=?, updated_at=? WHERE ticket_id=?",
            (status, admin_note or None, now_iso(), ticket_id),
        )
        return cur.rowcount == 1
