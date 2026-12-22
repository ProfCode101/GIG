from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.jobs import service
from app.modules.jobs.schemas import JobCreate, JobRead, JobUpdate
from app.modules.verification.dependencies import VerifiedUser  # [rabeya] only admin-verified users post

router = APIRouter(prefix="/jobs", tags=["Jobs"])
Database = Annotated[Session, Depends(get_db)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_job(data: JobCreate, user: VerifiedUser, db: Database) -> JobRead:
    return service.create_job(db, user.id, data)


@router.get("", response_model=list[JobRead])
def list_jobs(
    _user: CurrentUser,
    db: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return service.list_jobs(db, limit=limit, offset=offset, user_id=_user.id)


@router.get("/{job_id}", response_model=JobRead)
def get_job(job_id: UUID, _user: CurrentUser, db: Database):
    return service.get_job(db, job_id, user_id=_user.id)


@router.patch("/{job_id}")
def update_job(job_id: UUID, data: JobUpdate, user: CurrentUser, db: Database) -> JobRead:
    return service.update_job(db, job_id, user.id, data)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: UUID, user: CurrentUser, db: Database) -> Response:
    service.delete_job(db, job_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
