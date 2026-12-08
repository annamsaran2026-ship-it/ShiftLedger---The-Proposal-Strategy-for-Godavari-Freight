from src.packer import count_tokens
from src.render import fmt_time


def event_line(e) -> str:
    return f"{e.entity} {e.attr}={e.value} [{e.source} @ {fmt_time(e.t)}]"


def _fit_recent(lines, budget):
    kept, used = [], 0
    for ln in reversed(lines):  # newest first, so the oldest get dropped
        cost = count_tokens(ln) + 1
        if used + cost > budget:
            break
        kept.append(ln)
        used += cost
    return "\n".join(reversed(kept))


def full_history(events_so_far, budget=6000):
    """Baseline A: everything so far, oldest dropped only if over budget."""
    return _fit_recent([event_line(e) for e in events_so_far], budget)


def sliding_window(events_so_far, n=25, budget=6000):
    """Baseline B: only the last n events."""
    return _fit_recent([event_line(e) for e in events_so_far[-n:]], budget)
