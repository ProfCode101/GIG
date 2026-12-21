"""Response shapes for notifications."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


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