from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: str
    context: str
    user_id: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    message: str
    answer: str
    conversation_id: str
    title: str | None = None
