from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.notifications import service
from app.modules.notifications.schemas import (
    NotificationListOut,
    PreferenceListOut,
    PreferenceUpdate,
    UnreadCountOut,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])
Database = Annotated[Session, Depends(get_db)]


@router.get("", response_model=NotificationListOut)
def my_notifications(
    user: CurrentUser,
    db: Database,
    unread_only: Annotated[bool, Query(description="Show only notifications I have not read")] = False,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """My notifications, newest first."""
    return service.list_notifications(db, user.id, unread_only=unread_only, limit=limit, offset=offset)


@router.get("/unread-count", response_model=UnreadCountOut)
def unread_count(user: CurrentUser, db: Database):
    """How many notifications I have not read yet (for the bell icon)."""
    return service.unread_count(db, user.id)


@router.get("/preferences", response_model=PreferenceListOut)
def my_preferences(user: CurrentUser, db: Database):
    """Which notification types also arrive by email. Mandatory ones cannot be turned off."""
    return service.list_preferences(db, user.id)


@router.put("/preferences", response_model=PreferenceListOut)
def update_my_preferences(data: PreferenceUpdate, user: CurrentUser, db: Database):
    """Turn email on or off for optional notification types."""
    return service.update_preferences(db, user.id, [(item.type, item.email_enabled) for item in data.items])


@router.post("/read-all", response_model=UnreadCountOut)
def mark_all_read(user: CurrentUser, db: Database):
    """Mark all my notifications as read."""
    return service.mark_all_read(db, user.id)


@router.post("/{notification_id}/read", response_model=UnreadCountOut)
def mark_read(notification_id: UUID, user: CurrentUser, db: Database):
    """Mark one notification as read."""
    return service.mark_read(db, user.id, notification_id)