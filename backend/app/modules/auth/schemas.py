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
    field_validator,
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


class RegisterRequest(BaseModel):
    """What the user sends when creating an account."""

    model_config = ConfigDict(extra="forbid")  # unknown fields are rejected

    full_name: FullName
    email: Email
    phone: Phone
    password: SecretStr  # SecretStr stops the password from showing up in logs
    role: Literal["client", "worker"]

    @field_validator("password")
    @classmethod
    def check_password(cls, value: SecretStr) -> SecretStr:
        text = value.get_secret_value()
        if len(text) < 8:
            raise ValueError("Password must be at least 8 characters")
        if len(text.encode("utf-8")) > 72:
            raise ValueError("Password is too long (72 bytes at most)")
        return value


class AccountOut(BaseModel):
    """What we send back. It never includes the password or its hash."""

    id: UUID
    full_name: str
    email: str | None
    phone: str | None
    status: str
    phone_verified_at: datetime | None
    roles: list[str]

class PhoneOtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: Phone


class PhoneOtpVerify(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: Phone
    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9]{6}$")]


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