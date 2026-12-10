from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import models as _models  # noqa: F401  (register every model before relationships are resolved)
from app.core.config import settings
from app.core.database import SessionLocal
from app.modules.users.api import handle_user_error, router as users_router
from app.modules.users.service import UserError
from app.modules.verification.api import router as verification_router
from app.modules.auth.api import handle_auth_error, router as auth_router
from app.modules.auth.service import AuthError
from app.modules.profiles.api import router as profiles_router
from app.modules.profiles.service import ProfileError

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


app = FastAPI()
if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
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
