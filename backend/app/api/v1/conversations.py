"""
Conversation routes. All of them require a login.

Routes with ``{conversation_id}`` depend on ``get_owned_conversation``, which
answers 404 unless the conversation belongs to the signed-in user.
"""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user_id, get_owned_conversation
from app.database.repositories.conversations import ConversationRepository
from app.database.repositories.messages import MessageRepository
from app.schemas.conversations import Conversation, ConversationUpdate
from app.schemas.messages import Message

router = APIRouter()


@router.get("", response_model=list[Conversation])
async def get_conversations(user_id: str = Depends(get_current_user_id)):
    """All conversations of the signed-in user."""
    return ConversationRepository().get_conversations(user_id)


@router.get("/{conversation_id}", response_model=Conversation)
async def get_conversation(conversation: Conversation = Depends(get_owned_conversation)):
    """One conversation's details."""
    return conversation


@router.get("/{conversation_id}/messages", response_model=list[Message])
async def get_messages(conversation: Conversation = Depends(get_owned_conversation)):
    """The messages of a conversation, oldest first."""
    return MessageRepository().get_messages(conversation.id, limit=100)


@router.patch("/{conversation_id}")
async def update_conversation(
    update: ConversationUpdate,
    conversation: Conversation = Depends(get_owned_conversation),
):
    """Change a conversation's title or favorite flag."""
    ConversationRepository().update_conversation(
        conversation.id, title=update.title, is_favorite=update.is_favourite
    )
    return {"status": "success"}


@router.delete("/{conversation_id}")
async def delete_conversation(conversation: Conversation = Depends(get_owned_conversation)):
    ConversationRepository().delete_conversation(conversation.id)
    return {"status": "success"}
