from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.applicants import service, summary
from app.modules.applicants.schemas import ClientSummary, HireResult, JobApplicants, MyJobList
from app.modules.verification.dependencies import VerifiedUser

router = APIRouter(prefix="/client", tags=["Applicants"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/jobs", response_model=MyJobList)
def my_jobs(
    user: VerifiedUser,
    db: Database,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """The jobs I posted, newest first, with how many people applied."""
    return service.list_my_jobs(db, user.id, limit=limit, offset=offset)


@router.get("/summary", response_model=ClientSummary)
def client_summary(user: VerifiedUser, db: Database):
    """The numbers, escrow overview and recent activity at the top of the My jobs page."""
    return summary.client_summary(db, user.id)


@router.get("/jobs/{job_id}/applicants", response_model=JobApplicants)
def applicants(job_id: UUID, user: VerifiedUser, db: Database):
    """Who applied to my job, with their rating, reviews count, completed tasks and skills."""
    return service.job_applicants(db, user.id, job_id)


@router.post("/jobs/{job_id}/applicants/{proposal_id}/hire", response_model=HireResult)
def hire(job_id: UUID, proposal_id: UUID, user: VerifiedUser, db: Database):
    """Hire one applicant. The others are told the job is closed for them."""
    return service.hire(db, user.id, job_id, proposal_id)
