"""
Reads structure out of memory fact keys.

Today a fact's project, type and date are packed into one text key, e.g.
``project_neuradesk_milestone_2026-12-10_4821``. Everything that needs to pull
those parts back out should go through this module, so that when facts get real
``project`` / ``happened_on`` columns only this file has to change.
"""

from app.schemas.memory import MemoryFact, MemoryType

MILESTONE_MARKER = "_milestone_"
PROJECT_PREFIX = "project_"
SKILL_KEY_HINTS = ("skill", "stack", "tech", "language")


def is_milestone(fact: MemoryFact) -> bool:
    return fact.category == MemoryType.PROJECT_MILESTONE or MILESTONE_MARKER in fact.key.lower()


def is_project(fact: MemoryFact) -> bool:
    return fact.category == MemoryType.PROJECT and not is_milestone(fact)


def is_skill(fact: MemoryFact) -> bool:
    """Skills are stored as personal/preference facts, usually with a ``skill_`` key."""
    if fact.category not in (MemoryType.PERSONAL, MemoryType.PREFERENCE):
        return False
    key = fact.key.lower()
    return any(hint in key for hint in SKILL_KEY_HINTS)


def project_slug(fact: MemoryFact) -> str | None:
    """The project part of a project or milestone key, e.g. ``neuradesk``."""
    if not (is_milestone(fact) or is_project(fact)):
        return None
    key = fact.key.lower().split(MILESTONE_MARKER)[0]
    if key.startswith(PROJECT_PREFIX):
        key = key[len(PROJECT_PREFIX) :]
    return key or None


def project_name(fact: MemoryFact) -> str | None:
    """Human-readable project name, e.g. ``Neuradesk``."""
    slug = project_slug(fact)
    if not slug:
        return None
    name = slug.replace("_", " ").strip()
    return name[:1].upper() + name[1:] if name else None
