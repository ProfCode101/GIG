"""The 'verified worker' check used by every endpoint in this feature."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.profiles.models import GigWorkerProfile
from app.modules.users.models import User


def get_verified_worker(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> User:
    """Let in only a logged-in worker whose identity has been verified."""
    if db.get(GigWorkerProfile, user.id) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only workers can browse and apply for tasks")
    if user.verification_status != "verified":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Your identity must be verified before you can browse and apply for tasks",
        )
    return user


VerifiedWorker = Annotated[User, Depends(get_verified_worker)]