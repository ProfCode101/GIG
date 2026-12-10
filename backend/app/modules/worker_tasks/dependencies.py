"""Account and verification checks for worker task endpoints."""

from os import getenv
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.profiles.models import GigWorkerProfile
from app.modules.users.models import User
from app.modules.verification import service as verification

Database = Annotated[Session, Depends(get_db)]


def get_worker(user: CurrentUser, db: Database) -> User:
    if db.get(GigWorkerProfile, user.id) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only workers can browse and apply for tasks")
    return user


Worker = Annotated[User, Depends(get_worker)]


def get_verified_worker(worker: Worker) -> User:
    if worker.verification_status != "verified":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your identity must be verified to manage task offers")
    return worker


def get_browsing_worker(worker: Worker) -> User:
    if worker.verification_status == "verified":
        return worker

    # TODO: Remove demo verification access once full identity verification is required everywhere.
    if getenv("VERIFICATION_DEMO_ENABLED") == "1" and verification.verification_store.is_demo_verified(
        worker.id, email_verified=worker.email_verified_at is not None
    ):
        return worker

    raise HTTPException(status.HTTP_403_FORBIDDEN, "Your identity must be verified before you can browse tasks")


VerifiedWorker = Annotated[User, Depends(get_verified_worker)]
BrowsingWorker = Annotated[User, Depends(get_browsing_worker)]
