"""Notification models - in-app + push notification storage"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.database import Base


class Notification(Base):
    """In-app notification stored in DB - shown in notification bell"""
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
                     nullable=False, index=True)

    # Notification content
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)

    # Type for frontend routing/icons
    # 'nutrition', 'workout', 'medicine', 'goal', 'achievement', 'system'
    notification_type = Column(String(50), nullable=False, default="system")

    # Source: 'ai_agent', 'medicine_reminder', 'achievement', 'social', 'system'
    source = Column(String(50), nullable=False, default="system")

    # Optional deep-link data for frontend
    action_url = Column(String(500), nullable=True)
    extra_data = Column(JSONB, nullable=True)

    # State
    is_read = Column(Boolean, default=False, nullable=False)
    is_push_sent = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    read_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="notifications")

    __table_args__ = (
        Index("ix_notifications_user_unread", "user_id", "is_read"),
    )

    def __repr__(self):
        return f"<Notification(user={self.user_id}, type={self.notification_type}, read={self.is_read})>"


class PushSubscription(Base):
    """FCM device token per user - supports multiple devices"""
    __tablename__ = "push_subscriptions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
                     nullable=False, index=True)

    # FCM device token
    fcm_token = Column(String(500), nullable=False)

    # Device info for management
    device_name = Column(String(100), nullable=True)   # "iPhone 15", "Chrome on Mac"
    platform = Column(String(20), nullable=True)        # "ios", "android", "web"

    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_used_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="push_subscriptions")

    def __repr__(self):
        return f"<PushSubscription(user={self.user_id}, platform={self.platform})>"
