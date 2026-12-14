from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.worker_tasks import service
from app.modules.worker_tasks.dependencies import BrowsingWorker, VerifiedWorker
from app.modules.worker_tasks.schemas import (
    ApplicationListOut,
    ApplicationOut,
    ApplyRequest,
    TaskDetail,
    TaskListOut,
)

router = APIRouter(prefix="/worker", tags=["Worker tasks"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/tasks", response_model=TaskListOut)
def browse_tasks(
    worker: BrowsingWorker,
    db: Database,
    q: Annotated[str | None, Query(max_length=100, description="Search in title and description")] = None,
    category_id: int | None = None,
    division_id: int | None = None,
    district_id: int | None = None,
    area_id: int | None = None,
    remote: bool | None = None,
    min_budget_taka: Annotated[int | None, Query(ge=0)] = None,
    max_budget_taka: Annotated[int | None, Query(ge=0)] = None,
    sort: Literal["newest", "oldest", "budget_high", "budget_low", "deadline"] = "newest",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Open tasks that workers can apply to."""
    return service.browse_tasks(
        db,
        worker.id,
        q=q,
        category_id=category_id,
        division_id=division_id,
        district_id=district_id,
        area_id=area_id,
        remote=remote,
        min_budget_taka=min_budget_taka,
        max_budget_taka=max_budget_taka,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.get("/tasks/{job_id}", response_model=TaskDetail)
def view_task(job_id: UUID, worker: BrowsingWorker, db: Database):
    """The full details of one open task."""
    return service.task_detail(db, worker.id, job_id)


@router.post("/tasks/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def apply_to_task(job_id: UUID, data: ApplyRequest, worker: VerifiedWorker, db: Database):
    """Apply to a task with a short message."""
    return service.apply_to_task(db, worker.id, job_id, data)


@router.get("/applications", response_model=ApplicationListOut)
def my_applications(
    worker: VerifiedWorker,
    db: Database,
    status_filter: Annotated[
        Literal["pending", "withdrawn", "accepted", "rejected"] | None,
        Query(alias="status", description="Show only applications with this status"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """All the applications I have sent."""
    return service.list_my_applications(db, worker.id, status_filter=status_filter, limit=limit, offset=offset)


@router.get("/applications/{application_id}", response_model=ApplicationOut)
def view_application(application_id: UUID, worker: VerifiedWorker, db: Database):
    """One of my applications, including the message I sent."""
    return service.get_application(db, worker.id, application_id)


@router.post("/applications/{application_id}/withdraw", response_model=ApplicationOut)
def withdraw_application(application_id: UUID, worker: VerifiedWorker, db: Database):
    """Withdraw an application before it has been accepted or rejected."""
    return service.withdraw_application(db, worker.id, application_id)