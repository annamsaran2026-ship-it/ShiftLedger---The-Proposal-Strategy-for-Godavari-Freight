from src.core import Memory, Event
from src.escalate import decide


def test_dispatch_after_cancel_escalates_only_status_question():
    m = Memory()
    m.ingest(Event(10, "customer", "order:7", "qty", "20"))
    m.ingest(Event(20, "customer", "order:7", "status", "CANCELLED"))
    m.ingest(Event(30, "wms", "order:7", "status", "DISPATCHED"))
    d = decide(m, "What is the current status of order 7?")
    assert d.escalate and d.reason == "open_conflict"
    assert not decide(m, "What is the current qty of order 7?").escalate


def test_clean_fact_not_escalated():
    m = Memory()
    m.ingest(Event(10, "customer", "order:8", "qty", "20"))
    assert not decide(m, "What is the current qty of order 8?").escalate


def test_missing_fact_escalates():
    m = Memory()
    m.ingest(Event(10, "customer", "order:8", "qty", "20"))
    assert decide(m, "What is the current eta of order 8?").escalate
    assert decide(m, "What is the current qty of order 99?").escalate
