from app.database.client import supabase_client
from app.schemas.conversations import Conversation


def _row_to_conversation(row: dict) -> Conversation:
    """Convert a database row to a Conversation (the column is spelled ``is_favorite``)."""
    return Conversation(
        id=row["id"],
        user_id=row["user_id"],
        title=row["title"],
        is_favourite=row["is_favorite"],
        is_archived=row["is_archived"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class ConversationRepository:
    """Reads and writes the ``conversations`` table."""

    def __init__(self):
        self.client = supabase_client.client
        self.table_name = "conversations"

    def get_conversations(self, user_id: str) -> list[Conversation]:
        result = self.client.table(self.table_name).select("*").eq("user_id", user_id).execute()
        return [_row_to_conversation(row) for row in result.data]

    def get_conversation(self, conversation_id: str) -> Conversation | None:
        """Return the conversation, or None if it does not exist."""
        result = self.client.table(self.table_name).select("*").eq("id", conversation_id).execute()
        return _row_to_conversation(result.data[0]) if result.data else None

    def create_conversation(self, user_id: str, title: str) -> Conversation:
        result = (
            self.client.table(self.table_name)
            .insert({"user_id": user_id, "title": title})
            .execute()
        )
        return _row_to_conversation(result.data[0])

    def update_conversation(
        self,
        conversation_id: str,
        title: str | None = None,
        is_favorite: bool | None = None,
    ) -> None:
        """Change the title and/or favorite flag. Does nothing if both are None."""
        changes = {}
        if title is not None:
            changes["title"] = title
        if is_favorite is not None:
            changes["is_favorite"] = is_favorite

        if changes:
            self.client.table(self.table_name).update(changes).eq("id", conversation_id).execute()

    def delete_conversation(self, conversation_id: str) -> None:
        self.client.table(self.table_name).delete().eq("id", conversation_id).execute()
