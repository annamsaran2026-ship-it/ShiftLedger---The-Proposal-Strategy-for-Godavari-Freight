import re
from src.core import Memory
from src.packer import count_tokens
from src.render import fmt_time

TEMPORAL = re.compile(
    r"\b(before|previous|previously|earlier|original|originally|history|"
    r"changed|used to|initial|prior|was)\b", re.I)

LIMIT_MSG = "RECALL LIMIT REACHED"


def needs_recall(question: str) -> bool:
    """True if the question asks about past values."""
    return bool(TEMPORAL.search(question))


class Recall:
    """Searches the ledger. Max 2 calls and 1,500 tokens in total."""

    def __init__(self, m: Memory, max_calls: int = 2, budget: int = 1500):
        self.m = m
        self.max_calls = max_calls
        self.budget = budget
        self.calls = 0
        self.used = 0

    def _begin(self) -> bool:
        if self.calls >= self.max_calls:
            return False
        self.calls += 1
        return True

    def _pack(self, lines):
        out = []
        for line in lines:
            cost = count_tokens(line) + 1
            if self.used + cost > self.budget:
                break
            out.append(line)
            self.used += cost
        return "\n".join(out)

    def version_chain(self, entity: str) -> str:
        """Call 1: every version of an entity's facts, oldest to newest."""
        if not self._begin():
            return LIMIT_MSG
        chains = {}
        for e, decision in self.m.ledger:
            if e.entity != entity:
                continue
            tag = "" if decision == "accepted" else f" ({decision})"
            chains.setdefault(e.attr, []).append(
                f"{e.value} [{e.source} @ {fmt_time(e.t)}]{tag}")
        lines = []
        for attr, items in sorted(chains.items()):
            prefix = f"{entity} {attr} history (older values may be superseded): "
            kept, size = [], count_tokens(prefix)
            for item in reversed(items):  # keep the most recent versions
                cost = count_tokens(item) + 3
                if size + cost > self.budget - self.used:
                    break
                kept.append(item)
                size += cost
            kept.reverse()
            if len(kept) < len(items):
                prefix += "(oldest omitted) "
            lines.append(prefix + " -> ".join(kept))
        return self._pack(lines)

    def keyword_search(self, query: str) -> str:
        """Call 2: keyword search over the whole ledger, newest first."""
        if not self._begin():
            return LIMIT_MSG
        words = {w.lower() for w in re.findall(r"[A-Za-z0-9:]+", query)
                 if len(w) > 2}
        scored = []
        for e, decision in self.m.ledger:
            text = f"{e.entity} {e.attr} {e.value} {e.source}".lower()
            score = sum(w in text for w in words)
            if score:
                scored.append((score, e, decision))
        scored.sort(key=lambda x: (-x[0], -x[1].t))
        lines = [f"{e.entity} {e.attr}={e.value} [{e.source} @ {fmt_time(e.t)}]"
                 f" ({decision})" for _, e, decision in scored]
        return self._pack(lines)
