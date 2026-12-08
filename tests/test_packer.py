from src.core import Memory, Event
from src.packer import build_context, count_tokens, extract_entities


def test_extract_entities():
    assert extract_entities("What is the qty of order 205?") == {"order:205"}
    assert extract_entities("status of Order #17 and order:18") == {"order:17", "order:18"}


def test_budget_respected_and_relevant_kept():
    m = Memory()
    for i in range(500):
        m.ingest(Event(i, "customer", f"order:{i}", "qty", str(i)))
    ctx = build_context(m, "What is the qty of order 205?", budget=200)
    assert count_tokens(ctx) <= 200
    assert "order:205 qty=205" in ctx   # relevant fact survives the squeeze


def test_superseded_value_never_in_context():
    m = Memory()
    m.ingest(Event(10, "customer", "order:205", "qty", "50"))
    m.ingest(Event(75, "customer", "order:205", "qty", "30"))
    ctx = build_context(m, "How many units in order 205?")
    assert "qty=30" in ctx and "qty=50" not in ctx
