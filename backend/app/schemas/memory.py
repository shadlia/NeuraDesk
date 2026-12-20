from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class MemoryType(StrEnum):
    """Classification of memory facts"""

    PERSONAL = "personal"  # Name, age, location, job title
    PREFERENCE = "preference"  # Likes, dislikes, habits
    PROJECT = "project"  # Project names, IDs, goals
    EPHEMERAL = "ephemeral"  # Temporary context (not stored long-term)
    PROJECT_MILESTONE = "project_milestone"  # Project milestones


class MemoryFact(BaseModel):
    """Represents a single memory fact"""

    id: str | None = None
    user_id: str
    category: MemoryType
    importance: float
    key: str  # e.g., "name", "favorite_language", "project_alpha_id"
    value: str  # The actual fact
    context: str | None = None  # Additional context
    created_at: datetime | None = None
    updated_at: datetime | None = None


class MemoryQuery(BaseModel):
    """Query to retrieve relevant memories"""

    user_id: str
    query: str
    limit: int = 5


class MemoryClassificationResult(BaseModel):
    """Result from the classifier"""

    category: str
    importance: float
    key: str
    value: str
    should_store: bool
    reason: str | None = None
