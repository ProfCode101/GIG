"""Request and response shapes for the worker task features."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
DeliveryUnit = Literal["hours", "days", "weeks", "months"]


class ApplyRequest(BaseModel):
    """What a worker sends to apply for a task."""

    model_config = ConfigDict(extra="forbid")

    message: Message
    bid_taka: int | None = Field(default=None, gt=0, description="Your price in taka (whole numbers)")
    delivery_value: int | None = Field(default=None, gt=0)
    delivery_unit: DeliveryUnit | None = None

    @model_validator(mode="after")
    def delivery_needs_both(self):
        if (self.delivery_value is None) != (self.delivery_unit is None):
            raise ValueError("Send both delivery_value and delivery_unit, or neither")
        return self


class TaskSummary(BaseModel):
    """One task in the browse list."""

    id: UUID
    title: str
    summary: str
    budget_taka: int
    duration_value: int
    duration_unit: str
    deadline_at: datetime
    is_remote: bool
    category_id: int
    category_name: str
    district_name: str | None
    area_name: str | None
    applications: str  
    posted_at: datetime


class TaskListOut(BaseModel):
    items: list[TaskSummary]
    total: int
    limit: int
    offset: int


class SkillOut(BaseModel):
    id: int
    name: str


class MyApplicationBrief(BaseModel):
    """Shown on a task the worker has already applied to."""

    application_id: UUID
    status: str


class TaskDetail(TaskSummary):
    """The full view of one task."""

    description: str
    skills: list[SkillOut]
    my_application: MyApplicationBrief | None


class ApplicationOut(BaseModel):
    application_id: UUID
    job_id: UUID
    job_title: str
    job_status: str
    message: str
    bid_taka: int
    job_budget_taka: int
    delivery_value: int
    delivery_unit: str
    status: str 
    rejection_reason: str | None
    applied_at: datetime
    withdrawn_at: datetime | None
    can_withdraw: bool


class ApplicationSummary(BaseModel):
    """One application in the 'my applications' list."""

    application_id: UUID
    job_id: UUID
    job_title: str
    job_status: str
    status: str
    bid_taka: int
    job_budget_taka: int
    delivery_value: int
    delivery_unit: str
    applied_at: datetime
    deadline_at: datetime
    can_withdraw: bool


class ApplicationListOut(BaseModel):
    items: list[ApplicationSummary]
    total: int
    limit: int
    offset: int