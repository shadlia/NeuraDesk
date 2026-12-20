from app.database.client import supabase_client
from app.schemas.messages import Message


def _row_to_message(row: dict) -> Message:
    return Message(
        id=row["id"],
        conversation_id=row["conversation_id"],
        role=row["role"],
        content=row["content"],
        created_at=row["created_at"],
    )


class MessageRepository:
    """Reads and writes the ``messages`` table."""

    def __init__(self):
        self.client = supabase_client.client
        self.table_name = "messages"

    def save_message(self, conversation_id: str, role: str, content: str) -> Message:
        result = (
            self.client.table(self.table_name)
            .insert({"conversation_id": conversation_id, "role": role, "content": content})
            .execute()
        )
        return _row_to_message(result.data[0])

    def get_messages(self, conversation_id: str, limit: int = 10) -> list[Message]:
        """Messages of one conversation, oldest first."""
        result = (
            self.client.table(self.table_name)
            .select("*")
            .eq("conversation_id", conversation_id)
            .order("created_at", desc=False)
            .limit(limit)
            .execute()
        )
        return [_row_to_message(row) for row in result.data]
