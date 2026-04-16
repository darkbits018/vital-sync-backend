"""
Notification service - handles both in-app (DB) and push (FCM) notifications.
All notifications are stored in DB first, then pushed via FCM if tokens exist.
"""
import os
import json
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.notification import Notification, PushSubscription

logger = logging.getLogger(__name__)


class FCMService:
    """Firebase Cloud Messaging - sends push notifications to devices"""

    _initialized = False
    _app = None

    @classmethod
    def initialize(cls):
        """Initialize Firebase Admin SDK (called once at startup)"""
        if cls._initialized:
            return

        try:
            import firebase_admin
            from firebase_admin import credentials

            # Support both file path and JSON string in env
            service_account_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
            service_account_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_KEY")

            if service_account_json:
                cred_dict = json.loads(service_account_json)
                cred = credentials.Certificate(cred_dict)
            elif service_account_path and os.path.exists(service_account_path):
                cred = credentials.Certificate(service_account_path)
            else:
                logger.warning("Firebase credentials not configured - push notifications disabled")
                return

            if not firebase_admin._apps:
                cls._app = firebase_admin.initialize_app(cred)
            else:
                cls._app = firebase_admin.get_app()

            cls._initialized = True
            logger.info("Firebase Admin SDK initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Firebase: {e}")

    @classmethod
    def send_to_token(cls, fcm_token: str, title: str, body: str,
                      data: Optional[Dict[str, str]] = None) -> bool:
        """Send push notification to a single FCM token"""
        if not cls._initialized:
            return False

        try:
            from firebase_admin import messaging

            message = messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                data=data or {},
                token=fcm_token,
                android=messaging.AndroidConfig(
                    priority="high",
                    notification=messaging.AndroidNotification(
                        icon="ic_notification",
                        color="#4CAF50"
                    )
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(badge=1, sound="default")
                    )
                )
            )

            messaging.send(message)
            return True

        except Exception as e:
            logger.error(f"FCM send failed for token {fcm_token[:20]}...: {e}")
            return False

    @classmethod
    def send_to_tokens(cls, fcm_tokens: List[str], title: str, body: str,
                       data: Optional[Dict[str, str]] = None) -> Dict[str, int]:
        """Send to multiple tokens, returns {success: N, failed: N}"""
        if not cls._initialized or not fcm_tokens:
            return {"success": 0, "failed": len(fcm_tokens)}

        try:
            from firebase_admin import messaging

            messages = [
                messaging.Message(
                    notification=messaging.Notification(title=title, body=body),
                    data=data or {},
                    token=token
                )
                for token in fcm_tokens
            ]

            response = messaging.send_each(messages)
            return {
                "success": response.success_count,
                "failed": response.failure_count
            }

        except Exception as e:
            logger.error(f"FCM batch send failed: {e}")
            return {"success": 0, "failed": len(fcm_tokens)}


class NotificationService:
    """
    Main notification service.
    Creates in-app notification in DB, then sends FCM push if tokens exist.
    """

    def __init__(self, db: Session):
        self.db = db

    def send(
        self,
        user_id: str,
        title: str,
        body: str,
        notification_type: str = "system",
        source: str = "system",
        action_url: Optional[str] = None,
        extra_data: Optional[Dict[str, Any]] = None,
        send_push: bool = True
    ) -> Notification:
        """
        Create in-app notification and optionally send FCM push.
        Always stores in DB regardless of push success.
        """
        # 1. Store in-app notification
        notification = Notification(
            user_id=user_id,
            title=title,
            body=body,
            notification_type=notification_type,
            source=source,
            action_url=action_url,
            extra_data=extra_data or {}
        )
        self.db.add(notification)
        self.db.flush()  # get ID before push

        # 2. Send FCM push if requested
        if send_push:
            tokens = self._get_active_tokens(user_id)
            if tokens:
                fcm_data = {"notification_id": str(notification.id), "type": notification_type}
                if action_url:
                    fcm_data["action_url"] = action_url

                result = FCMService.send_to_tokens(tokens, title, body, fcm_data)
                notification.is_push_sent = result["success"] > 0

        self.db.commit()
        self.db.refresh(notification)
        return notification

    def send_bulk(self, user_ids: List[str], title: str, body: str,
                  notification_type: str = "system", source: str = "system") -> int:
        """Send same notification to multiple users"""
        count = 0
        for user_id in user_ids:
            try:
                self.send(user_id, title, body, notification_type, source)
                count += 1
            except Exception as e:
                logger.error(f"Failed to send notification to {user_id}: {e}")
        return count

    def get_user_notifications(self, user_id: str, unread_only: bool = False,
                               limit: int = 50, offset: int = 0):
        """Get notifications for a user"""
        query = self.db.query(Notification).filter(Notification.user_id == user_id)
        if unread_only:
            query = query.filter(Notification.is_read == False)
        return query.order_by(Notification.created_at.desc()).offset(offset).limit(limit).all()

    def get_unread_count(self, user_id: str) -> int:
        return self.db.query(Notification).filter(
            and_(Notification.user_id == user_id, Notification.is_read == False)
        ).count()

    def mark_read(self, notification_id: str, user_id: str) -> bool:
        notification = self.db.query(Notification).filter(
            and_(Notification.id == notification_id, Notification.user_id == user_id)
        ).first()
        if notification:
            notification.is_read = True
            notification.read_at = datetime.utcnow()
            self.db.commit()
            return True
        return False

    def mark_all_read(self, user_id: str) -> int:
        count = self.db.query(Notification).filter(
            and_(Notification.user_id == user_id, Notification.is_read == False)
        ).update({"is_read": True, "read_at": datetime.utcnow()})
        self.db.commit()
        return count

    def register_push_token(self, user_id: str, fcm_token: str,
                             device_name: Optional[str] = None,
                             platform: Optional[str] = None) -> PushSubscription:
        """Register or update an FCM token for a user"""
        # Check if token already exists
        existing = self.db.query(PushSubscription).filter(
            PushSubscription.fcm_token == fcm_token
        ).first()

        if existing:
            existing.user_id = user_id
            existing.is_active = True
            existing.last_used_at = datetime.utcnow()
            if device_name:
                existing.device_name = device_name
            if platform:
                existing.platform = platform
            self.db.commit()
            return existing

        subscription = PushSubscription(
            user_id=user_id,
            fcm_token=fcm_token,
            device_name=device_name,
            platform=platform
        )
        self.db.add(subscription)
        self.db.commit()
        self.db.refresh(subscription)
        return subscription

    def deregister_push_token(self, fcm_token: str) -> bool:
        """Deactivate an FCM token (called when token expires or user logs out)"""
        sub = self.db.query(PushSubscription).filter(
            PushSubscription.fcm_token == fcm_token
        ).first()
        if sub:
            sub.is_active = False
            self.db.commit()
            return True
        return False

    def _get_active_tokens(self, user_id: str) -> List[str]:
        """Get all active FCM tokens for a user"""
        subs = self.db.query(PushSubscription).filter(
            and_(
                PushSubscription.user_id == user_id,
                PushSubscription.is_active == True
            )
        ).all()
        return [s.fcm_token for s in subs]
