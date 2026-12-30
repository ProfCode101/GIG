"""HTTP endpoints for public profiles: the page you see at /profiles/{user_id} in the frontend.

    GET /public-profiles/{user_id}?role=worker|client    the whole profile page in one request
    GET /public-profiles/{user_id}/reviews?role=...      more reviews ("Show all reviews" button)

Read only: nothing here changes data. Reviews are written by the reviews module (/reviews).
Only identity-verified members and admins may look at profiles (see get_member below).
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.admin.dependencies import is_admin
from app.modules.auth.dependencies import CurrentUser
from app.modules.public_profiles import service
from app.modules.public_profiles.schemas import PublicProfile, ReviewPage, Role
from app.modules.users.models import User
from app.modules.verification.access import is_identity_verified

router = APIRouter(prefix="/public-profiles", tags=["Public profiles"])
Database = Annotated[Session, Depends(get_db)]


def get_member(user: CurrentUser, db: Database) -> User:
    """Verified members and admins can look at profiles (401 without login, 403 if not verified yet)."""
    if not is_identity_verified(user) and not is_admin(db, user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Your identity must be verified by an admin before you can do this"
        )
    return user


# Writing "viewer: Member" in an endpoint runs get_member first and gives the signed-in user.
Member = Annotated[User, Depends(get_member)]


@router.get("/{user_id}", response_model=PublicProfile)
def public_profile(
    user_id: UUID,
    viewer: Member,
    db: Database,
    role: Annotated[Role | None, Query(description="Show the worker or the client side. Default: worker if they have one")] = None,
):
    """Someone's public profile: rating, reviews, completed tasks and (for workers) skills and portfolio."""
    # viewer.id is passed so the page can say "this is you" (is_me). role None = worker side first.
    return service.get_profile(db, viewer.id, user_id, role)


@router.get("/{user_id}/reviews", response_model=ReviewPage)
def public_reviews(
    user_id: UUID,
    viewer: Member,
    db: Database,
    role: Role,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """More of someone's reviews, for the "show all reviews" button."""
    # Paged with limit/offset, e.g. offset=5 skips the 5 reviews already on the page.
    return service.get_reviews(db, user_id, role, limit=limit, offset=offset)
