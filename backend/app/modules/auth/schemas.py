"""Request and response shapes for the auth endpoints."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    SecretStr,
    StringConstraints,
)

# Full name: spaces at the ends are removed, 1 to 100 characters (the database allows 100)
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]

# Email: must look like name@site.com, and is always saved in lowercase
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=254,
        pattern=r"^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$",
    ),
    AfterValidator(str.lower),
]


def normalize_phone(phone: str) -> str:
    """Turn 01712345678 into +8801712345678, which is the form the database stores."""
    if phone.startswith("01"):
        return "+880" + phone[1:]
    return phone


# Phone: only Bangladeshi mobile numbers (01X... or +8801X..., where X is 3 to 9)
Phone = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        pattern=r"^(?:\+8801[3-9][0-9]{8}|01[3-9][0-9]{8})$",
    ),
    AfterValidator(normalize_phone),
]


def check_password(value: SecretStr) -> SecretStr:
    """The password rules, shared by signup and password reset."""
    text = value.get_secret_value()
    if len(text) < 8:
        raise ValueError("Password must be at least 8 characters")
    if len(text.encode("utf-8")) > 72:
        raise ValueError("Password is too long (72 bytes at most)")
    return value


# A new password: SecretStr stops it from showing up in logs
NewPassword = Annotated[SecretStr, AfterValidator(check_password)]

OtpCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9]{6}$")]


class RegisterRequest(BaseModel):
    """What the user sends when creating an account."""

    model_config = ConfigDict(extra="forbid")  # unknown fields are rejected

    full_name: FullName
    email: Email
    phone: Phone
    password: NewPassword
    role: Literal["client", "worker"]


class AccountOut(BaseModel):
    """What we send back. It never includes the password or its hash."""

    id: UUID
    full_name: str
    email: str | None
    phone: str | None
    status: str
    phone_verified_at: datetime | None
    email_verified_at: datetime | None = None
    roles: list[str]

class PhoneOtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: Phone


class PhoneOtpVerify(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: Phone
    code: OtpCode


class MessageOut(BaseModel):
    message: str

class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: SecretStr


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds until the token stops working
    account: AccountOut


# ---------- password reset ----------


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: Phone


class ResetOtpVerify(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: Phone
    code: OtpCode


class ResetTokenOut(BaseModel):
    reset_token: str
    expires_in: int  # seconds until the reset token stops working


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reset_token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=200)]
    new_password: NewPassword


# ---------- email OTP ----------


class EmailOtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class EmailOtpVerify(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    code: OtpCode


class OtpSentOut(BaseModel):
    """Same reply whether or not a code was actually sent."""

    message: str
    expires_in: int  # seconds a new code stays valid
    resend_after: int  # seconds before another code can be requested


# ---------- change password (signed in) ----------


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: SecretStr
    new_password: NewPassword


class TokenOut(BaseModel):
    """A fresh login token: changing the password signs out every older token, including this one."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
