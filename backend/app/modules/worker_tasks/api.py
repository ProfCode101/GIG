"""HTTP endpoints for the worker's side of the marketplace: find tasks and manage applications.

This file only defines the URLs and validates the input; the logic and SQL are in service.py.
Every path starts with /worker.

    GET  /worker/tasks                              search, filter and sort open tasks
    GET  /worker/tasks/{job_id}                     details of one task
    POST /worker/tasks/{job_id}/apply               apply to a task
    GET  /worker/applications                       my applications
    GET  /worker/applications/{application_id}      one of my applications
    POST /worker/applications/{application_id}/withdraw   withdraw an application

BrowsingWorker and VerifiedWorker (see dependencies.py) require a logged-in, identity-verified
worker. FastAPI rejects invalid input with 422 before the function runs.
"""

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

# "tags" groups these endpoints together in the API docs page (/docs).
router = APIRouter(prefix="/worker", tags=["Worker tasks"])
# A database session, supplied by get_db for each request.
Database = Annotated[Session, Depends(get_db)]


# --- Finding tasks ---


@router.get("/tasks", response_model=TaskListOut)
def browse_tasks(
    worker: BrowsingWorker,
    db: Database,
    # Filters come from the URL query string. All are optional; None means "do not filter".
    q: Annotated[str | None, Query(max_length=100, description="Search in title and description")] = None,
    category_id: int | None = None,
    # Location, from the widest area to the narrowest.
    division_id: int | None = None,
    district_id: int | None = None,
    area_id: int | None = None,
    remote: bool | None = None,
    # Budget is given in taka (the database stores poisha).
    min_budget_taka: Annotated[int | None, Query(ge=0)] = None,
    max_budget_taka: Annotated[int | None, Query(ge=0)] = None,
    # Literal allows only these values.
    sort: Literal["newest", "oldest", "budget_high", "budget_low", "deadline"] = "newest",
    # Pagination: return up to "limit" tasks after skipping the first "offset".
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
    # job_id comes from the URL. A task that is missing or no longer open gives 404.
    return service.task_detail(db, worker.id, job_id)


# --- Applications ---
# An application is a row in the proposals table.


# Returns 201 (Created) on success, because a new application is made.
@router.post("/tasks/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def apply_to_task(job_id: UUID, data: ApplyRequest, worker: VerifiedWorker, db: Database):
    """Apply to a task with a short message."""
    # "data" is the JSON request body, checked against ApplyRequest (schemas.py).
    return service.apply_to_task(db, worker.id, job_id, data)


@router.get("/applications", response_model=ApplicationListOut)
def my_applications(
    worker: VerifiedWorker,
    db: Database,
    # The URL parameter is "status"; it is renamed here so it does not hide FastAPI's "status" module.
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
    # worker.id is passed on so that another worker's application cannot be read.
    return service.get_application(db, worker.id, application_id)


@router.post("/applications/{application_id}/withdraw", response_model=ApplicationOut)
def withdraw_application(application_id: UUID, worker: VerifiedWorker, db: Database):
    """Withdraw an application before it has been accepted or rejected."""
    return service.withdraw_application(db, worker.id, application_id)