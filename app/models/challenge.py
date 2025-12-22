"""
Challenge and competition related models
"""
import uuid
from datetime import datetime, date
from sqlalchemy import Column, String, Integer, Float, DateTime, Date, ForeignKey, Text, Boolean, Enum, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class ChallengeCategoryEnum(str, enum.Enum):
    steps = "steps"
    workouts = "workouts"
    meals = "meals"
    weight = "weight"
    custom = "custom"


class ChallengeStatusEnum(str, enum.Enum):
    upcoming = "upcoming"
    active = "active"
    completed = "completed"
    cancelled = "cancelled"


class GoalTypeEnum(str, enum.Enum):
    total = "total"
    daily_average = "daily_average"
    streak = "streak"
    target_value = "target_value"


class Challenge(Base):
    __tablename__ = "challenges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    creator_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    is_public = Column(Boolean, default=False)
    rules = Column(Text, nullable=False)
    rewards = Column(Text, nullable=False)
    category = Column(Enum(ChallengeCategoryEnum), nullable=False)
    max_members = Column(Integer, nullable=False)  # 2-1000
    image_url = Column(String, nullable=True)
    status = Column(Enum(ChallengeStatusEnum), default=ChallengeStatusEnum.upcoming)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    creator = relationship("User", back_populates="created_challenges")
    goals = relationship("ChallengeGoal", back_populates="challenge", cascade="all, delete-orphan")
    members = relationship("ChallengeMember", back_populates="challenge")
    progress_records = relationship("ChallengeProgress", back_populates="challenge")

    def __repr__(self):
        return f"<Challenge(id={self.id}, name='{self.name}', category={self.category})>"


class ChallengeGoal(Base):
    __tablename__ = "challenge_goals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    challenge_id = Column(UUID(as_uuid=True), ForeignKey("challenges.id"), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    target_value = Column(Float, nullable=False)    # 1-1000000
    unit = Column(String(20), nullable=False)
    goal_type = Column(Enum(GoalTypeEnum), nullable=False)
    deadline = Column(Date, nullable=True)
    is_required = Column(Boolean, default=True)
    weight = Column(Float, default=1.0)  # For scoring multiple goals
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    challenge = relationship("Challenge", back_populates="goals")

    def __repr__(self):
        return f"<ChallengeGoal(id={self.id}, name='{self.name}', target_value={self.target_value})>"


class ChallengeMember(Base):
    __tablename__ = "challenge_members"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    challenge_id = Column(UUID(as_uuid=True), ForeignKey("challenges.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    joined_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    current_score = Column(Float, default=0.0)
    rank = Column(Integer, nullable=True)
    completion_percentage = Column(Float, default=0.0)

    # Relationships
    challenge = relationship("Challenge", back_populates="members")
    user = relationship("User", back_populates="challenge_memberships")
    progress_records = relationship("ChallengeProgress", back_populates="member")

    def __repr__(self):
        return f"<ChallengeMember(challenge_id={self.challenge_id}, user_id={self.user_id}, score={self.current_score})>"


class ChallengeProgress(Base):
    __tablename__ = "challenge_progress"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    challenge_id = Column(UUID(as_uuid=True), ForeignKey("challenges.id"), nullable=False)
    member_id = Column(UUID(as_uuid=True), ForeignKey("challenge_members.id"), nullable=False)
    goal_id = Column(UUID(as_uuid=True), ForeignKey("challenge_goals.id"), nullable=False)
    current_value = Column(Float, nullable=False, default=0.0)
    progress_date = Column(Date, nullable=False, default=date.today)
    notes = Column(Text, nullable=True)
    metadata = Column(JSON, nullable=True)  # Additional progress data
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    challenge = relationship("Challenge", back_populates="progress_records")
    member = relationship("ChallengeMember", back_populates="progress_records")
    goal = relationship("ChallengeGoal")

    def __repr__(self):
        return f"<ChallengeProgress(id={self.id}, current_value={self.current_value}, date={self.progress_date})>"