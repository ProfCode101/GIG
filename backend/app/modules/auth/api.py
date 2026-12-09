from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth import service
from app.modules.auth.dependencies import CurrentUser
from app.modules.auth.schemas import (
    AccountOut,
    ChangePasswordRequest,
    EmailOtpRequest,
    EmailOtpVerify,
    ForgotPasswordRequest,
    LoginOut,
    LoginRequest,
    MessageOut,
    OtpSentOut,
    PhoneOtpRequest,
    PhoneOtpVerify,
    RegisterRequest,
    ResetOtpVerify,
    ResetPasswordRequest,
    ResetTokenOut,
    TokenOut,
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


# ---------- password reset ----------


@router.post("/password/forgot", response_model=MessageOut)
def forgot_password(data: ForgotPasswordRequest, request: Request, db: Database):
    """Step 1: text a reset code to the account's verified phone."""
    client_ip = request.client.host if request.client else None
    service.request_password_reset(db, data.phone, client_ip)
    # Same answer whether or not the number exists (or is rate-limited), so nobody can probe for accounts
    return MessageOut(message="If this number belongs to an account, a reset code has been sent.")


@router.post("/password/verify-otp", response_model=ResetTokenOut)
def verify_reset_otp(data: ResetOtpVerify, request: Request, response: Response, db: Database):
    """Step 2: swap a correct reset code for a short-lived, single-use reset token."""
    client_ip = request.client.host if request.client else None
    response.headers["Cache-Control"] = "no-store"  # the token is a secret
    return service.verify_reset_otp(db, data.phone, data.code, client_ip)


@router.post("/password/reset", response_model=MessageOut)
def reset_password(data: ResetPasswordRequest, background: BackgroundTasks, db: Database):
    """Step 3: set the new password. Every existing login is signed out."""
    service.reset_password(db, data.reset_token, data.new_password.get_secret_value(), background)
    return MessageOut(message="Your password has been reset. Please log in with your new password.")


@router.post("/password/change", response_model=TokenOut)
def change_password(data: ChangePasswordRequest, user: CurrentUser, background: BackgroundTasks, db: Database, response: Response):
    """Signed in: change the password. Other logins are signed out; use the returned token from now on."""
    response.headers["Cache-Control"] = "no-store"
    return service.change_password(
        db, user, data.current_password.get_secret_value(), data.new_password.get_secret_value(), background
    )


# ---------- email verification and password reset by email ----------


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/email/send-otp", response_model=OtpSentOut)
def send_email_otp(data: EmailOtpRequest, request: Request, background: BackgroundTasks, db: Database):
    """Email a verification code. Same answer whether or not the email is registered."""
    return service.send_email_verification_otp(db, data.email, _client_ip(request), background)


@router.post("/email/verify-otp", response_model=AccountOut)
def verify_email_otp(data: EmailOtpVerify, db: Database):
    return service.verify_email_otp(db, data.email, data.code)


@router.post("/password/email/forgot", response_model=OtpSentOut)
def forgot_password_by_email(
    data: EmailOtpRequest, request: Request, background: BackgroundTasks, db: Database
):
    """Step 1 (email): send a reset code. 404 (code "account_not_found") if no account uses this email."""
    return service.request_email_password_reset(db, data.email, _client_ip(request), background)


@router.post("/password/email/verify-otp", response_model=ResetTokenOut)
def verify_email_reset_otp(data: EmailOtpVerify, request: Request, response: Response, db: Database):
    """Step 2 (email): swap a correct reset code for a reset token. Step 3 is /password/reset."""
    response.headers["Cache-Control"] = "no-store"  # the token is a secret
    return service.verify_email_reset_otp(db, data.email, data.code, _client_ip(request))


async def handle_auth_error(_request: Request, exc: Exception) -> JSONResponse:
    """Turn our AuthError problems into a clean JSON reply."""
    content = {"detail": str(exc)}
    if getattr(exc, "error_code", None):
        content["code"] = exc.error_code
    content.update(getattr(exc, "extra", {}))
    headers = {}
    if "retry_after" in content:
        headers["Retry-After"] = str(content["retry_after"])
    return JSONResponse(
        status_code=getattr(exc, "status_code", status.HTTP_400_BAD_REQUEST),
        content=content,
        headers=headers,
    )