"""Account and verification checks for worker task endpoints.

FastAPI runs these checks before the endpoint function. Each check depends on the
one before it, and the first one that fails stops the request:

    CurrentUser     logged in with an active account    otherwise 401
    Worker          has a gig worker profile            otherwise 403
    BrowsingWorker  identity verified, to browse        otherwise 403
    VerifiedWorker  identity verified, to apply etc.    otherwise 403

An endpoint uses a check by naming it as a parameter type, e.g. `worker: BrowsingWorker`,
and receives the signed-in `User`.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.profiles.models import GigWorkerProfile
from app.modules.users.models import User
from app.modules.verification.access import is_identity_verified

# A database session, supplied by get_db for each request.
Database = Annotated[Session, Depends(get_db)]


def get_worker(user: CurrentUser, db: Database) -> User:
    """Allow only signed-in users who have a gig worker profile."""
    # The worker profile is looked up by the user's id, so no row means they are not a worker.
    if db.get(GigWorkerProfile, user.id) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only workers can browse and apply for tasks")
    return user


# Used by the two checks below, so both start from a confirmed worker.
Worker = Annotated[User, Depends(get_worker)]


def get_verified_worker(worker: Worker) -> User:
    """Allow only verified workers to apply for tasks and to view or withdraw applications."""
    if not is_identity_verified(worker):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your identity must be verified to manage task offers")
    return worker


def get_browsing_worker(worker: Worker) -> User:
    """Allow only verified workers to browse tasks and open their details.

    This is the same rule as get_verified_worker; only the error message differs,
    so the worker is told which action was blocked.
    """
    if not is_identity_verified(worker):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your identity must be verified before you can browse tasks")
    return worker


# The types that the endpoints in api.py use.
VerifiedWorker = Annotated[User, Depends(get_verified_worker)]  # apply, list, view and withdraw applications
BrowsingWorker = Annotated[User, Depends(get_browsing_worker)]  # browse tasks and view one task
