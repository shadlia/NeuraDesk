from fastapi import APIRouter

from app.database.repositories.conversations import ConversationRepository
from app.database.repositories.messages import MessageRepository
from app.schemas.conversations import Conversation, ConversationUpdate
from app.schemas.messages import Message

router = APIRouter()


@router.get("/conversations/{user_id}", response_model=list[Conversation])
async def get_conversations(user_id: str):
    """All conversations of a user."""
    return ConversationRepository().get_conversations(user_id)


@router.get("/conversation/{conversation_id}", response_model=Conversation)
async def get_conversation(conversation_id: str):
    """One conversation's details."""
    return ConversationRepository().get_conversation(conversation_id)


@router.get("/conversations/{conversation_id}/messages", response_model=list[Message])
async def get_messages(conversation_id: str):
    """The messages of a conversation, oldest first."""
    return MessageRepository().get_messages(conversation_id, limit=100)


@router.patch("/conversations/{conversation_id}")
async def update_conversation(conversation_id: str, update: ConversationUpdate):
    """Change a conversation's title or favorite flag."""
    ConversationRepository().update_conversation(
        conversation_id, title=update.title, is_favorite=update.is_favourite
    )
    return {"status": "success"}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str):
    ConversationRepository().delete_conversation(conversation_id)
    return {"status": "success"}
