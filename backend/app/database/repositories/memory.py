from typing import List, Optional
from app.schemas.memory import MemoryFact, MemoryType
from app.database.client import supabase_client
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()


class MemoryRepository:
    """
    Handles structured storage of exact facts in Supabase/Postgres.
    Uses Row-Level Security (RLS) for user isolation.
    """

    def __init__(self):
        self.client = supabase_client.client
        self.table_name = os.getenv("MEMEORY_TABLE")

    async def store_fact(self, fact: MemoryFact) -> MemoryFact:
        """Store a structured fact in the database, updating if key exists"""
        data = {
            "user_id": fact.user_id,
            "category": fact.category.value,
            "importance": fact.importance,
            "key": fact.key,
            "value": fact.value,
            "context": fact.context,
        }

        # Check if fact exists for this user and key
        existing = (
            self.client.table(self.table_name)
            .select("id")
            .eq("user_id", fact.user_id)
            .eq("key", fact.key)
            .execute()
        )

        if existing.data:
            # Update existing
            fact_id = existing.data[0]["id"]
            result = (
                self.client.table(self.table_name)
                .update({**data, "updated_at": datetime.utcnow().isoformat()})
                .eq("id", fact_id)
                .execute()
            )
        else:
            # Insert new
            result = self.client.table(self.table_name).insert(data).execute()

        if result.data:
            stored_fact = result.data[0]
            fact.id = stored_fact["id"]
            fact.created_at = stored_fact["created_at"]
            fact.updated_at = stored_fact["updated_at"]

        return fact

    async def get_facts(
        self, user_id: str, category: Optional[MemoryType] = None, limit: int = 50
    ) -> List[MemoryFact]:
        """Retrieve facts for a user, optionally filtered by type"""
        query = self.client.table(self.table_name).select("*").eq("user_id", user_id)

        if category:
            query = query.eq("category", category.value)

        result = query.limit(limit).execute()

        facts = []
        for row in result.data:
            facts.append(
                MemoryFact(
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
            )

        return facts

    async def get_facts_by_categories(
        self, user_id: str, categories: List[MemoryType], limit: int = 1000
    ) -> List[MemoryFact]:
        """Retrieve a user's facts in any of the given categories, newest first"""
        result = (
            self.client.table(self.table_name)
            .select("*")
            .eq("user_id", user_id)
            .in_("category", [c.value for c in categories])
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )

        return [
            MemoryFact(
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
            for row in result.data
        ]

    async def update_fact(self, fact_id: str, user_id: str, updates: dict) -> Optional[MemoryFact]:
        """Update an existing fact"""
        result = (
            self.client.table(self.table_name)
            .update(updates)
            .eq("id", fact_id)
            .eq("user_id", user_id)
            .execute()
        )

        if result.data:
            row = result.data[0]
            return MemoryFact(
                id=row["id"],
                user_id=row["user_id"],
                category=MemoryType(row["category"]),
                importance=row["importance"],
                key=row["key"],
                value=row["value"],
                context=row.get("context"),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )

        return None

    async def delete_fact(self, fact_id: str, user_id: str) -> bool:
        """Delete a fact"""
        result = (
            self.client.table(self.table_name)
            .delete()
            .eq("id", fact_id)
            .eq("user_id", user_id)
            .execute()
        )

        return len(result.data) > 0
