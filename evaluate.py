import argparse
import random
import re

from src.core import Memory
from src.sim import generate_shift, truth_at
from src.baselines import full_history, sliding_window
from src.packer import build_context, count_tokens
from src.recall import Recall, needs_recall

STAGES = [(120, "0-2h"), (240, "2-4h"), (360, "4-6h"), (480, "6-8h"), (600, "8-10h")]
STRATEGIES = ["full_history", "sliding_window", "shiftledger"]
FACT = re.compile(r"(order:\d+) (\w+)=(\S+)")


def values_in(context, entity, attr):
    """All values the context states for one fact."""
    vals = set()
    for ln in context.splitlines():
        if ln.startswith("UNRESOLVED"):
            continue
        m = FACT.match(ln)
        if m and m.group(1) == entity and m.group(2) == attr:
            vals.add(m.group(3))
    return vals


def mentions_value(context, entity, attr, val):
    head = re.compile(rf"{re.escape(entity)}(?!\d) {attr}")
    tail = re.compile(rf"(?:^|[\s=]){re.escape(val)} \[")
    return any(head.search(ln) and tail.search(ln) for ln in context.splitlines())


def make_context(strategy, events, T, m, question, entity, budget):
    if strategy == "full_history":
        return full_history([e for e in events if e.t <= T], budget)
    if strategy == "sliding_window":
        return sliding_window([e for e in events if e.t <= T], budget=budget)
    ctx = build_context(m, question, budget)
    if needs_recall(question):
        ctx += "\n\nRECALL (older, may be superseded):\n" + Recall(m).version_chain(entity)
    return ctx


def run(seed=7, budget=6000, per_stage=10, per_stage_hist=4):
    events = generate_shift(seed)
    rng = random.Random(seed + 1)
    m = Memory()
    results = {s: {} for s in STRATEGIES}
    prev_T = -1
    for T, label in STAGES:
        for e in events:                 # engine sees only events up to T
            if prev_T < e.t <= T:
                m.ingest(e)
        prev_T = T
        truth, hist, seen = truth_at(events, T)

        facts = sorted(k for k in truth if k[1] in ("qty", "eta"))
        changed = [k for k in facts if len(seen[k]) > 1]
        cur_keys = changed if len(changed) >= per_stage else facts
        hist_keys = sorted(k for k in hist if k[1] == "qty" and len(hist[k]) >= 2)

        questions = []
        for ent, attr in rng.sample(cur_keys, min(per_stage, len(cur_keys))):
            q = f"What is the current {attr} of order {ent.split(':')[1]}?"
            questions.append(("current", ent, attr, truth[(ent, attr)], q))
        for ent, attr in rng.sample(hist_keys, min(per_stage_hist, len(hist_keys))):
            q = f"What was the previous qty of order {ent.split(':')[1]} before the last change?"
            questions.append(("history", ent, attr, hist[(ent, attr)][-2], q))

        for strat in STRATEGIES:
            r = results[strat].setdefault(label, dict(
                q=0, n=0, ok=0, stale=0, present=0, tokens=0, hn=0, hok=0))
            for kind, ent, attr, tval, q in questions:
                ctx = make_context(strat, events, T, m, q, ent, budget)
                r["q"] += 1
                r["tokens"] += count_tokens(ctx)
                if kind == "current":
                    vals = values_in(ctx, ent, attr)
                    has = tval in vals
                    bad = bool(vals & (seen[(ent, attr)] - {tval}))
                    r["n"] += 1
                    r["present"] += has
                    r["stale"] += bad
                    r["ok"] += has and not bad
                else:
                    r["hn"] += 1
                    r["hok"] += mentions_value(ctx, ent, attr, tval)
    return results


def pct(a, b):
    return f"{100 * a / b:6.1f}" if b else "   n/a"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--budget", type=int, default=6000)
    args = ap.parse_args()
    res = run(args.seed, args.budget)

    print(f"seed={args.seed} budget={args.budget}")
    print(f"{'Stage':7}{'Strategy':16}{'Acc%':>7}{'Stale%':>8}{'AvgTok':>8}{'HistAcc%':>10}")
    for _, label in STAGES + [(0, "ALL")]:
        for s in STRATEGIES:
            if label == "ALL":
                keys = ("q", "n", "ok", "stale", "tokens", "hn", "hok")
                r = {k: sum(v[k] for v in res[s].values()) for k in keys}
            else:
                r = res[s][label]
            avg = r["tokens"] // r["q"] if r["q"] else 0
            print(f"{label:7}{s:16}{pct(r['ok'], r['n'])}{pct(r['stale'], r['n']):>8}"
                  f"{avg:>8}{pct(r['hok'], r['hn']):>10}")


if __name__ == "__main__":
    main()
