"""
Rewards and Achievements Database Models
"""
from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, ForeignKey, Enum as SQLEnum, JSON, Float
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
import uuid
import enum

from app.database import Base


class RewardTypeEnum(enum.Enum):
    """Types of rewards available"""
    badge = "badge"
    points = "points"
    discount = "discount"
    coupon = "coupon"
    achievement = "achievement"
    special = "special"


class RewardStatusEnum(enum.Enum):
    """Status of rewards"""
    available = "available"
    claimed = "claimed"
    expired = "expired"
    locked = "locked"


class AchievementTypeEnum(enum.Enum):
    """Types of achievements"""
    milestone = "milestone"
    streak = "streak"
    goal_completion = "goal_completion"
    social = "social"
    special = "special"
    first_time = "first_time"


class AchievementCategoryEnum(enum.Enum):
    """Categories of achievements"""
    nutrition = "nutrition"
    workout = "workout"
    medicine = "medicine"
    social = "social"
    challenge = "challenge"
    general = "general"


class DifficultyEnum(enum.Enum):
    """Difficulty levels"""
    easy = "easy"
    medium = "medium"
    hard = "hard"
    legendary = "legendary"


class Reward(Base):
    """Reward model for the rewards system"""
    __tablename__ = "rewards"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    reward_type = Column(SQLEnum(RewardTypeEnum), nullable=False)
    value = Column(String(100), nullable=True)  # Points, discount amount, etc.
    image_url = Column(String(500), nullable=True)
    icon_url = Column(String(500), nullable=True)
    
    # Availability
    is_active = Column(Boolean, default=True)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    max_claims = Column(Integer, nullable=True)  # Max number of times this can be claimed
    current_claims = Column(Integer, default=0)
    
    # Requirements
    required_points = Column(Integer, nullable=True)
    required_achievement_ids = Column(JSON, nullable=True)  # List of achievement IDs
    required_challenge_ids = Column(JSON, nullable=True)  # List of challenge IDs
    
    # Metadata
    metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user_rewards = relationship("UserReward", back_populates="reward")


class UserReward(Base):
    """User's claimed rewards"""
    __tablename__ = "user_rewards"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    reward_id = Column(UUID(as_uuid=True), ForeignKey("rewards.id"), nullable=False)
    
    status = Column(SQLEnum(RewardStatusEnum), default=RewardStatusEnum.claimed)
    claimed_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
    used_at = Column(DateTime, nullable=True)
    
    # Metadata for tracking usage
    metadata = Column(JSON, nullable=True)
    notes = Column(Text, nullable=True)

    # Relationships
    user = relationship("User", back_populates="user_rewards")
    reward = relationship("Reward", back_populates="user_rewards")


class Achievement(Base):
    """Achievement definitions"""
    __tablename__ = "achievements"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    achievement_type = Column(SQLEnum(AchievementTypeEnum), nullable=False)
    category = Column(SQLEnum(AchievementCategoryEnum), nullable=False)
    difficulty = Column(SQLEnum(DifficultyEnum), default=DifficultyEnum.easy)
    
    # Visual elements
    icon_url = Column(String(500), nullable=True)
    badge_url = Column(String(500), nullable=True)
    color = Column(String(7), nullable=True)  # Hex color code
    
    # Requirements and criteria
    target_value = Column(Float, nullable=True)  # Target value to achieve
    target_unit = Column(String(50), nullable=True)  # Unit of measurement
    criteria = Column(JSON, nullable=False)  # Detailed criteria for unlocking
    
    # Rewards
    points_reward = Column(Integer, default=0)
    reward_ids = Column(JSON, nullable=True)  # List of reward IDs unlocked
    
    # Status
    is_active = Column(Boolean, default=True)
    is_hidden = Column(Boolean, default=False)  # Hidden until unlocked
    
    # Metadata
    metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user_achievements = relationship("UserAchievement", back_populates="achievement")


class UserAchievement(Base):
    """User's unlocked achievements"""
    __tablename__ = "user_achievements"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    achievement_id = Column(UUID(as_uuid=True), ForeignKey("achievements.id"), nullable=False)
    
    # Progress tracking
    current_progress = Column(Float, default=0.0)
    target_progress = Column(Float, nullable=False)
    progress_percentage = Column(Float, default=0.0)
    
    # Status
    is_unlocked = Column(Boolean, default=False)
    unlocked_at = Column(DateTime, nullable=True)
    
    # Metadata
    progress_data = Column(JSON, nullable=True)  # Detailed progress tracking
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="user_achievements")
    achievement = relationship("Achievement", back_populates="user_achievements")


class UserPoints(Base):
    """User's points balance and history"""
    __tablename__ = "user_points"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True)
    
    # Points balance
    total_points = Column(Integer, default=0)
    available_points = Column(Integer, default=0)  # Points available to spend
    spent_points = Column(Integer, default=0)
    
    # Lifetime stats
    lifetime_earned = Column(Integer, default=0)
    lifetime_spent = Column(Integer, default=0)
    
    # Metadata
    last_earned_at = Column(DateTime, nullable=True)
    last_spent_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="user_points")
    point_transactions = relationship("PointTransaction", back_populates="user_points")


class PointTransaction(Base):
    """Points transaction history"""
    __tablename__ = "point_transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_points_id = Column(UUID(as_uuid=True), ForeignKey("user_points.id"), nullable=False)
    
    # Transaction details
    amount = Column(Integer, nullable=False)  # Positive for earned, negative for spent
    transaction_type = Column(String(50), nullable=False)  # achievement, reward_claim, etc.
    description = Column(Text, nullable=False)
    
    # References
    reference_id = Column(UUID(as_uuid=True), nullable=True)  # Achievement ID, Reward ID, etc.
    reference_type = Column(String(50), nullable=True)  # achievement, reward, challenge, etc.
    
    # Metadata
    metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user_points = relationship("UserPoints", back_populates="point_transactions")