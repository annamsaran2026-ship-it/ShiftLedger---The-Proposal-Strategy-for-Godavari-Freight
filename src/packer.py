import re
from src.core import Memory
from src.render import fmt_time

# Exact token counting if tiktoken works, rough estimate otherwise
try:
    import tiktoken
    _enc = tiktoken.get_encoding("cl100k_base")

    def count_tokens(text: str) -> int:
        return len(_enc.encode(text))
except Exception:
    def count_tokens(text: str) -> int:
        return max(1, len(text) // 4)

ISSUES_HEADER = "OPEN CONFLICTS (do not guess; needs supervisor):"
FACTS_HEADER = "CURRENT FACTS (latest valid; older versions removed):"


def extract_entities(question: str) -> set:
    """Find order references like 'order 205', 'order #205', 'order:205', '#205'."""
    ids = re.findall(r"(?:order\s*[:#]?\s*|#)(\d+)", question, flags=re.I)
    return {f"order:{i}" for i in ids}


def build_context(m: Memory, question: str, budget: int = 6000) -> str:
    ents = extract_entities(question)
    candidates = []  # (priority, section, line); lower number = more important

    for e in m.quarantine:
        p = 0 if e.entity in ents else 2
        line = (f"UNRESOLVED: {e.entity} {e.attr}={e.value} "
                f"from {e.source} @ {fmt_time(e.t)}")
        candidates.append((p, "issues", line))

    for (entity, attr), e in sorted(m.current.items()):
        p = 1 if entity in ents else 3
        line = f"{entity} {attr}={e.value} [{e.source} @ {fmt_time(e.t)}]"
        candidates.append((p, "facts", line))

    # Reserve room for headers plus a small safety margin
    used = count_tokens(ISSUES_HEADER) + count_tokens(FACTS_HEADER) + 10
    chosen = {"issues": [], "facts": []}
    for p, section, line in sorted(candidates, key=lambda c: c[0]):  # stable sort
        cost = count_tokens(line) + 1
        if used + cost <= budget:
            chosen[section].append(line)
            used += cost

    parts = []
    if chosen["issues"]:
        parts.append(ISSUES_HEADER + "\n" + "\n".join(chosen["issues"]))
    parts.append(FACTS_HEADER + "\n" + "\n".join(chosen["facts"]))
    return "\n\n".join(parts)
