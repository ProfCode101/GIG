from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response
from fastapi import status as http_status

from app.modules.admin import accounts, service
from app.modules.admin.dependencies import AdminUser, Database
from app.modules.admin.schemas import (
    AdminCreated, AdminRegister, MyAccess, QueueItem, QueueOut, QueueStatus, RejectRequest, RequestDetail,
)
from app.modules.auth.dependencies import CurrentUser

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.post("/register", response_model=AdminCreated, status_code=http_status.HTTP_201_CREATED)
def register_admin(data: AdminRegister, db: Database):
    """Admin sign-up: any @admin.gig.com email and the admin's own password, with the team's admin code."""
    user = accounts.register_admin(db, data)
    return {"email": user.email}


@router.get("/me", response_model=MyAccess)
def my_access(user: CurrentUser, db: Database):
    """For any signed-in user: am I an admin, and where is my verification? Used for the sign-in redirect."""
    return service.my_access(db, user)


@router.get("/verifications", response_model=QueueOut)
def verification_queue(
    _admin: AdminUser,
    db: Database,
    status: QueueStatus = "pending",
    q: Annotated[str | None, Query(max_length=100, description="Search name, email or phone")] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Registered users by verification status. 'pending' is the review queue."""
    return service.list_queue(db, queue_status=status, q=q, limit=limit, offset=offset)


@router.get("/verifications/{user_id}", response_model=RequestDetail)
def verification_detail(user_id: UUID, admin: AdminUser, db: Database, response: Response):
    """One user's details, confirmed NID details, and their NID photo and selfie."""
    response.headers["Cache-Control"] = "no-store"
    return service.request_detail(db, admin.id, user_id)


@router.post("/verifications/{user_id}/approve", response_model=QueueItem)
def approve_verification(user_id: UUID, admin: AdminUser, db: Database):
    """Approve the user's pending documents. The user becomes verified."""
    return service.approve(db, admin.id, user_id)


@router.post("/verifications/{user_id}/reject", response_model=QueueItem)
def reject_verification(user_id: UUID, data: RejectRequest, admin: AdminUser, db: Database):
    """Reject the user's pending documents with a reason they will see."""
    return service.reject(db, admin.id, user_id, data)
