from src.core import Memory, Event
from src.packer import build_context


def test_future_events_not_in_context():
    events = [Event(10, "customer", "order:1", "qty", "50"),
              Event(200, "customer", "order:1", "qty", "77")]
    m = Memory()
    for e in events:
        if e.t <= 100:      # the question is asked at t=100
            m.ingest(e)
    ctx = build_context(m, "What is the current qty of order 1?")
    assert "qty=50" in ctx
    assert "77" not in ctx
