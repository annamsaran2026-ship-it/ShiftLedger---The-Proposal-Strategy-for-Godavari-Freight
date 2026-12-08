from src.core import Memory


def fmt_time(t: int) -> str:
    """Minutes since shift start -> HH:MM (assumes shift starts at 20:00)."""
    total = (20 * 60 + t) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


def render_current(m: Memory, entities=None) -> str:
    """One line per current fact, tagged with source and time.
    If `entities` is given, only include facts about those entities."""
    lines = []
    for (entity, attr), e in sorted(m.current.items()):
        if entities is not None and entity not in entities:
            continue
        lines.append(f"{entity} {attr}={e.value} [{e.source} @ {fmt_time(e.t)}]")
    return "\n".join(lines)


def render_open_issues(m: Memory) -> str:
    """Conflicts a supervisor must resolve, shown so the model doesn't guess."""
    lines = []
    for e in m.quarantine:
        lines.append(f"UNRESOLVED: {e.entity} {e.attr}={e.value} "
                     f"from {e.source} @ {fmt_time(e.t)} (needs supervisor)")
    return "\n".join(lines)
