"""Response shapes for notifications."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class NotificationOut(BaseModel):
    id: UUID
    type: str  # the notification type code, e.g. "proposal_received"
    category: str  # job, money, account, safety, chat or review
    title: str
    message: str
    job_id: UUID | None  # the task to open when the notification is clicked
    is_read: bool
    created_at: datetime


class NotificationListOut(BaseModel):
    items: list[NotificationOut]
    total: int
    unread_count: int
    limit: int
    offset: int


class UnreadCountOut(BaseModel):
    unread_count: int


class PreferenceOut(BaseModel):
    type: str
    category: str
    title: str
    mandatory: bool  # mandatory types always email, and the user cannot turn them off
    email_enabled: bool


class PreferenceListOut(BaseModel):
    items: list[PreferenceOut]


class PreferenceChange(BaseModel):
    type: str = Field(min_length=1, max_length=40)
    email_enabled: bool


class PreferenceUpdate(BaseModel):
    items: list[PreferenceChange] = Field(min_length=1, max_length=50)
