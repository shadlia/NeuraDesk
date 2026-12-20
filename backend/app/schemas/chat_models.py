from pydantic import BaseModel


class ChatRequest(BaseModel):
    """A message to answer. The user is taken from the login token, never from the body."""

    message: str
    conversation_id: str | None = None  # leave out to start a new conversation


class ChatResponse(BaseModel):
    message: str
    answer: str
    conversation_id: str
    title: str | None = None  # set only when this message started a new conversation
