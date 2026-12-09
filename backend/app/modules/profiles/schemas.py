"""Request and response shapes for the signed-in user's own profile."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Bio = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ProfileOut(BaseModel):
    id: UUID
    full_name: str
    email: str | None
    email_verified: bool
    mobile: str | None
    mobile_verified: bool
    roles: list[str]
    verified: bool  # identity (national ID) verification
    photo_url: str | None  # photo upload is not implemented yet: always null
    area_id: int | None
    member_since: datetime
    rating: float | None
    completed_jobs: int
    bio: str  # workers only; "" for clients
    skill_ids: list[int]  # workers only


class ProfileUpdate(BaseModel):
    """Only the fields that are sent are changed. area_id: null clears the area."""

    model_config = ConfigDict(extra="forbid")

    full_name: FullName | None = None
    area_id: int | None = None
    bio: Bio | None = None


class SkillsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_ids: list[int] = Field(max_length=100)


class SkillOut(BaseModel):
    id: int
    name: str
    category: str


class AreaOut(BaseModel):
    id: int
    name: str


class DistrictOut(BaseModel):
    id: int
    name: str
    areas: list[AreaOut]


class DivisionOut(BaseModel):
    id: int
    name: str
    districts: list[DistrictOut]
