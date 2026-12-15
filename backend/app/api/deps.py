from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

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
