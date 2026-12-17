"""
Unified Smart Notification Endpoints for StudyOrbit AI.
Provides categorized notification retrieval, unread counts, read state updates,
and student notification preference management.
"""

from typing import Dict, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.scheduling import (
    NotificationListResponse,
    NotificationRead,
    NotificationUnreadCountResponse,
    StudentNotificationPreferencesSchema,
)
from app.services.notification_service import notification_service

router = APIRouter(prefix="/notifications", tags=["Smart Notifications"])


@router.get(
    "",
    response_model=NotificationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List categorized notifications for authenticated user",
)
def list_notifications(
    category: Optional[str] = Query(None, description="Filter by notification_type or 'all'"),
    unread_only: bool = Query(False),
    sync: bool = Query(True),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    items, total, unread_count = notification_service.list_notifications_paginated(
        db=db,
        user_id=current_user.id,
        sync=sync,
        category=category,
        unread_only=unread_only,
        limit=limit,
        offset=offset,
    )
    return NotificationListResponse(
        notifications=[NotificationRead.model_validate(item) for item in items],
        total=total,
        unread_count=unread_count,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/unread-count",
    response_model=NotificationUnreadCountResponse,
    status_code=status.HTTP_200_OK,
    summary="Get unread notification count",
)
def get_unread_count(
    sync: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationUnreadCountResponse:
    count = notification_service.get_unread_count(db, current_user.id, sync=sync)
    return NotificationUnreadCountResponse(unread_count=count)


@router.post(
    "/{notification_id}/read",
    response_model=NotificationRead,
    status_code=status.HTTP_200_OK,
    summary="Mark a single notification as read",
)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationRead:
    n = notification_service.mark_read(db, current_user.id, notification_id)
    return NotificationRead.model_validate(n)


@router.post(
    "/read-all",
    status_code=status.HTTP_200_OK,
    summary="Mark all notifications (or one category) as read",
)
def mark_all_notifications_read(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, int]:
    count = notification_service.mark_all_read(db, current_user.id, category=category)
    return {"marked_read": count}


@router.get(
    "/preferences",
    response_model=StudentNotificationPreferencesSchema,
    status_code=status.HTTP_200_OK,
    summary="Get current student notification preferences",
)
def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentNotificationPreferencesSchema:
    prefs = notification_service.get_preferences(db, current_user.id)
    return StudentNotificationPreferencesSchema(**prefs)


@router.put(
    "/preferences",
    response_model=StudentNotificationPreferencesSchema,
    status_code=status.HTTP_200_OK,
    summary="Update current student notification preferences",
)
def update_notification_preferences(
    payload: StudentNotificationPreferencesSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentNotificationPreferencesSchema:
    updated = notification_service.update_preferences(db, current_user.id, payload.model_dump())
    return StudentNotificationPreferencesSchema(**updated)
