from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.admin.dependencies import AdminUser
from app.modules.auth.dependencies import CurrentUser
from app.modules.safety import activity, admin, service
from app.modules.safety.schemas import (
    ActivityGroup,
    ActivityPage,
    AdminReport,
    AdminReportList,
    AdminUserList,
    BlockList,
    Relationship,
    ReportCreate,
    ReportCreated,
    ReportDecision,
    ReportStatus,
    SuspendRequest,
)
from app.modules.safety.schemas import AdminUser as AdminUserOut

Database = Annotated[Session, Depends(get_db)]

router = APIRouter(tags=["User safety"])


# ---------- members ----------


@router.get("/activity", response_model=ActivityPage)
def my_activity(
    user: CurrentUser,
    db: Database,
    group: ActivityGroup | None = None,
    from_date: Annotated[date | None, Query(alias="from")] = None,
    to_date: Annotated[date | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Everything I did on GIG, newest first, as a client and as a worker."""
    return activity.activity(db, user.id, group=group, start=from_date, end=to_date, limit=limit, offset=offset)


@router.get("/safety/users/{user_id}", response_model=Relationship)
def relationship(user_id: UUID, user: CurrentUser, db: Database):
    """For the ⋮ menu on a profile: is this member blocked, have I already reported them."""
    return {**service.relationship(db, user.id, user_id), "shared_jobs": service.shared_jobs(db, user.id, user_id)}


@router.get("/safety/blocks", response_model=BlockList)
def my_blocks(user: CurrentUser, db: Database):
    return service.blocked_users(db, user.id)


@router.post("/safety/blocks/{user_id}", response_model=Relationship)
def block(user_id: UUID, user: CurrentUser, db: Database):
    """Block a member: neither of you can apply to or hire the other."""
    return service.block(db, user.id, user_id)


@router.post("/safety/blocks/{user_id}/remove", response_model=Relationship)
def unblock(user_id: UUID, user: CurrentUser, db: Database):
    return service.unblock(db, user.id, user_id)


@router.post("/safety/reports", response_model=ReportCreated, status_code=status.HTTP_201_CREATED)
def report(data: ReportCreate, user: CurrentUser, db: Database):
    """Report a member to the GIG admins."""
    return service.report(db, user.id, data)


# ---------- admins ----------


@router.get("/admin/reports", response_model=AdminReportList)
def report_queue(
    _admin: AdminUser,
    db: Database,
    status: ReportStatus = "open",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return admin.list_reports(db, report_status=status, limit=limit, offset=offset)


@router.post("/admin/reports/{report_id}/decision", response_model=AdminReport)
def decide_report(report_id: UUID, data: ReportDecision, current: AdminUser, db: Database):
    """Close a report as resolved (action taken) or dismissed, with a note."""
    return admin.decide_report(db, current.id, report_id, data)


@router.get("/admin/users", response_model=AdminUserList)
def members(
    _admin: AdminUser,
    db: Database,
    status: Annotated[str | None, Query(pattern="^(active|suspended)$")] = None,
    q: Annotated[str | None, Query(max_length=100, description="Search name, email or phone")] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return admin.list_users(db, user_status=status, q=q, limit=limit, offset=offset)


@router.post("/admin/users/{user_id}/suspend", response_model=AdminUserOut)
def suspend(user_id: UUID, data: SuspendRequest, current: AdminUser, db: Database):
    """Suspend a member: they are logged out and can't sign in until reactivated."""
    return admin.suspend(db, current.id, user_id, data)


@router.post("/admin/users/{user_id}/reactivate", response_model=AdminUserOut)
def reactivate(user_id: UUID, current: AdminUser, db: Database):
    return admin.reactivate(db, current.id, user_id)
