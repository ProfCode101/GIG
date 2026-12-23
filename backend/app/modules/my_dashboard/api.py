from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.my_dashboard import service
from app.modules.my_dashboard.schemas import WorkerDashboard

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/worker", response_model=WorkerDashboard)
def worker_dashboard(user: CurrentUser, db: Database):
    """My earnings, active work, applications and reputation as a worker.

    Any logged-in worker may see their own dashboard, verified or not (it only shows their own data).
    """
    return service.worker_dashboard(db, user.id)
