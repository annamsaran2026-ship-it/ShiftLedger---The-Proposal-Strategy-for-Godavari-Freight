from dataclasses import dataclass

# Higher number = more authority, per attribute domain (from the README table)
RANK = {
    "order": {"supervisor": 3, "customer": 3, "wms": 2, "carrier": 1},
    "stock": {"wms": 4, "supervisor": 3, "carrier": 2, "customer": 1},
    "eta":   {"carrier": 4, "supervisor": 3, "wms": 2, "customer": 1},
    "rule":  {"supervisor": 4, "wms": 3, "carrier": 2, "customer": 1},
}
DOMAIN = {"qty": "order", "status": "order", "stock": "stock",
          "eta": "eta", "rule": "rule"}


@dataclass
class Event:
    t: int         # minutes since shift start (use real datetimes later)
    source: str    # supervisor / customer / wms / carrier
    entity: str    # e.g. "order:205"
    attr: str      # e.g. "qty"
    value: str


class Memory:
    def __init__(self):
        self.current = {}        # (entity, attr) -> Event
        self.ledger = []         # (event, decision), never deleted
        self.dispatched = set()  # entities locked by WMS DISPATCHED
        self.quarantine = []     # events needing a supervisor

    def ingest(self, e: Event) -> str:
        key = (e.entity, e.attr)
        cur = self.current.get(key)
        domain = DOMAIN[e.attr]

        # After WMS dispatches, qty/status edits from others are quarantined
        if e.entity in self.dispatched and domain == "order" and e.source != "wms":
            return self._log(e, "quarantined")

        # WMS dispatch is a physical fact, but dispatching a cancelled order
        # is a real conflict: escalate instead of guessing
        if e.attr == "status" and e.source == "wms" and e.value == "DISPATCHED":
            if cur is not None and cur.value == "CANCELLED":
                return self._log(e, "escalated")
            self.current[key] = e
            self.dispatched.add(e.entity)
            return self._log(e, "accepted")

        if cur is None:
            decision = "accepted"
        elif e.t < cur.t:
            decision = "stale"  # older than what we already hold
        else:
            new_r = RANK[domain][e.source]
            old_r = RANK[domain][cur.source]
            if new_r > old_r:
                decision = "accepted"
            elif new_r == old_r:
                decision = "duplicate" if e.value == cur.value else "accepted"
            else:
                decision = "rejected_low_authority"

        if decision == "accepted":
            self.current[key] = e
        return self._log(e, decision)

    def _log(self, e, decision):
        self.ledger.append((e, decision))
        if decision in ("quarantined", "escalated"):
            self.quarantine.append(e)
        return decision
