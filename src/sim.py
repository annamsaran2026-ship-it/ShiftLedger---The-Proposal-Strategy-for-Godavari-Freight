import random
from src.core import Event


def _eta(rng):
    return f"{rng.randint(0, 23):02d}:{rng.choice(['00', '15', '30', '45'])}"


def generate_shift(seed=7, n_orders=14, minutes=600):
    """Fake shift. Customers change qty or cancel, carriers send ETAs, and
    carriers also send bogus qty values (low authority, must be rejected)."""
    rng = random.Random(seed)
    events = []
    for i in range(n_orders):
        oid = f"order:{100 + i}"
        times = sorted(rng.sample(range(0, minutes), rng.randint(6, 10)))
        qty = rng.randint(10, 90)
        events.append(Event(times[0], "customer", oid, "qty", str(qty)))
        cancelled = False
        for t in times[1:]:
            r = rng.random()
            if cancelled or r < 0.20:
                events.append(Event(t, "carrier", oid, "eta", _eta(rng)))
            elif r < 0.55:
                new = qty
                while new == qty:
                    new = rng.randint(10, 90)
                qty = new
                events.append(Event(t, "customer", oid, "qty", str(qty)))
            elif r < 0.80:
                events.append(Event(t, "carrier", oid, "qty", str(rng.randint(100, 199))))
            else:
                events.append(Event(t, "customer", oid, "status", "CANCELLED"))
                cancelled = True
    events.sort(key=lambda e: e.t)
    return events


def truth_at(events, T):
    """Ground truth computed WITHOUT the engine, using only events up to T.
    Returns (truth, hist, seen):
      truth[(entity, attr)] = correct current value
      hist[(entity, attr)]  = list of valid values over time
      seen[(entity, attr)]  = every value ever mentioned, including bogus ones"""
    truth, hist, seen = {}, {}, {}
    for e in events:
        if e.t > T:
            break
        key = (e.entity, e.attr)
        seen.setdefault(key, set()).add(e.value)
        legit = not (e.source == "carrier" and e.attr == "qty")
        if legit:
            if truth.get(key) != e.value:
                hist.setdefault(key, []).append(e.value)
            truth[key] = e.value
    return truth, hist, seen
