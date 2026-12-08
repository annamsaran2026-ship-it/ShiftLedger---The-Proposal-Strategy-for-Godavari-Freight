import re
from dataclasses import dataclass, field

from src.core import Memory
from src.packer import extract_entities
from src.render import fmt_time

ATTR_WORDS = [
    ("qty", re.compile(r"\b(qty|quantity|units?)\b", re.I)),
    ("eta", re.compile(r"\b(eta|arriv\w*|arrival)\b", re.I)),
    ("status", re.compile(r"\b(status|cancel\w*|dispatch\w*)\b", re.I)),
]


@dataclass
class Decision:
    escalate: bool
    reason: str
    evidence: list = field(default_factory=list)


def attr_from_question(question: str):
    for attr, pattern in ATTR_WORDS:
        if pattern.search(question):
            return attr
    return None


def decide(m: Memory, question: str) -> Decision:
    """Escalate only for an open conflict or a missing fact."""
    ents = extract_entities(question)
    if not ents:
        return Decision(False, "no_entity_in_question")
    attr = attr_from_question(question)

    for ent in sorted(ents):
        # 1. open conflict on this entity (on the asked attribute, if known)
        conflicts = [e for e in m.quarantine
                     if e.entity == ent and (attr is None or e.attr == attr)]
        if conflicts:
            ev = [f"{e.entity} {e.attr}={e.value} from {e.source} @ {fmt_time(e.t)}"
                  for e in conflicts]
            return Decision(True, "open_conflict", ev)
        # 2. no valid value on record
        if attr is not None and (ent, attr) not in m.current:
            return Decision(True, "no_valid_value", [f"{ent} {attr}: nothing on record"])
    return Decision(False, "confident")
