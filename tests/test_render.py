from src.core import Memory, Event
from src.render import render_current, render_open_issues


def test_render_shows_only_current_value():
    m = Memory()
    m.ingest(Event(10, "customer", "order:205", "qty", "50"))
    m.ingest(Event(75, "customer", "order:205", "qty", "30"))
    out = render_current(m)
    assert "qty=30" in out
    assert "qty=50" not in out  # superseded value never reaches the prompt


def test_render_filters_by_entity():
    m = Memory()
    m.ingest(Event(10, "customer", "order:205", "qty", "50"))
    m.ingest(Event(20, "customer", "order:300", "qty", "9"))
    out = render_current(m, entities={"order:300"})
    assert "order:300" in out and "order:205" not in out


def test_open_issues_listed():
    m = Memory()
    m.ingest(Event(10, "customer", "order:206", "qty", "50"))
    m.ingest(Event(140, "wms", "order:206", "status", "DISPATCHED"))
    m.ingest(Event(150, "customer", "order:206", "qty", "45"))
    assert "UNRESOLVED: order:206 qty=45" in render_open_issues(m)
