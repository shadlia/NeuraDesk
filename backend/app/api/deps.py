"""Shared FastAPI dependencies: who is calling, and what they are allowed to touch."""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.schemas.conversations import Conversation

_bearer = HTTPBearer(auto_error=False)


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    """
    Resolve the caller from their Supabase login token.

    Endpoints that depend on this never read a user id from the URL or body, so one
    user cannot ask for another user's data. Supabase verifies the token, so no
    extra secret is needed on the backend.
    """
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not signed in",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or not credentials.credentials:
        raise unauthorized

    # Imported here so this module can be loaded without Supabase credentials (tests).
    from app.database.client import supabase_client

    try:
        response = supabase_client.client.auth.get_user(credentials.credentials)
    except Exception as e:
        raise unauthorized from e

    user = getattr(response, "user", None)
    if user is None or not getattr(user, "id", None):
        raise unauthorized
    return str(user.id)


def require_owned_conversation(conversation_id: str, user_id: str) -> Conversation:
    """
    Return the conversation if it belongs to ``user_id``.

    A conversation that belongs to someone else gets the same 404 as one that does
    not exist, so nobody can find out which ids are real.
    """
    from app.database.repositories.conversations import ConversationRepository

    conversation = ConversationRepository().get_conversation(conversation_id)
    if conversation is None or conversation.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conversation


def get_owned_conversation(
    conversation_id: str,
    user_id: str = Depends(get_current_user_id),
) -> Conversation:
    """Dependency for routes with ``{conversation_id}`` in the path."""
    return require_owned_conversation(conversation_id, user_id)
