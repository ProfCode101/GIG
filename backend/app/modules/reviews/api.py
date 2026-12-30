"""HTTP endpoints for reviews: write one after a task, and read reviews.

    GET  /reviews/tags?role=worker|client   the tags I can tick ("On time", "Friendly"...)
    GET  /reviews/pending                   finished tasks I have not reviewed yet
    GET  /reviews/jobs/{job_id}             the review screen of one task (/reviews/:jobId page)
    GET  /reviews/users/{user_id}?role=...  someone's public reviews and rating summary
    POST /reviews                           submit my review

Double-blind: a review stays hidden until both people have reviewed, or until the 14-day review
window ends (visibility.py). So nobody can retaliate after reading a bad review.
All rules (who may review, when, only once) are enforced by the database function
gig.submit_review(); service.py turns its errors into clear HTTP messages.
"""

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
    ReplyCreate,
    ReplyOut
)

router = APIRouter(prefix="/reviews", tags=["Reviews"])
# A database session, supplied by get_db for each request.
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
    # 201 Created on success. The body is checked against ReviewCreate first (rating 1-5,
    # comment up to 1000 characters, up to 6 tags, no unknown fields).
    return service.submit_review(db, user.id, data)

@router.patch("/{review_id}/reply", response_model=ReplyOut)
def reply_to_review(review_id: UUID, data: ReplyCreate, user: CurrentUser, db: Database):
    """Reply once to a public review about me."""
    return service.reply_to_review(db, user.id, review_id, data.reply)