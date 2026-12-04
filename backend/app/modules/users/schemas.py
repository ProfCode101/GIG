from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    SecretStr,
    StringConstraints,
    field_validator,
)

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=254,
        pattern=r"^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$",
    ),
    AfterValidator(str.lower),
]


def normalize_mobile(mobile: str) -> str:
    if mobile.startswith("01"):
        return "+880" + mobile[1:]
    return mobile


Mobile = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        pattern=r"^(?:\+880|0)1[3-9][0-9]{8}$",
    ),
    AfterValidator(normalize_mobile),
]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: FullName
    email: Email
    mobile_e164: Mobile
    password: SecretStr


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: FullName | None = None
    email: Email | None = None
    mobile_e164: Mobile | None = None

    @field_validator("full_name", "email", "mobile_e164")
    @classmethod
    def reject_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str | None
    mobile_e164: str | None
    email_verified_at: datetime | None
    mobile_verified_at: datetime | None
    status: str
    verification_status: str
    verified_at: datetime | None
    avatar_file_id: UUID | None
    created_at: datetime
    updated_at: datetime
