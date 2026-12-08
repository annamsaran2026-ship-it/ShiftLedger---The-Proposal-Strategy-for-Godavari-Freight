from src.core import Memory, Event
from src.packer import count_tokens
from src.recall import Recall, needs_recall, LIMIT_MSG


def make_memory():
    m = Memory()
    m.ingest(Event(10, "customer", "order:205", "qty", "50"))
    m.ingest(Event(75, "customer", "order:205", "qty", "30"))
    return m


def test_needs_recall_detects_time_cues():
    assert needs_recall("What was the quantity before the change?")
    assert not needs_recall("How many units in order 205?")


def test_chain_shows_previous_value_in_order():
    out = Recall(make_memory()).version_chain("order:205")
    first = out.index("50 [customer @ 20:10]")
    second = out.index("30 [customer @ 21:15]")
    assert first < second


def test_max_two_calls():
    r = Recall(make_memory())
    r.version_chain("order:205")
    r.keyword_search("order 205 qty")
    assert r.keyword_search("anything") == LIMIT_MSG
    assert r.calls == 2


def test_recall_budget_respected():
    m = Memory()
    for i in range(2000):
        m.ingest(Event(i, "customer", "order:1", "qty", str(i)))
    out = Recall(m).version_chain("order:1")
    assert count_tokens(out) <= 1500
    assert "1999" in out  # newest versions survive the squeeze
