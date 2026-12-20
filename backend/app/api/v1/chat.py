from fastapi import APIRouter, Depends

from app.api.deps import get_current_user_id, require_owned_conversation
from app.schemas.chat_models import ChatRequest, ChatResponse
from app.services.chat_service import ChatService

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, user_id: str = Depends(get_current_user_id)):
    """Answer a message. Leave out ``conversation_id`` to start a new conversation."""
    if req.conversation_id:
        require_owned_conversation(req.conversation_id, user_id)
    return await ChatService().respond(user_id, req.message, req.conversation_id)
