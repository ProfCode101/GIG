"""HTTP endpoints for the notification center (the bell icon and the /notifications page).

This file only defines URLs and checks input; the logic and SQL live in service.py.
Every path starts with /notifications, and every endpoint needs a logged-in user (CurrentUser).

    GET   /notifications                       my notifications, newest first (pinned ones on top)
    GET   /notifications/unread-count          the number on the bell icon
    GET   /notifications/preferences           which notification types also send an email
    PUT   /notifications/preferences           turn email on or off for optional types
    POST  /notifications/read-all              mark every notification as read
    POST  /notifications/{id}/read             mark one notification as read
    PATCH /notifications/{id}/pin              pin or unpin one notification (max 3)

Who creates notifications? Not this file. Other features (applications, payments, reviews, chat,
verification) call service.notify() or the database function gig.notify().
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.notifications import service
from app.modules.notifications.schemas import (
    NotificationListOut,
    PinCount,
    PreferenceListOut,
    PreferenceUpdate,
    UnreadCountOut,
)

# "tags" groups these endpoints together on the API docs page (/docs).
router = APIRouter(prefix="/notifications", tags=["Notifications"])
# A database session, supplied by get_db for each request and closed afterwards.
Database = Annotated[Session, Depends(get_db)]

# How the pieces fit in each endpoint below:
#   user: CurrentUser   -> FastAPI checks the login token first; no valid token gives 401
#   db: Database        -> a database session for this request
#   response_model=...  -> the JSON shape sent back (schemas.py); fields not listed there are dropped


# --- Reading notifications ---


@router.get("", response_model=NotificationListOut)
def my_notifications(
    user: CurrentUser,
    db: Database,
    # Query parameters come from the URL, e.g. /notifications?unread_only=true&limit=20&offset=0
    unread_only: Annotated[bool, Query(description="Show only notifications I have not read")] = False,
    # Pagination: ge/le reject values outside the range with 422 before the function runs.
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """My notifications, newest first."""
    return service.list_notifications(db, user.id, unread_only=unread_only, limit=limit, offset=offset)


@router.get("/unread-count", response_model=UnreadCountOut)
def unread_count(user: CurrentUser, db: Database):
    """How many notifications I have not read yet (for the bell icon)."""
    return service.unread_count(db, user.id)


# --- Email preferences (the panel on the right of the notifications page) ---


@router.get("/preferences", response_model=PreferenceListOut)
def my_preferences(user: CurrentUser, db: Database):
    """Which notification types also arrive by email. Mandatory ones cannot be turned off."""
    return service.list_preferences(db, user.id)


@router.put("/preferences", response_model=PreferenceListOut)
def update_my_preferences(data: PreferenceUpdate, user: CurrentUser, db: Database):
    """Turn email on or off for optional notification types."""
    # "data" is the JSON body, checked against PreferenceUpdate. It is turned into simple
    # (type, enabled) pairs so the service does not depend on the request shape.
    return service.update_preferences(db, user.id, [(item.type, item.email_enabled) for item in data.items])


# --- Changing notifications: mark as read, pin ---
# Each returns the new count, so the frontend can update the bell without asking again.


@router.post("/read-all", response_model=UnreadCountOut)
def mark_all_read(user: CurrentUser, db: Database):
    """Mark all my notifications as read."""
    return service.mark_all_read(db, user.id)


@router.post("/{notification_id}/read", response_model=UnreadCountOut)
def mark_read(notification_id: UUID, user: CurrentUser, db: Database):
    """Mark one notification as read."""
    # notification_id comes from the URL; a non-UUID value gives 422 automatically.
    # user.id is passed on so that nobody can mark someone else's notification.
    return service.mark_read(db, user.id, notification_id)


@router.patch("/{notification_id}/pin", response_model=PinCount)
def pin_notification(notification_id: UUID, user: CurrentUser, db: Database):
    """Pin or unpin one of my notifications. At most 3 can be pinned; pinning does not mark it read."""
    # PATCH because it changes one field of an existing notification. It is a toggle:
    # calling it again undoes it. Errors: 404 not mine or missing, 409 already 3 pinned.
    return service.pin_notification(db, user.id, notification_id)