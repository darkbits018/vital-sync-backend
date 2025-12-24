"""
Social features API endpoints
"""
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.social import FriendRequestStatusEnum
from app.services.social_service import SocialService
from app.schemas.social import (
    # Friend Request Schemas
    FriendRequestCreate, FriendRequestResponse, FriendRequestUpdate,
    # Friend Schemas
    FriendResponse,
    # User Search Schemas
    UserSearchQuery, UserSearchResult,
    # Group Schemas
    GroupCreate, GroupUpdate, GroupResponse, GroupListResponse,
    GroupMemberResponse, GroupInviteRequest, GroupJoinRequest,
    # Group Message Schemas
    GroupMessageCreate, GroupMessageResponse,
    ShareMealRequest, ShareWorkoutRequest,
    # Utility Schemas
    QRCodeResponse, NFCShareRequest,
    ActivityFeedResponse, PaginationParams
)


router = APIRouter(prefix="/social", tags=["social"])


# Friend Request Endpoints
@router.post("/friends/request", response_model=FriendRequestResponse, status_code=status.HTTP_201_CREATED)
async def send_friend_request(
    request_data: FriendRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a friend request to another user"""
    service = SocialService(db)
    friend_request = await service.send_friend_request(current_user.id, request_data)
    
    # Build response with user info
    return FriendRequestResponse(
        id=friend_request.id,
        sender_id=friend_request.sender_id,
        receiver_id=friend_request.receiver_id,
        message=friend_request.message,
        status=friend_request.status,
        created_at=friend_request.created_at,
        updated_at=friend_request.updated_at,
        sender_name=friend_request.sender.name,
        sender_avatar_url=friend_request.sender.avatar_url,
        receiver_name=friend_request.receiver.name,
        receiver_avatar_url=friend_request.receiver.avatar_url
    )


@router.put("/friends/request/{request_id}/accept", response_model=FriendRequestResponse)
async def accept_friend_request(
    request_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Accept a friend request"""
    service = SocialService(db)
    update_data = FriendRequestUpdate(status=FriendRequestStatusEnum.accepted)
    friend_request = await service.update_friend_request(request_id, current_user.id, update_data)
    
    return FriendRequestResponse(
        id=friend_request.id,
        sender_id=friend_request.sender_id,
        receiver_id=friend_request.receiver_id,
        message=friend_request.message,
        status=friend_request.status,
        created_at=friend_request.created_at,
        updated_at=friend_request.updated_at,
        sender_name=friend_request.sender.name,
        sender_avatar_url=friend_request.sender.avatar_url,
        receiver_name=friend_request.receiver.name,
        receiver_avatar_url=friend_request.receiver.avatar_url
    )


@router.put("/friends/request/{request_id}/decline", response_model=FriendRequestResponse)
async def decline_friend_request(
    request_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Decline a friend request"""
    service = SocialService(db)
    update_data = FriendRequestUpdate(status=FriendRequestStatusEnum.declined)
    friend_request = await service.update_friend_request(request_id, current_user.id, update_data)
    
    return FriendRequestResponse(
        id=friend_request.id,
        sender_id=friend_request.sender_id,
        receiver_id=friend_request.receiver_id,
        message=friend_request.message,
        status=friend_request.status,
        created_at=friend_request.created_at,
        updated_at=friend_request.updated_at,
        sender_name=friend_request.sender.name,
        sender_avatar_url=friend_request.sender.avatar_url,
        receiver_name=friend_request.receiver.name,
        receiver_avatar_url=friend_request.receiver.avatar_url
    )

@router.get("/friends/requests", response_model=List[FriendRequestResponse])
async def get_friend_requests(
    status_filter: Optional[FriendRequestStatusEnum] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get friend requests for the current user"""
    service = SocialService(db)
    requests, total_count = await service.get_friend_requests(
        current_user.id, status_filter, skip, limit
    )
    
    return [
        FriendRequestResponse(
            id=req.id,
            sender_id=req.sender_id,
            receiver_id=req.receiver_id,
            message=req.message,
            status=req.status,
            created_at=req.created_at,
            updated_at=req.updated_at,
            sender_name=req.sender.name,
            sender_avatar_url=req.sender.avatar_url,
            receiver_name=req.receiver.name,
            receiver_avatar_url=req.receiver.avatar_url
        )
        for req in requests
    ]


# Friends Endpoints
@router.get("/friends", response_model=List[FriendResponse])
async def get_friends(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's friends list"""
    service = SocialService(db)
    friends, total_count = await service.get_friends(current_user.id, skip, limit)
    
    return [
        FriendResponse(
            id=friendship.id,
            user_id=friendship.user_id,
            friend_id=friendship.friend_id,
            friends_since=friendship.friends_since,
            friend_name=(
                friendship.friend.name if friendship.user_id == current_user.id 
                else friendship.user.name
            ),
            friend_email=(
                friendship.friend.email if friendship.user_id == current_user.id 
                else friendship.user.email
            ),
            friend_avatar_url=(
                friendship.friend.avatar_url if friendship.user_id == current_user.id 
                else friendship.user.avatar_url
            ),
            is_achievements_public=(
                friendship.friend.is_achievements_public if friendship.user_id == current_user.id 
                else friendship.user.is_achievements_public
            ),
            status="offline",  # Would be real-time in production
            mutual_friends_count=0  # Would calculate in production
        )
        for friendship in friends
    ]


@router.delete("/friends/{friend_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_friend(
    friend_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Remove a friend"""
    service = SocialService(db)
    await service.remove_friend(current_user.id, friend_id)


@router.get("/friends/search", response_model=List[UserSearchResult])
async def search_users(
    query: str = Query(..., min_length=2, max_length=100),
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Search for users by name or email"""
    service = SocialService(db)
    query_data = UserSearchQuery(query=query, limit=limit)
    users = await service.search_users(query_data, current_user.id)
    
    return [
        UserSearchResult(
            id=user.id,
            name=user.name,
            email=user.email,
            avatar_url=user.avatar_url,
            is_achievements_public=user.is_achievements_public,
            mutual_friends_count=0,  # Would calculate in production
            is_friend=getattr(user, 'is_friend', False),
            has_pending_request=getattr(user, 'has_pending_request', False)
        )
        for user in users
    ]


@router.get("/friends/{friend_id}/activity", response_model=ActivityFeedResponse)
async def get_friend_activity(
    friend_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get activity feed for a specific friend"""
    service = SocialService(db)
    activity_data = await service.get_friend_activity(current_user.id, friend_id, skip, limit)
    
    return ActivityFeedResponse(
        activities=[],  # Would populate with actual activity items
        total_count=activity_data["total_count"],
        has_more=activity_data["has_more"]
    )

# QR Code and NFC Endpoints
@router.post("/friends/qr-code", response_model=QRCodeResponse)
async def generate_qr_code(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate QR code for adding friends"""
    service = SocialService(db)
    qr_data = await service.generate_qr_code(current_user.id)
    
    return QRCodeResponse(
        qr_code_data=qr_data["qr_code_data"],
        expires_at=qr_data["expires_at"]
    )


@router.post("/friends/nfc-share", response_model=dict)
async def nfc_share(
    nfc_data: NFCShareRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Share contact via NFC"""
    service = SocialService(db)
    share_data = await service.process_nfc_share(current_user.id, nfc_data.user_data)
    
    return share_data


# Group Management Endpoints
@router.get("/groups", response_model=List[GroupListResponse])
async def get_user_groups(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get groups that user is a member of"""
    service = SocialService(db)
    groups, total_count = await service.get_user_groups(current_user.id, skip, limit)
    
    return [
        GroupListResponse(
            id=group.id,
            name=group.name,
            description=group.description,
            is_public=group.is_public,
            member_count=len(group.members),
            image_url=group.image_url,
            user_role=next(
                (member.role for member in group.members if member.user_id == current_user.id),
                None
            ),
            created_at=group.created_at
        )
        for group in groups
    ]


@router.post("/groups", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
async def create_group(
    group_data: GroupCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new group"""
    service = SocialService(db)
    group = await service.create_group(current_user.id, group_data)
    
    return GroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        creator_id=group.creator_id,
        is_public=group.is_public,
        max_members=group.max_members,
        image_url=group.image_url,
        invite_code=group.invite_code,
        created_at=group.created_at,
        updated_at=group.updated_at,
        creator_name=group.creator.name,
        member_count=1,  # Creator is the first member
        user_role="admin"
    )


@router.put("/groups/{group_id}", response_model=GroupResponse)
async def update_group(
    group_id: UUID,
    update_data: GroupUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update group details (admin only)"""
    service = SocialService(db)
    group = await service.update_group(group_id, current_user.id, update_data)
    
    return GroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        creator_id=group.creator_id,
        is_public=group.is_public,
        max_members=group.max_members,
        image_url=group.image_url,
        invite_code=group.invite_code,
        created_at=group.created_at,
        updated_at=group.updated_at,
        creator_name=group.creator.name,
        member_count=len(group.members),
        user_role="admin"
    )


@router.delete("/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_group(
    group_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a group (admin only)"""
    service = SocialService(db)
    await service.delete_group(group_id, current_user.id)

@router.post("/groups/{group_id}/join", response_model=dict, status_code=status.HTTP_201_CREATED)
async def join_group(
    group_id: UUID,
    join_data: Optional[GroupJoinRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Join a group"""
    service = SocialService(db)
    membership = await service.join_group(group_id, current_user.id, join_data)
    
    return {
        "message": "Successfully joined the group",
        "membership_id": str(membership.id),
        "role": membership.role
    }


@router.delete("/groups/{group_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
async def leave_group(
    group_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Leave a group"""
    service = SocialService(db)
    await service.leave_group(group_id, current_user.id)


@router.get("/groups/{group_id}/members", response_model=List[GroupMemberResponse])
async def get_group_members(
    group_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get group members (members only)"""
    service = SocialService(db)
    members, total_count = await service.get_group_members(group_id, current_user.id, skip, limit)
    
    return [
        GroupMemberResponse(
            id=member.id,
            user_id=member.user_id,
            role=member.role,
            joined_at=member.joined_at,
            user_name=member.user.name,
            user_email=member.user.email,
            user_avatar_url=member.user.avatar_url
        )
        for member in members
    ]


@router.post("/groups/{group_id}/invite", response_model=dict)
async def invite_users_to_group(
    group_id: UUID,
    invite_data: GroupInviteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Invite users to a group (admin only)"""
    service = SocialService(db)
    result = await service.invite_users_to_group(group_id, current_user.id, invite_data)
    
    return result


# Group Chat Endpoints
@router.get("/groups/{group_id}/chat", response_model=List[GroupMessageResponse])
async def get_group_messages(
    group_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get chat messages for a group"""
    service = SocialService(db)
    messages, total_count = await service.get_group_messages(group_id, current_user.id, skip, limit)
    
    return [
        GroupMessageResponse(
            id=message.id,
            group_id=message.group_id,
            sender_id=message.sender_id,
            content=message.content,
            message_type=message.message_type,
            metadata=message.metadata,
            created_at=message.created_at,
            updated_at=message.updated_at,
            sender_name=message.sender.name,
            sender_avatar_url=message.sender.avatar_url
        )
        for message in messages
    ]


@router.post("/groups/{group_id}/chat", response_model=GroupMessageResponse, status_code=status.HTTP_201_CREATED)
async def send_group_message(
    group_id: UUID,
    message_data: GroupMessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a message to a group"""
    service = SocialService(db)
    message = await service.send_group_message(group_id, current_user.id, message_data)
    
    return GroupMessageResponse(
        id=message.id,
        group_id=message.group_id,
        sender_id=message.sender_id,
        content=message.content,
        message_type=message.message_type,
        metadata=message.metadata,
        created_at=message.created_at,
        updated_at=message.updated_at,
        sender_name=message.sender.name,
        sender_avatar_url=message.sender.avatar_url
    )


@router.post("/groups/{group_id}/share-meal", response_model=GroupMessageResponse, status_code=status.HTTP_201_CREATED)
async def share_meal_in_group(
    group_id: UUID,
    share_data: ShareMealRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Share a meal in a group"""
    service = SocialService(db)
    message = await service.share_meal_in_group(group_id, current_user.id, share_data)
    
    return GroupMessageResponse(
        id=message.id,
        group_id=message.group_id,
        sender_id=message.sender_id,
        content=message.content,
        message_type=message.message_type,
        metadata=message.metadata,
        created_at=message.created_at,
        updated_at=message.updated_at,
        sender_name=message.sender.name,
        sender_avatar_url=message.sender.avatar_url
    )


@router.post("/groups/{group_id}/share-workout", response_model=GroupMessageResponse, status_code=status.HTTP_201_CREATED)
async def share_workout_in_group(
    group_id: UUID,
    share_data: ShareWorkoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Share a workout in a group"""
    service = SocialService(db)
    message = await service.share_workout_in_group(group_id, current_user.id, share_data)
    
    return GroupMessageResponse(
        id=message.id,
        group_id=message.group_id,
        sender_id=message.sender_id,
        content=message.content,
        message_type=message.message_type,
        metadata=message.metadata,
        created_at=message.created_at,
        updated_at=message.updated_at,
        sender_name=message.sender.name,
        sender_avatar_url=message.sender.avatar_url
    )