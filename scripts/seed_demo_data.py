"""Seed a couple of open tickets so the duplicate-detection demo works.

    python scripts/seed_demo_data.py
Then report "fan not working, block A room 204" by voice.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.ticket_manager import TicketDraft, create_ticket  # noqa: E402

SEEDS = [
    TicketDraft("Electrical", "Ceiling fan not working", "A", "204", "Medium", "en", "seed"),
    TicketDraft("Water & Plumbing", "No water supply in the block", "C", "101", "High", "en", "seed"),
    TicketDraft("Internet / Wi-Fi", "Wi-Fi very slow on second floor", "B", "210", "Medium", "en", "seed"),
]

for d in SEEDS:
    t = create_ticket(d)
    print("created", t.ticket_id, t.category, f"block {t.block} room {t.room}")
