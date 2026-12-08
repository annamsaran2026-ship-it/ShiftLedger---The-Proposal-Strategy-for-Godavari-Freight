from src.core import Memory, Event


def test_order_205_cancel_then_dispatch_is_escalated():
    m = Memory()
    assert m.ingest(Event(10,  "customer", "order:205", "qty", "50")) == "accepted"
    assert m.ingest(Event(75,  "customer", "order:205", "qty", "30")) == "accepted"
    assert m.ingest(Event(110, "customer", "order:205", "status", "CANCELLED")) == "accepted"
    assert m.ingest(Event(115, "carrier",  "order:205", "eta", "23:40")) == "accepted"
    assert m.ingest(Event(140, "wms",      "order:205", "status", "DISPATCHED")) == "escalated"
    assert m.current[("order:205", "status")].value == "CANCELLED"
    assert m.current[("order:205", "qty")].value == "30"
    assert len(m.ledger) == 5  # nothing deleted


def test_post_dispatch_edit_is_quarantined():
    m = Memory()
    assert m.ingest(Event(10,  "customer", "order:206", "qty", "50")) == "accepted"
    assert m.ingest(Event(140, "wms",      "order:206", "status", "DISPATCHED")) == "accepted"
    assert m.ingest(Event(150, "customer", "order:206", "qty", "45")) == "quarantined"
    assert m.current[("order:206", "qty")].value == "50"  # 45 never leaked in
    assert len(m.quarantine) == 1
