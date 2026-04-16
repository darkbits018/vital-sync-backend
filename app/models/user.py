"""
User and profile related models
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class GenderEnum(str, enum.Enum):
    male = "male"
    female = "female"
    other = "other"


class GoalEnum(str, enum.Enum):
    lose_weight = "lose_weight"
    gain_weight = "gain_weight"
    maintain = "maintain"
    build_muscle = "build_muscle"


class ActivityLevelEnum(str, enum.Enum):
    sedentary = "sedentary"
    light = "light"
    moderate = "moderate"
    active = "active"
    very_active = "very_active"


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    firebase_uid = Column(String, unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    height = Column(Integer, nullable=False)  # cm
    weight = Column(Float, nullable=False)    # kg
    age = Column(Integer, nullable=False)
    gender = Column(Enum(GenderEnum), nullable=False)
    goal = Column(Enum(GoalEnum), nullable=False)
    activity_level = Column(Enum(ActivityLevelEnum), nullable=False)
    is_achievements_public = Column(Boolean, default=False)
    avatar_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    macro_targets = relationship("MacroTargets", back_populates="user", uselist=False)
    meals = relationship("Meal", back_populates="user")
    workouts = relationship("Workout", back_populates="user")
    medicines = relationship("Medicine", back_populates="user")
    
    # Social relationships
    sent_friend_requests = relationship("FriendRequest", foreign_keys="FriendRequest.sender_id", back_populates="sender")
    received_friend_requests = relationship("FriendRequest", foreign_keys="FriendRequest.receiver_id", back_populates="receiver")
    
    # Group memberships
    group_memberships = relationship("GroupMember", back_populates="user")
    
    # Challenge memberships
    challenge_memberships = relationship("ChallengeMember", back_populates="user")
    created_challenges = relationship("Challenge", back_populates="creator")
    
    # Rewards and Achievements
    user_rewards = relationship("UserReward", back_populates="user")
    user_achievements = relationship("UserAchievement", back_populates="user")
    user_points = relationship("UserPoints", back_populates="user", uselist=False)

    # AI Agent
    agent_memories = relationship("AgentMemory", back_populates="user", cascade="all, delete-orphan")
    agent_sessions = relationship("AgentSession", back_populates="user", cascade="all, delete-orphan")

    # Notifications
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    push_subscriptions = relationship("PushSubscription", back_populates="user", cascade="all, delete-orphan")


class MacroTargets(Base):
    __tablename__ = "macro_targets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True)
    calories = Column(Integer, nullable=False)  # 800-5000
    protein = Column(Integer, nullable=False)   # 20-500g
    carbs = Column(Integer, nullable=False)     # 50-800g
    fat = Column(Integer, nullable=False)       # 20-300g
    fiber = Column(Integer, nullable=True)      # 10-100g
    sugar = Column(Integer, nullable=True)      # 0-200g
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="macro_targets")