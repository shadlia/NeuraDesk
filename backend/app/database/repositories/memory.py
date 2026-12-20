import os
from datetime import UTC, datetime

from app.database.client import supabase_client
from app.schemas.memory import MemoryFact, MemoryType


def _table_name() -> str:
    # MEMEORY_TABLE is the old, misspelled name of this setting. It still works so
    # an existing .env keeps running.
    return os.getenv("MEMORY_TABLE") or os.getenv("MEMEORY_TABLE") or "user_memories"


def _row_to_fact(row: dict) -> MemoryFact:
    return MemoryFact(
        id=row["id"],
        user_id=row["user_id"],
        category=MemoryType(row["category"]),
        importance=float(row["importance"]),
        key=row["key"],
        value=row["value"],
        context=row.get("context"),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class MemoryRepository:
    """
    Reads and writes memory facts (exact, structured facts about a user).

    Every query filters by ``user_id``, so one user never sees another's facts.
    """

    def __init__(self):
        self.client = supabase_client.client
        self.table_name = _table_name()

    async def store_fact(self, fact: MemoryFact) -> MemoryFact:
        """Save a fact. If the user already has a fact with this key, overwrite it."""
        data = {
            "user_id": fact.user_id,
            "category": fact.category.value,
            "importance": fact.importance,
            "key": fact.key,
            "value": fact.value,
            "context": fact.context,
        }

        existing = (
            self.client.table(self.table_name)
            .select("id")
            .eq("user_id", fact.user_id)
            .eq("key", fact.key)
            .execute()
        )

        if existing.data:
            result = (
                self.client.table(self.table_name)
                .update({**data, "updated_at": datetime.now(UTC).isoformat()})
                .eq("id", existing.data[0]["id"])
                .execute()
            )
        else:
            result = self.client.table(self.table_name).insert(data).execute()

        if result.data:
            stored = result.data[0]
            fact.id = stored["id"]
            fact.created_at = stored["created_at"]
            fact.updated_at = stored["updated_at"]

        return fact

    async def get_facts(
        self, user_id: str, category: MemoryType | None = None, limit: int = 50
    ) -> list[MemoryFact]:
        """A user's facts, optionally only those in one category."""
        query = self.client.table(self.table_name).select("*").eq("user_id", user_id)
        if category:
            query = query.eq("category", category.value)

        result = query.limit(limit).execute()
        return [_row_to_fact(row) for row in result.data]

    async def get_facts_by_categories(
        self, user_id: str, categories: list[MemoryType], limit: int = 1000
    ) -> list[MemoryFact]:
        """A user's facts in any of the given categories, newest first."""
        result = (
            self.client.table(self.table_name)
            .select("*")
            .eq("user_id", user_id)
            .in_("category", [c.value for c in categories])
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return [_row_to_fact(row) for row in result.data]

    async def update_fact(self, fact_id: str, user_id: str, updates: dict) -> MemoryFact | None:
        """Change fields of one fact. Returns None if the user has no such fact."""
        result = (
            self.client.table(self.table_name)
            .update(updates)
            .eq("id", fact_id)
            .eq("user_id", user_id)
            .execute()
        )
        return _row_to_fact(result.data[0]) if result.data else None

    async def delete_fact(self, fact_id: str, user_id: str) -> bool:
        """Delete one fact. Returns False if the user has no such fact."""
        result = (
            self.client.table(self.table_name)
            .delete()
            .eq("id", fact_id)
            .eq("user_id", user_id)
            .execute()
        )
        return len(result.data) > 0
