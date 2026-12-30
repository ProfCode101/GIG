"""Request and response shapes for notifications (Pydantic models).

FastAPI uses these in two ways: to check incoming JSON (requests) and to build outgoing JSON
(response_model in api.py). A field that is not listed in a response model is left out of the
response, even if service.py returns it.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class NotificationOut(BaseModel):
    """One notification as the frontend sees it (AppNotification in frontend types.ts)."""

    id: UUID
    type: str  # the notification type code, e.g. "proposal_received"
    category: str  # job, money, account, safety, chat or review
    title: str
    message: str
    job_id: UUID | None  # the task to open when the notification is clicked
    is_read: bool
    created_at: datetime
    is_pinned: bool  # pinned notifications are listed first; at most 3


class NotificationListOut(BaseModel):
    """One page of notifications, plus the numbers the page needs."""

    items: list[NotificationOut]
    total: int  # all matches, not just this page; used for "Load more"
    unread_count: int  # for the bell and the "Unread" tab badge
    limit: int
    offset: int


class UnreadCountOut(BaseModel):
    """Returned by the bell poll and by every "mark read" action."""

    unread_count: int

class PinCount(BaseModel):
    """Returned by PATCH /notifications/{id}/pin."""

    is_pinned: bool  # the new state of the notification
    pin_count: int  # how many of my notifications are pinned now (at most 3)


class PreferenceOut(BaseModel):
    """One row of the email preferences panel."""

    type: str
    category: str
    title: str
    mandatory: bool  # mandatory types always email, and the user cannot turn them off
    email_enabled: bool


class PreferenceListOut(BaseModel):
    items: list[PreferenceOut]


class PreferenceChange(BaseModel):
    """One switch the user flipped. Field() limits give 422 for bad input."""

    type: str = Field(min_length=1, max_length=40)
    email_enabled: bool


class PreferenceUpdate(BaseModel):
    """The PUT /notifications/preferences body: 1 to 50 changes at once."""

    items: list[PreferenceChange] = Field(min_length=1, max_length=50)
