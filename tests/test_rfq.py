# tests/test_rfq.py
from __future__ import annotations
from datetime import date
from agent.graph import draft_rfq

def test_rfq_draft_basic():
    r = draft_rfq("Draft an RFQ for 500 steel bolts to be delivered to Karachi next month. Incoterm CIF, payment net 30.")
    assert isinstance(r, dict)
    assert "handoff" not in r  # JSON validated
    assert "rfq_id" in r and len(r["rfq_id"]) >= 8
    assert "subject" in r and r["subject"]
    assert "body_plain" in r and "bolts" in r["body_plain"].lower()
    assert "due_date" in r
    assert date.fromisoformat(r["due_date"]) >= date.today()

def test_rfq_fields_present():
    r = draft_rfq("Please prepare an RFQ for 1200 widgets, DAP Lahore, due in two weeks.")
    assert set(["rfq_id","subject","body_plain","body_html","attachments","due_date","instructions","disclaimer","metadata"]).issubset(r.keys())
