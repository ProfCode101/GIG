from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.reviews import service
from app.modules.reviews.schemas import (
    JobReviewState,
    PendingReviewListOut,
    ReviewCreate,
    ReviewOut,
    ReviewTagListOut,
    Role,
    UserReviewsOut,
)

router = APIRouter(prefix="/reviews", tags=["Reviews"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/tags", response_model=ReviewTagListOut)
def review_tags(
    user: CurrentUser,
    db: Database,
    role: Annotated[Role, Query(description="The role of the person being reviewed")],
):
    """The tags I can choose from when I review a worker or a client."""
    return service.list_tags(db, user.id, role)


@router.get("/pending", response_model=PendingReviewListOut)
def pending_reviews(user: CurrentUser, db: Database):
    """Completed tasks that I have not reviewed yet."""
    return service.list_pending_reviews(db, user.id)


@router.get("/jobs/{job_id}", response_model=JobReviewState)
def job_review_state(job_id: UUID, user: CurrentUser, db: Database):
    """Can I review this task? My review, and the other person's once both are revealed."""
    return service.get_job_review_state(db, user.id, job_id)


@router.get("/users/{user_id}", response_model=UserReviewsOut)
def user_reviews(
    user_id: UUID,
    user: CurrentUser,
    db: Database,
    role: Annotated[Role, Query(description="Reviews received as a worker or as a client")],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """The public reviews and rating summary shown on someone's profile."""
    return service.list_user_reviews(db, user.id, user_id, role, limit=limit, offset=offset)


@router.post("", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def write_review(data: ReviewCreate, user: CurrentUser, db: Database):
    """Review the other person after the payment of a task has been released."""
    return service.submit_review(db, user.id, data)