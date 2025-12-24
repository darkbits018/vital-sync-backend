"""
Social features related schemas
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, validator
from uuid import UUID

from app.models.social import FriendRequestStatusEnum, GroupRoleEnum


# Friend Request Schemas
class FriendRequestCreate(BaseModel):
    receiver_id: UUID = Field(..., description="ID of the user to send friend request to")
    message: Optional[str] = Field(None, max_length=500, description="Optional message with the friend request")

    @validator('message')
    def validate_message(cls, v):
        if v is not None:
            return v.strip()
        return v


class FriendRequestResponse(BaseModel):
    id: UUID
    sender_id: UUID
    receiver_id: UUID
    message: Optional[str]
    status: FriendRequestStatusEnum
    created_at: datetime
    updated_at: datetime
    
    # Sender and receiver info
    sender_name: str
    sender_avatar_url: Optional[str]
    receiver_name: str
    receiver_avatar_url: Optional[str]

    class Config:
        from_attributes = True


class FriendRequestUpdate(BaseModel):
    status: FriendRequestStatusEnum = Field(..., description="New status for the friend request")


# Friend Schemas
class FriendResponse(BaseModel):
    id: UUID
    user_id: UUID
    friend_id: UUID
    friends_since: datetime
    
    # Friend info
    friend_name: str
    friend_email: str
    friend_avatar_url: Optional[str]
    is_achievements_public: bool
    
    # Status info (would be real-time in production)
    status: str = "offline"  # online, offline, away, busy
    mutual_friends_count: int = 0

    class Config:
        from_attributes = True


# User Search Schemas
class UserSearchQuery(BaseModel):
    query: str = Field(..., min_length=2, max_length=100, description="Search query for users")
    limit: int = Field(10, ge=1, le=50, description="Maximum number of results")


class UserSearchResult(BaseModel):
    id: UUID
    name: str
    email: str
    avatar_url: Optional[str]
    is_achievements_public: bool
    mutual_friends_count: int = 0
    is_friend: bool = False
    has_pending_request: bool = False

    class Config:
        from_attributes = True


# Group Schemas
class GroupCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Group name")
    description: Optional[str] = Field(None, max_length=1000, description="Group description")
    is_public: bool = Field(False, description="Whether the group is public")
    max_members: int = Field(50, ge=2, le=1000, description="Maximum number of members")
    image_url: Optional[str] = Field(None, max_length=500, description="Group image URL")

    @validator('name')
    def validate_name(cls, v):
        return v.strip()

    @validator('description')
    def validate_description(cls, v):
        if v is not None:
            return v.strip()
        return v


class GroupUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="Group name")
    description: Optional[str] = Field(None, max_length=1000, description="Group description")
    is_public: Optional[bool] = Field(None, description="Whether the group is public")
    max_members: Optional[int] = Field(None, ge=2, le=1000, description="Maximum number of members")
    image_url: Optional[str] = Field(None, max_length=500, description="Group image URL")

    @validator('name')
    def validate_name(cls, v):
        if v is not None:
            return v.strip()
        return v

    @validator('description')
    def validate_description(cls, v):
        if v is not None:
            return v.strip()
        return v


class GroupMemberResponse(BaseModel):
    id: UUID
    user_id: UUID
    role: GroupRoleEnum
    joined_at: datetime
    
    # User info
    user_name: str
    user_email: str
    user_avatar_url: Optional[str]

    class Config:
        from_attributes = True


class GroupResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    creator_id: UUID
    is_public: bool
    max_members: int
    image_url: Optional[str]
    invite_code: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    # Additional info
    creator_name: str
    member_count: int
    user_role: Optional[GroupRoleEnum] = None  # Current user's role in the group
    
    class Config:
        from_attributes = True


class GroupListResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    is_public: bool
    member_count: int
    image_url: Optional[str]
    user_role: Optional[GroupRoleEnum] = None
    created_at: datetime

    class Config:
        from_attributes = True


# Group Invitation Schemas
class GroupInviteRequest(BaseModel):
    user_ids: List[UUID] = Field(..., min_items=1, max_items=50, description="List of user IDs to invite")
    message: Optional[str] = Field(None, max_length=500, description="Optional invitation message")

    @validator('message')
    def validate_message(cls, v):
        if v is not None:
            return v.strip()
        return v


class GroupJoinRequest(BaseModel):
    invite_code: Optional[str] = Field(None, min_length=1, max_length=20, description="Group invite code")


# Group Message Schemas
class GroupMessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000, description="Message content")
    message_type: str = Field("text", description="Message type: text, image, workout_share, meal_share")
    metadata: Optional[dict] = Field(None, description="Additional metadata for shared content")

    @validator('content')
    def validate_content(cls, v):
        return v.strip()

    @validator('message_type')
    def validate_message_type(cls, v):
        allowed_types = ["text", "image", "workout_share", "meal_share"]
        if v not in allowed_types:
            raise ValueError(f"Message type must be one of: {', '.join(allowed_types)}")
        return v


class GroupMessageResponse(BaseModel):
    id: UUID
    group_id: UUID
    sender_id: UUID
    content: str
    message_type: str
    metadata: Optional[dict]
    created_at: datetime
    updated_at: datetime
    
    # Sender info
    sender_name: str
    sender_avatar_url: Optional[str]

    class Config:
        from_attributes = True


# Share Content Schemas
class ShareMealRequest(BaseModel):
    meal_id: UUID = Field(..., description="ID of the meal to share")
    message: Optional[str] = Field(None, max_length=500, description="Optional message with the shared meal")

    @validator('message')
    def validate_message(cls, v):
        if v is not None:
            return v.strip()
        return v


class ShareWorkoutRequest(BaseModel):
    workout_id: UUID = Field(..., description="ID of the workout to share")
    message: Optional[str] = Field(None, max_length=500, description="Optional message with the shared workout")

    @validator('message')
    def validate_message(cls, v):
        if v is not None:
            return v.strip()
        return v


# QR Code and NFC Schemas
class QRCodeResponse(BaseModel):
    qr_code_data: str = Field(..., description="QR code data for adding friend")
    expires_at: datetime = Field(..., description="When the QR code expires")


class NFCShareRequest(BaseModel):
    user_data: dict = Field(..., description="User data to share via NFC")


# Activity Feed Schemas
class ActivityItem(BaseModel):
    id: UUID
    user_id: UUID
    activity_type: str  # workout_completed, meal_logged, challenge_joined, etc.
    title: str
    description: Optional[str]
    metadata: Optional[dict]
    created_at: datetime
    
    # User info
    user_name: str
    user_avatar_url: Optional[str]

    class Config:
        from_attributes = True


class ActivityFeedResponse(BaseModel):
    activities: List[ActivityItem]
    total_count: int
    has_more: bool


# Pagination and Filter Schemas
class PaginationParams(BaseModel):
    skip: int = Field(0, ge=0, description="Number of items to skip")
    limit: int = Field(20, ge=1, le=100, description="Maximum number of items to return")


class FriendRequestFilter(BaseModel):
    status: Optional[FriendRequestStatusEnum] = Field(None, description="Filter by request status")


class GroupFilter(BaseModel):
    is_public: Optional[bool] = Field(None, description="Filter by public/private groups")
    search: Optional[str] = Field(None, min_length=1, max_length=100, description="Search in group names")


class MessageFilter(BaseModel):
    message_type: Optional[str] = Field(None, description="Filter by message type")
    since: Optional[datetime] = Field(None, description="Get messages since this timestamp")