from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.jobs.models import POISHA_PER_TAKA

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
PositiveInt = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]
Budget = Annotated[int, Field(
    strict=True,
    ge=100,
    le=9_223_372_036_854_775_807 // POISHA_PER_TAKA,
    description="Task budget in whole Bangladeshi taka",
)]
JobSkillIds = Annotated[list[PositiveInt], Field(max_length=5)]
DurationUnit = Literal["hours", "days", "weeks", "months"]


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: PositiveInt
    title: Title
    description: Description
    budget_tk: Budget
    duration_value: PositiveInt
    duration_unit: DurationUnit
    deadline_at: AwareDatetime
    is_remote: bool = True
    area_id: PositiveInt | None = None
    skill_ids: JobSkillIds = Field(default_factory=list)


class JobUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: PositiveInt | None = None
    title: Title | None = None
    description: Description | None = None
    budget_tk: Budget | None = None
    duration_value: PositiveInt | None = None
    duration_unit: DurationUnit | None = None
    deadline_at: AwareDatetime | None = None
    is_remote: bool | None = None
    area_id: PositiveInt | None = None

    skill_ids: JobSkillIds | None = None

    @model_validator(mode="after")
    def check_nulls(self) -> "JobUpdate":
        for field in self.model_fields_set - {"area_id"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_user_id: UUID
    category_id: int
    title: str
    description: str
    budget_tk: int
    duration_value: int
    duration_unit: DurationUnit
    deadline_at: datetime
    is_remote: bool
    area_id: int | None
    district_id: int | None
    division_id: int | None
    skill_ids: list[int]
    status: str
    created_at: datetime
    updated_at: datetime
