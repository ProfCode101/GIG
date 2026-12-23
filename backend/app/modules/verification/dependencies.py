"""VerifiedUser: a signed-in user whose identity an admin has approved."""

from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.modules.auth.dependencies import CurrentUser
from app.modules.users.models import User
from app.modules.verification.access import is_identity_verified


def get_verified_user(user: CurrentUser) -> User:
    if not is_identity_verified(user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Your identity must be verified by an admin before you can do this",
        )
    return user


VerifiedUser = Annotated[User, Depends(get_verified_user)]
