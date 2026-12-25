import asyncio
from contextlib import asynccontextmanager, suppress
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import models as _models  # noqa: F401  (register every model before relationships are resolved)
from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.modules.users.api import handle_user_error, router as users_router
from app.modules.users.service import UserError
from app.modules.verification.api import router as verification_router
from app.modules.auth.api import handle_auth_error, router as auth_router
from app.modules.auth.service import AuthError
from app.modules.catalog.api import router as catalog_router
from app.modules.jobs.api import router as jobs_router
from app.modules.locations.api import router as locations_router
from app.modules.profiles.api import router as profiles_router
from app.modules.profiles.service import ProfileError
from app.modules.worker_tasks.api import router as worker_tasks_router
from app.modules.reviews.api import router as reviews_router
from app.modules.notifications.api import router as notifications_router
from app.modules.payments.api import router as payments_router

router = APIRouter()


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session



@router.get("/health", tags=["Health"])
def health_check(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc

    return {"status": "ok"}


@asynccontextmanager
async def lifespan(app):
    from app.modules.moderation.service import worker_loop
    from app.modules.notifications.delivery import worker_loop as notification_email_loop
    from app.modules.reviews.visibility import worker_loop as review_visibility_loop
    from app.modules.admin.demo_seed import ensure_demo_accounts  # [rabeya] demo accounts from .env
    await asyncio.to_thread(ensure_demo_accounts)
    tasks = [
        asyncio.create_task(worker_loop()),
        asyncio.create_task(notification_email_loop()),
        asyncio.create_task(review_visibility_loop()),
    ]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(lifespan=lifespan)
if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )
app.add_exception_handler(UserError, handle_user_error)
app.include_router(router)
app.include_router(users_router)
app.include_router(verification_router)
app.add_exception_handler(AuthError, handle_auth_error)
app.include_router(auth_router)
app.add_exception_handler(ProfileError, handle_auth_error)
app.include_router(profiles_router)
app.include_router(worker_tasks_router)
app.include_router(jobs_router)
app.include_router(catalog_router)
app.include_router(locations_router)
app.include_router(reviews_router)
app.include_router(notifications_router)
app.include_router(payments_router)

from app.modules.chat.api import router as chat_router
app.include_router(chat_router)
from app.modules.admin.api import router as admin_router  # [rabeya] admin verification review
app.include_router(admin_router)
from app.modules.public_profiles.api import router as public_profiles_router  # [rabeya] public profiles
app.include_router(public_profiles_router)
from app.modules.applicants.api import router as applicants_router  # [rabeya] view applicants and hire
app.include_router(applicants_router)
from app.modules.my_dashboard.api import router as my_dashboard_router  # [rabeya] worker dashboard
app.include_router(my_dashboard_router)
from app.modules.safety.api import router as safety_router  # [rabeya] activity history, report/block, suspend
app.include_router(safety_router)
