from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth import service
from app.modules.auth.dependencies import CurrentUser
from app.modules.auth.schemas import (
    AccountOut,
    LoginOut,
    LoginRequest,
    MessageOut,
    PhoneOtpRequest,
    PhoneOtpVerify,
    RegisterRequest,
)

router = APIRouter(prefix="/auth", tags=["Auth"])
Database = Annotated[Session, Depends(get_db)]


@router.post("/register", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: Database):
    return service.register_user(db, data)


@router.post("/phone/send-otp", response_model=MessageOut)
def send_phone_otp(data: PhoneOtpRequest, request: Request, db: Database):
    client_ip = request.client.host if request.client else None
    service.send_phone_otp(db, data.phone, client_ip)
    # Same answer whether or not the number exists, so nobody can probe for registered numbers
    return MessageOut(message="If this number belongs to an unverified account, a code has been sent.")


@router.post("/phone/verify-otp", response_model=AccountOut)
def verify_phone_otp(data: PhoneOtpVerify, db: Database):
    return service.verify_phone_otp(db, data.phone, data.code)


@router.post("/login", response_model=LoginOut)
def login(data: LoginRequest, request: Request, db: Database):
    client_ip = request.client.host if request.client else None
    return service.login(db, data.email, data.password.get_secret_value(), client_ip)


@router.get("/me", response_model=AccountOut)
def me(user: CurrentUser, db: Database):
    """Who am I? Needs a valid login token."""
    return service.get_account(db, user)


async def handle_auth_error(_request: Request, exc: Exception) -> JSONResponse:
    """Turn our AuthError problems into a clean JSON reply."""
    return JSONResponse(
        status_code=getattr(exc, "status_code", status.HTTP_400_BAD_REQUEST),
        content={"detail": str(exc)},
    )