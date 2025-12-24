"""
Challenge system related schemas
"""
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, Field, validator
from uuid import UUID

from app.models.challenge import ChallengeCategoryEnum, ChallengeStatusEnum, GoalTypeEnum


# Challenge Goal Schemas
class ChallengeGoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Goal name")
    description: str = Field(..., min_length=1, max_length=1000, description="Goal description")
    target_value: float = Field(..., ge=1, le=1000000, description="Target value to achieve")
    unit: str = Field(..., min_length=1, max_length=20, description="Unit of measurement")
    goal_type: GoalTypeEnum = Field(..., description="Type of goal")
    deadline: Optional[date] = Field(None, description="Optional deadline for this goal")
    is_required: bool = Field(True, description="Whether this goal is required for challenge completion")
    weight: float = Field(1.0, ge=0.1, le=10.0, description="Weight for scoring multiple goals")

    @validator('name', 'description')
    def validate_text_fields(cls, v):
        return v.strip()


class ChallengeGoalUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="Goal name")
    description: Optional[str] = Field(None, min_length=1, max_length=1000, description="Goal description")
    target_value: Optional[float] = Field(None, ge=1, le=1000000, description="Target value to achieve")
    unit: Optional[str] = Field(None, min_length=1, max_length=20, description="Unit of measurement")
    goal_type: Optional[GoalTypeEnum] = Field(None, description="Type of goal")
    deadline: Optional[date] = Field(None, description="Optional deadline for this goal")
    is_required: Optional[bool] = Field(None, description="Whether this goal is required for challenge completion")
    weight: Optional[float] = Field(None, ge=0.1, le=10.0, description="Weight for scoring multiple goals")

    @validator('name', 'description')
    def validate_text_fields(cls, v):
        if v is not None:
            return v.strip()
        return v


class ChallengeGoalResponse(BaseModel):
    id: UUID
    challenge_id: UUID
    name: str
    description: str
    target_value: float
    unit: str
    goal_type: GoalTypeEnum
    deadline: Optional[date]
    is_required: bool
    weight: float
    created_at: datetime

    class Config:
        from_attributes = True


# Challenge Schemas
class ChallengeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Challenge name")
    description: str = Field(..., min_length=1, max_length=1000, description="Challenge description")
    start_date: date = Field(..., description="Challenge start date")
    end_date: date = Field(..., description="Challenge end date")
    is_public: bool = Field(False, description="Whether the challenge is public")
    rules: str = Field(..., min_length=1, max_length=2000, description="Challenge rules")
    rewards: str = Field(..., min_length=1, max_length=1000, description="Challenge rewards")
    category: ChallengeCategoryEnum = Field(..., description="Challenge category")
    max_members: int = Field(..., ge=2, le=1000, description="Maximum number of members")
    image_url: Optional[str] = Field(None, max_length=500, description="Challenge image URL")
    goals: List[ChallengeGoalCreate] = Field(..., min_items=1, max_items=10, description="Challenge goals")

    @validator('name', 'description', 'rules', 'rewards')
    def validate_text_fields(cls, v):
        return v.strip()

    @validator('start_date')
    def validate_start_date(cls, v):
        if v < date.today():
            raise ValueError("Start date cannot be in the past")
        return v

    @validator('end_date')
    def validate_end_date(cls, v, values):
        if 'start_date' in values and v <= values['start_date']:
            raise ValueError("End date must be after start date")
        return v


class ChallengeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="Challenge name")
    description: Optional[str] = Field(None, min_length=1, max_length=1000, description="Challenge description")
    start_date: Optional[date] = Field(None, description="Challenge start date")
    end_date: Optional[date] = Field(None, description="Challenge end date")
    is_public: Optional[bool] = Field(None, description="Whether the challenge is public")
    rules: Optional[str] = Field(None, min_length=1, max_length=2000, description="Challenge rules")
    rewards: Optional[str] = Field(None, min_length=1, max_length=1000, description="Challenge rewards")
    max_members: Optional[int] = Field(None, ge=2, le=1000, description="Maximum number of members")
    image_url: Optional[str] = Field(None, max_length=500, description="Challenge image URL")

    @validator('name', 'description', 'rules', 'rewards')
    def validate_text_fields(cls, v):
        if v is not None:
            return v.strip()
        return v

    @validator('start_date')
    def validate_start_date(cls, v):
        if v is not None and v < date.today():
            raise ValueError("Start date cannot be in the past")
        return v

    @validator('end_date')
    def validate_end_date(cls, v, values):
        if v is not None and 'start_date' in values and values['start_date'] is not None:
            if v <= values['start_date']:
                raise ValueError("End date must be after start date")
        return v


class ChallengeMemberResponse(BaseModel):
    id: UUID
    user_id: UUID
    joined_at: datetime
    is_active: bool
    current_score: float
    rank: Optional[int]
    completion_percentage: float
    
    # User info
    user_name: str
    user_email: str
    user_avatar_url: Optional[str]

    class Config:
        from_attributes = True


class ChallengeResponse(BaseModel):
    id: UUID
    name: str
    description: str
    start_date: date
    end_date: date
    creator_id: UUID
    is_active: bool
    is_public: bool
    rules: str
    rewards: str
    category: ChallengeCategoryEnum
    max_members: int
    image_url: Optional[str]
    status: ChallengeStatusEnum
    created_at: datetime
    updated_at: datetime
    
    # Additional info
    creator_name: str
    member_count: int
    goals: List[ChallengeGoalResponse]
    user_is_member: bool = False
    user_rank: Optional[int] = None
    user_score: Optional[float] = None

    class Config:
        from_attributes = True


class ChallengeListResponse(BaseModel):
    id: UUID
    name: str
    description: str
    start_date: date
    end_date: date
    category: ChallengeCategoryEnum
    max_members: int
    member_count: int
    image_url: Optional[str]
    status: ChallengeStatusEnum
    is_public: bool
    user_is_member: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


# Challenge Progress Schemas
class ChallengeProgressUpdate(BaseModel):
    goal_id: UUID = Field(..., description="ID of the goal to update progress for")
    current_value: float = Field(..., ge=0, description="Current progress value")
    notes: Optional[str] = Field(None, max_length=1000, description="Optional progress notes")
    metadata: Optional[dict] = Field(None, description="Additional progress metadata")

    @validator('notes')
    def validate_notes(cls, v):
        if v is not None:
            return v.strip()
        return v


class ChallengeProgressResponse(BaseModel):
    id: UUID
    challenge_id: UUID
    member_id: UUID
    goal_id: UUID
    current_value: float
    progress_date: date
    notes: Optional[str]
    metadata: Optional[dict]
    created_at: datetime
    updated_at: datetime
    
    # Goal info
    goal_name: str
    goal_target_value: float
    goal_unit: str
    goal_type: GoalTypeEnum
    progress_percentage: float

    class Config:
        from_attributes = True


# Leaderboard Schemas
class LeaderboardEntry(BaseModel):
    rank: int
    user_id: UUID
    user_name: str
    user_avatar_url: Optional[str]
    current_score: float
    completion_percentage: float
    joined_at: datetime

    class Config:
        from_attributes = True


class LeaderboardResponse(BaseModel):
    challenge_id: UUID
    challenge_name: str
    total_members: int
    leaderboard: List[LeaderboardEntry]
    user_entry: Optional[LeaderboardEntry] = None

    class Config:
        from_attributes = True


# Challenge Invitation Schemas
class ChallengeInviteRequest(BaseModel):
    user_ids: List[UUID] = Field(..., min_items=1, max_items=50, description="List of user IDs to invite")
    message: Optional[str] = Field(None, max_length=500, description="Optional invitation message")

    @validator('message')
    def validate_message(cls, v):
        if v is not None:
            return v.strip()
        return v


# Challenge Templates Schemas
class ChallengeTemplate(BaseModel):
    name: str
    description: str
    category: ChallengeCategoryEnum
    duration_days: int
    suggested_goals: List[dict]
    rules_template: str
    rewards_template: str

    class Config:
        from_attributes = True


# Filter and Pagination Schemas
class ChallengeFilter(BaseModel):
    category: Optional[ChallengeCategoryEnum] = Field(None, description="Filter by category")
    status: Optional[ChallengeStatusEnum] = Field(None, description="Filter by status")
    is_public: Optional[bool] = Field(None, description="Filter by public/private")
    search: Optional[str] = Field(None, min_length=1, max_length=100, description="Search in challenge names")
    creator_id: Optional[UUID] = Field(None, description="Filter by creator")


class PaginationParams(BaseModel):
    skip: int = Field(0, ge=0, description="Number of items to skip")
    limit: int = Field(20, ge=1, le=100, description="Maximum number of items to return")


# Statistics Schemas
class ChallengeStats(BaseModel):
    total_challenges: int
    active_challenges: int
    completed_challenges: int
    user_participations: int
    user_wins: int
    user_completion_rate: float

    class Config:
        from_attributes = True