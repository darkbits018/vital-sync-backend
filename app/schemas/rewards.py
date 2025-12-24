"""
Pydantic schemas for Rewards and Achievements
"""
from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from enum import Enum


class RewardTypeEnum(str, Enum):
    """Types of rewards available"""
    badge = "badge"
    points = "points"
    discount = "discount"
    coupon = "coupon"
    achievement = "achievement"
    special = "special"


class RewardStatusEnum(str, Enum):
    """Status of rewards"""
    available = "available"
    claimed = "claimed"
    expired = "expired"
    locked = "locked"


class AchievementTypeEnum(str, Enum):
    """Types of achievements"""
    milestone = "milestone"
    streak = "streak"
    goal_completion = "goal_completion"
    social = "social"
    special = "special"
    first_time = "first_time"


class AchievementCategoryEnum(str, Enum):
    """Categories of achievements"""
    nutrition = "nutrition"
    workout = "workout"
    medicine = "medicine"
    social = "social"
    challenge = "challenge"
    general = "general"


class DifficultyEnum(str, Enum):
    """Difficulty levels"""
    easy = "easy"
    medium = "medium"
    hard = "hard"
    legendary = "legendary"


# Reward Schemas
class RewardBase(BaseModel):
    """Base reward schema"""
    name: str = Field(..., min_length=1, max_length=100, description="Reward name")
    description: str = Field(..., min_length=1, max_length=1000, description="Reward description")
    reward_type: RewardTypeEnum = Field(..., description="Type of reward")
    value: Optional[str] = Field(None, max_length=100, description="Reward value (points, discount, etc.)")
    image_url: Optional[str] = Field(None, max_length=500, description="Reward image URL")
    icon_url: Optional[str] = Field(None, max_length=500, description="Reward icon URL")

    @validator('name', 'description')
    def validate_text_fields(cls, v):
        return v.strip()


class RewardCreate(RewardBase):
    """Schema for creating rewards"""
    is_active: bool = Field(True, description="Whether the reward is active")
    start_date: Optional[datetime] = Field(None, description="When reward becomes available")
    end_date: Optional[datetime] = Field(None, description="When reward expires")
    max_claims: Optional[int] = Field(None, ge=1, le=10000, description="Maximum number of claims")
    required_points: Optional[int] = Field(None, ge=0, le=1000000, description="Points required to claim")
    required_achievement_ids: Optional[List[UUID]] = Field(None, description="Required achievement IDs")
    required_challenge_ids: Optional[List[UUID]] = Field(None, description="Required challenge IDs")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class RewardUpdate(BaseModel):
    """Schema for updating rewards"""
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="Reward name")
    description: Optional[str] = Field(None, min_length=1, max_length=1000, description="Reward description")
    value: Optional[str] = Field(None, max_length=100, description="Reward value")
    image_url: Optional[str] = Field(None, max_length=500, description="Reward image URL")
    icon_url: Optional[str] = Field(None, max_length=500, description="Reward icon URL")
    is_active: Optional[bool] = Field(None, description="Whether the reward is active")
    start_date: Optional[datetime] = Field(None, description="When reward becomes available")
    end_date: Optional[datetime] = Field(None, description="When reward expires")
    max_claims: Optional[int] = Field(None, ge=1, le=10000, description="Maximum number of claims")
    required_points: Optional[int] = Field(None, ge=0, le=1000000, description="Points required to claim")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")

    @validator('name', 'description')
    def validate_text_fields(cls, v):
        if v is not None:
            return v.strip()
        return v


class RewardResponse(RewardBase):
    """Schema for reward responses"""
    id: UUID
    is_active: bool
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    max_claims: Optional[int]
    current_claims: int
    required_points: Optional[int]
    required_achievement_ids: Optional[List[UUID]]
    required_challenge_ids: Optional[List[UUID]]
    metadata: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    
    # User-specific fields (populated when requested by user)
    is_claimable: Optional[bool] = Field(None, description="Whether user can claim this reward")
    user_has_claimed: Optional[bool] = Field(None, description="Whether user has claimed this reward")

    class Config:
        from_attributes = True


class UserRewardResponse(BaseModel):
    """Schema for user's claimed rewards"""
    id: UUID
    reward_id: UUID
    status: RewardStatusEnum
    claimed_at: datetime
    expires_at: Optional[datetime]
    used_at: Optional[datetime]
    metadata: Optional[Dict[str, Any]]
    notes: Optional[str]
    
    # Reward details
    reward_name: str
    reward_description: str
    reward_type: RewardTypeEnum
    reward_value: Optional[str]
    reward_image_url: Optional[str]
    reward_icon_url: Optional[str]

    class Config:
        from_attributes = True


class ClaimRewardRequest(BaseModel):
    """Schema for claiming a reward"""
    notes: Optional[str] = Field(None, max_length=500, description="Optional notes")


# Achievement Schemas
class AchievementBase(BaseModel):
    """Base achievement schema"""
    name: str = Field(..., min_length=1, max_length=100, description="Achievement name")
    description: str = Field(..., min_length=1, max_length=1000, description="Achievement description")
    achievement_type: AchievementTypeEnum = Field(..., description="Type of achievement")
    category: AchievementCategoryEnum = Field(..., description="Achievement category")
    difficulty: DifficultyEnum = Field(DifficultyEnum.easy, description="Achievement difficulty")

    @validator('name', 'description')
    def validate_text_fields(cls, v):
        return v.strip()


class AchievementCreate(AchievementBase):
    """Schema for creating achievements"""
    icon_url: Optional[str] = Field(None, max_length=500, description="Achievement icon URL")
    badge_url: Optional[str] = Field(None, max_length=500, description="Achievement badge URL")
    color: Optional[str] = Field(None, regex=r'^#[0-9A-Fa-f]{6}$', description="Hex color code")
    target_value: Optional[float] = Field(None, ge=0, description="Target value to achieve")
    target_unit: Optional[str] = Field(None, max_length=50, description="Unit of measurement")
    criteria: Dict[str, Any] = Field(..., description="Detailed criteria for unlocking")
    points_reward: int = Field(0, ge=0, le=10000, description="Points awarded for achievement")
    reward_ids: Optional[List[UUID]] = Field(None, description="Reward IDs unlocked by achievement")
    is_active: bool = Field(True, description="Whether achievement is active")
    is_hidden: bool = Field(False, description="Whether achievement is hidden until unlocked")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class AchievementUpdate(BaseModel):
    """Schema for updating achievements"""
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="Achievement name")
    description: Optional[str] = Field(None, min_length=1, max_length=1000, description="Achievement description")
    icon_url: Optional[str] = Field(None, max_length=500, description="Achievement icon URL")
    badge_url: Optional[str] = Field(None, max_length=500, description="Achievement badge URL")
    color: Optional[str] = Field(None, regex=r'^#[0-9A-Fa-f]{6}$', description="Hex color code")
    target_value: Optional[float] = Field(None, ge=0, description="Target value to achieve")
    target_unit: Optional[str] = Field(None, max_length=50, description="Unit of measurement")
    criteria: Optional[Dict[str, Any]] = Field(None, description="Detailed criteria for unlocking")
    points_reward: Optional[int] = Field(None, ge=0, le=10000, description="Points awarded for achievement")
    reward_ids: Optional[List[UUID]] = Field(None, description="Reward IDs unlocked by achievement")
    is_active: Optional[bool] = Field(None, description="Whether achievement is active")
    is_hidden: Optional[bool] = Field(None, description="Whether achievement is hidden until unlocked")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")

    @validator('name', 'description')
    def validate_text_fields(cls, v):
        if v is not None:
            return v.strip()
        return v


class AchievementResponse(AchievementBase):
    """Schema for achievement responses"""
    id: UUID
    icon_url: Optional[str]
    badge_url: Optional[str]
    color: Optional[str]
    target_value: Optional[float]
    target_unit: Optional[str]
    criteria: Dict[str, Any]
    points_reward: int
    reward_ids: Optional[List[UUID]]
    is_active: bool
    is_hidden: bool
    metadata: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    
    # User-specific fields (populated when requested by user)
    user_progress: Optional[float] = Field(None, description="User's current progress")
    progress_percentage: Optional[float] = Field(None, description="Progress as percentage")
    is_unlocked: Optional[bool] = Field(None, description="Whether user has unlocked this achievement")
    unlocked_at: Optional[datetime] = Field(None, description="When user unlocked this achievement")

    class Config:
        from_attributes = True


class UserAchievementResponse(BaseModel):
    """Schema for user's achievement progress"""
    id: UUID
    achievement_id: UUID
    current_progress: float
    target_progress: float
    progress_percentage: float
    is_unlocked: bool
    unlocked_at: Optional[datetime]
    progress_data: Optional[Dict[str, Any]]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    # Achievement details
    achievement_name: str
    achievement_description: str
    achievement_type: AchievementTypeEnum
    category: AchievementCategoryEnum
    difficulty: DifficultyEnum
    icon_url: Optional[str]
    badge_url: Optional[str]
    color: Optional[str]
    points_reward: int

    class Config:
        from_attributes = True


# Points Schemas
class UserPointsResponse(BaseModel):
    """Schema for user's points balance"""
    id: UUID
    user_id: UUID
    total_points: int
    available_points: int
    spent_points: int
    lifetime_earned: int
    lifetime_spent: int
    last_earned_at: Optional[datetime]
    last_spent_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PointTransactionResponse(BaseModel):
    """Schema for points transaction"""
    id: UUID
    amount: int
    transaction_type: str
    description: str
    reference_id: Optional[UUID]
    reference_type: Optional[str]
    metadata: Optional[Dict[str, Any]]
    created_at: datetime

    class Config:
        from_attributes = True


class PointsHistoryResponse(BaseModel):
    """Schema for points history"""
    transactions: List[PointTransactionResponse]
    total_count: int
    current_balance: int


# Progress Update Schemas
class AchievementProgressUpdate(BaseModel):
    """Schema for updating achievement progress"""
    progress_value: float = Field(..., ge=0, description="New progress value")
    progress_data: Optional[Dict[str, Any]] = Field(None, description="Additional progress data")
    notes: Optional[str] = Field(None, max_length=500, description="Progress notes")


# List Response Schemas
class RewardListResponse(BaseModel):
    """Schema for paginated reward list"""
    rewards: List[RewardResponse]
    total_count: int
    has_more: bool


class AchievementListResponse(BaseModel):
    """Schema for paginated achievement list"""
    achievements: List[AchievementResponse]
    total_count: int
    has_more: bool


class UserRewardListResponse(BaseModel):
    """Schema for user's rewards list"""
    rewards: List[UserRewardResponse]
    total_count: int
    has_more: bool


class UserAchievementListResponse(BaseModel):
    """Schema for user's achievements list"""
    achievements: List[UserAchievementResponse]
    total_count: int
    has_more: bool


# Challenge Reward Schemas
class ChallengeRewardResponse(BaseModel):
    """Schema for challenge-specific rewards"""
    challenge_id: UUID
    challenge_name: str
    rewards: List[RewardResponse]
    achievements: List[AchievementResponse]
    total_points_available: int