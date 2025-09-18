# tests/test_qna.py
from __future__ import annotations
import json
from agent.graph import qa

def _ans(q: str):
    obj = qa(q, top_k=3)
    assert "answer" in obj and isinstance(obj["answer"], str)
    assert "citations" in obj and isinstance(obj["citations"], list)
    return obj

def test_defines_rfq():
    obj = _ans("What is an RFQ?")
    assert "Request for Quotation" in obj["answer"] or "RFQ" in obj["answer"]

def test_rfq_contents():
    obj = _ans("What should an RFQ include?")
    assert any(k in obj["answer"].lower() for k in ["specifications", "quantities", "delivery", "payment"])

def test_incoterms_fob():
    obj = _ans("Explain FOB in Incoterms.")
    assert "Free On Board" in obj["answer"] or "on board" in obj["answer"].lower()

def test_incoterms_cif():
    obj = _ans("What does CIF cover?")
    assert "insurance" in obj["answer"].lower() or "freight" in obj["answer"].lower()

def test_due_date_best_practice():
    obj = _ans("Is it good practice to include a due date in an RFQ?")
    assert "due date" in obj["answer"].lower() or "deadline" in obj["answer"].lower()
