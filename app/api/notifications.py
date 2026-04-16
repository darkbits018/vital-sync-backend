"""Notification API endpoints - in-app + push subscription management"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
from uuid import UUID

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class NotificationResponse(BaseModel):
    id: UUID
    title: str
    body: str
    notification_type: str
    source: str
    action_url: Optional[str]
    is_read: bool
    is_push_sent: bool
    created_at: datetime

    class Config:
        from_attributes = True


class PushTokenRequest(BaseModel):
    fcm_token: str
    device_name: Optional[str] = None
    platform: Optional[str] = None  # "ios", "android", "web"


class MarkReadRequest(BaseModel):
    notification_ids: Optional[List[str]] = None  # None = mark all


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("", response_model=List[NotificationResponse])
async def get_notifications(
    unread_only: bool = False,
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's notifications"""
    service = NotificationService(db)
    return service.get_user_notifications(
        str(current_user.id), unread_only=unread_only, limit=limit, offset=offset
    )


@router.get("/unread-count")
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get count of unread notifications"""
    service = NotificationService(db)
    count = service.get_unread_count(str(current_user.id))
    return {"unread_count": count}


@router.post("/mark-read")
async def mark_notifications_read(
    request: MarkReadRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Mark specific notifications or all as read"""
    service = NotificationService(db)

    if request.notification_ids:
        count = 0
        for nid in request.notification_ids:
            if service.mark_read(nid, str(current_user.id)):
                count += 1
        return {"marked_read": count}
    else:
        count = service.mark_all_read(str(current_user.id))
        return {"marked_read": count}


@router.post("/push-subscribe")
async def subscribe_push(
    request: PushTokenRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Register FCM token for push notifications"""
    service = NotificationService(db)
    subscription = service.register_push_token(
        user_id=str(current_user.id),
        fcm_token=request.fcm_token,
        device_name=request.device_name,
        platform=request.platform
    )
    return {"success": True, "subscription_id": str(subscription.id)}


@router.post("/push-unsubscribe")
async def unsubscribe_push(
    request: PushTokenRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Deregister FCM token (logout or token refresh)"""
    service = NotificationService(db)
    success = service.deregister_push_token(request.fcm_token)
    return {"success": success}
