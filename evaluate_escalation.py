import argparse

from src.core import Memory, Event
from src.sim import generate_shift
from src.escalate import decide


def build_cases(seed=7):
    """Returns (memory, cases). Each case is (question, should_escalate).
    Labels come from how the scenarios are built, not from the engine."""
    events = generate_shift(seed)
    orders = sorted({e.entity for e in events})
    cancelled = [o for o in orders
                 if any(e.entity == o and e.attr == "status" for e in events)]
    live = [o for o in orders if o not in cancelled]
    has_eta = {o for o in orders
               if any(e.entity == o and e.attr == "eta" for e in events)}

    extra, conflict = [], set()
    for o in cancelled[:3]:                 # dispatch of a cancelled order
        extra.append(Event(601, "wms", o, "status", "DISPATCHED"))
        conflict.add((o, "status"))
    for o in live[:3]:                      # customer edit after dispatch
        extra.append(Event(601, "wms", o, "status", "DISPATCHED"))
        extra.append(Event(602, "customer", o, "qty", "55"))
        conflict.add((o, "qty"))

    m = Memory()
    for e in events + extra:
        m.ingest(e)

    cases = []
    for o in orders:
        n = o.split(":")[1]
        cases.append((f"What is the current qty of order {n}?", (o, "qty") in conflict))
        cases.append((f"What is the current eta of order {n}?", o not in has_eta))
    for o in cancelled:
        n = o.split(":")[1]
        cases.append((f"What is the current status of order {n}?", (o, "status") in conflict))
    cases.append(("What is the current qty of order 999?", True))  # unknown order
    return m, cases


def run_escalation(seed=7):
    m, cases = build_cases(seed)
    policies = {
        "shiftledger": lambda q: decide(m, q).escalate,
        "always": lambda q: True,
        "never": lambda q: False,
    }
    out = {}
    for name, policy in policies.items():
        tp = fp = fn = tn = 0
        for q, should in cases:
            did = policy(q)
            if did and should:
                tp += 1
            elif did and not should:
                fp += 1
            elif should:
                fn += 1
            else:
                tn += 1
        out[name] = dict(tp=tp, fp=fp, fn=fn, tn=tn)
    return out


def pct(a, b):
    return f"{100 * a / b:6.1f}" if b else "   n/a"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    res = run_escalation(args.seed)
    n = sum(res["never"].values())
    print(f"seed={args.seed} cases={n}")
    print(f"{'Policy':14}{'Prec%':>7}{'Recall%':>9}{'FalseAlarms':>13}{'Missed':>8}")
    for name, r in res.items():
        print(f"{name:14}{pct(r['tp'], r['tp'] + r['fp'])}{pct(r['tp'], r['tp'] + r['fn']):>9}"
              f"{r['fp']:>13}{r['fn']:>8}")


if __name__ == "__main__":
    main()
