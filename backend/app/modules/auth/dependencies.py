"""Shared login check: use CurrentUser in any endpoint that needs a signed-in user."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.modules.users.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Read the login token, find the user, and refuse anyone who is not allowed in."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    decoded = decode_access_token(credentials.credentials)
    if decoded is None:
        raise unauthorized
    user_id, issued_at = decoded

    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None or user.status != "active":
        raise unauthorized

    # A password change (e.g. a reset) logs out every token issued before it.
    # The token's "iat" is in whole seconds, so compare against the whole second of the change.
    if user.password_updated_at is not None and issued_at < int(user.password_updated_at.timestamp()):
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]