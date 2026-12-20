from fastapi import APIRouter

from app.schemas.chat_models import ChatRequest, ChatResponse
from app.services.chat_service import ChatService

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """Answer a message. Leave out ``conversation_id`` to start a new conversation."""
    return await ChatService().respond(req.user_id, req.message, req.conversation_id)
