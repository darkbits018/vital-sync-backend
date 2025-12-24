"""
Social features service layer
"""
import secrets
import string
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func, desc
from fastapi import HTTPException, status

from app.models.user import User
from app.models.social import (
    Friend, FriendRequest, Group, GroupMember, GroupMessage,
    FriendRequestStatusEnum, GroupRoleEnum
)
from app.models.nutrition import Meal
from app.models.workout import Workout
from app.schemas.social import (
    FriendRequestCreate, FriendRequestUpdate, GroupCreate, GroupUpdate,
    GroupMessageCreate, ShareMealRequest, ShareWorkoutRequest,
    UserSearchQuery, GroupInviteRequest, GroupJoinRequest
)


class SocialService:
    def __init__(self, db: Session):
        self.db = db

    # Friend Request Methods
    async def send_friend_request(self, sender_id: UUID, request_data: FriendRequestCreate) -> FriendRequest:
        """Send a friend request to another user"""
        # Check if users exist
        sender = self.db.query(User).filter(User.id == sender_id).first()
        receiver = self.db.query(User).filter(User.id == request_data.receiver_id).first()
        
        if not sender or not receiver:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        if sender_id == request_data.receiver_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot send friend request to yourself"
            )
        
        # Check if they are already friends
        existing_friendship = self.db.query(Friend).filter(
            or_(
                and_(Friend.user_id == sender_id, Friend.friend_id == request_data.receiver_id),
                and_(Friend.user_id == request_data.receiver_id, Friend.friend_id == sender_id)
            )
        ).first()
        
        if existing_friendship:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Users are already friends"
            )
        
        # Check if there's already a pending request
        existing_request = self.db.query(FriendRequest).filter(
            or_(
                and_(
                    FriendRequest.sender_id == sender_id,
                    FriendRequest.receiver_id == request_data.receiver_id
                ),
                and_(
                    FriendRequest.sender_id == request_data.receiver_id,
                    FriendRequest.receiver_id == sender_id
                )
            ),
            FriendRequest.status == FriendRequestStatusEnum.pending
        ).first()
        
        if existing_request:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Friend request already exists"
            )
        
        # Create friend request
        friend_request = FriendRequest(
            sender_id=sender_id,
            receiver_id=request_data.receiver_id,
            message=request_data.message
        )
        
        self.db.add(friend_request)
        self.db.commit()
        self.db.refresh(friend_request)
        
        return friend_request

    async def update_friend_request(self, request_id: UUID, user_id: UUID, update_data: FriendRequestUpdate) -> FriendRequest:
        """Accept or decline a friend request"""
        friend_request = self.db.query(FriendRequest).filter(
            FriendRequest.id == request_id,
            FriendRequest.receiver_id == user_id,
            FriendRequest.status == FriendRequestStatusEnum.pending
        ).first()
        
        if not friend_request:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Friend request not found or not authorized"
            )
        
        friend_request.status = update_data.status
        friend_request.updated_at = datetime.utcnow()
        
        # If accepted, create friendship
        if update_data.status == FriendRequestStatusEnum.accepted:
            friendship = Friend(
                user_id=friend_request.sender_id,
                friend_id=friend_request.receiver_id
            )
            self.db.add(friendship)
        
        self.db.commit()
        self.db.refresh(friend_request)
        
        return friend_request

    async def get_friend_requests(self, user_id: UUID, status: Optional[FriendRequestStatusEnum] = None, 
                                skip: int = 0, limit: int = 20) -> Tuple[List[FriendRequest], int]:
        """Get friend requests for a user"""
        query = self.db.query(FriendRequest).filter(
            or_(
                FriendRequest.sender_id == user_id,
                FriendRequest.receiver_id == user_id
            )
        ).options(
            joinedload(FriendRequest.sender),
            joinedload(FriendRequest.receiver)
        )
        
        if status:
            query = query.filter(FriendRequest.status == status)
        
        total_count = query.count()
        requests = query.order_by(desc(FriendRequest.created_at)).offset(skip).limit(limit).all()
        
        return requests, total_count

    # Friends Methods
    async def get_friends(self, user_id: UUID, skip: int = 0, limit: int = 20) -> Tuple[List[Friend], int]:
        """Get user's friends list"""
        query = self.db.query(Friend).filter(
            or_(Friend.user_id == user_id, Friend.friend_id == user_id)
        ).options(
            joinedload(Friend.user),
            joinedload(Friend.friend)
        )
        
        total_count = query.count()
        friends = query.order_by(desc(Friend.friends_since)).offset(skip).limit(limit).all()
        
        return friends, total_count

    async def remove_friend(self, user_id: UUID, friend_id: UUID) -> bool:
        """Remove a friend"""
        friendship = self.db.query(Friend).filter(
            or_(
                and_(Friend.user_id == user_id, Friend.friend_id == friend_id),
                and_(Friend.user_id == friend_id, Friend.friend_id == user_id)
            )
        ).first()
        
        if not friendship:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Friendship not found"
            )
        
        self.db.delete(friendship)
        self.db.commit()
        
        return True

    async def search_users(self, query_data: UserSearchQuery, current_user_id: UUID) -> List[User]:
        """Search for users by name or email"""
        query = self.db.query(User).filter(
            User.id != current_user_id,  # Exclude current user
            or_(
                User.name.ilike(f"%{query_data.query}%"),
                User.email.ilike(f"%{query_data.query}%")
            )
        )
        
        users = query.limit(query_data.limit).all()
        
        # Add friendship status for each user
        for user in users:
            # Check if already friends
            friendship = self.db.query(Friend).filter(
                or_(
                    and_(Friend.user_id == current_user_id, Friend.friend_id == user.id),
                    and_(Friend.user_id == user.id, Friend.friend_id == current_user_id)
                )
            ).first()
            
            user.is_friend = friendship is not None
            
            # Check for pending friend request
            pending_request = self.db.query(FriendRequest).filter(
                or_(
                    and_(
                        FriendRequest.sender_id == current_user_id,
                        FriendRequest.receiver_id == user.id
                    ),
                    and_(
                        FriendRequest.sender_id == user.id,
                        FriendRequest.receiver_id == current_user_id
                    )
                ),
                FriendRequest.status == FriendRequestStatusEnum.pending
            ).first()
            
            user.has_pending_request = pending_request is not None
        
        return users

    async def get_friend_activity(self, user_id: UUID, friend_id: UUID, skip: int = 0, limit: int = 20) -> dict:
        """Get activity feed for a specific friend"""
        # Verify friendship
        friendship = self.db.query(Friend).filter(
            or_(
                and_(Friend.user_id == user_id, Friend.friend_id == friend_id),
                and_(Friend.user_id == friend_id, Friend.friend_id == user_id)
            )
        ).first()
        
        if not friendship:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Friendship not found"
            )
        
        # Get friend's recent activities (meals, workouts)
        activities = []
        
        # Recent meals
        recent_meals = self.db.query(Meal).filter(
            Meal.user_id == friend_id
        ).order_by(desc(Meal.created_at)).limit(5).all()
        
        for meal in recent_meals:
            activities.append({
                "type": "meal_logged",
                "title": f"Logged {meal.name}",
                "description": f"{meal.calories} calories",
                "created_at": meal.created_at,
                "metadata": {"meal_id": str(meal.id)}
            })
        
        # Recent workouts
        recent_workouts = self.db.query(Workout).filter(
            Workout.user_id == friend_id
        ).order_by(desc(Workout.created_at)).limit(5).all()
        
        for workout in recent_workouts:
            activities.append({
                "type": "workout_completed",
                "title": f"Completed {workout.name}",
                "description": f"{workout.duration} minutes, {workout.calories} calories",
                "created_at": workout.created_at,
                "metadata": {"workout_id": str(workout.id)}
            })
        
        # Sort by created_at
        activities.sort(key=lambda x: x["created_at"], reverse=True)
        
        return {
            "activities": activities[skip:skip+limit],
            "total_count": len(activities),
            "has_more": len(activities) > skip + limit
        }

    # Group Methods
    async def create_group(self, creator_id: UUID, group_data: GroupCreate) -> Group:
        """Create a new group"""
        # Generate unique invite code
        invite_code = self._generate_invite_code()
        
        group = Group(
            name=group_data.name,
            description=group_data.description,
            creator_id=creator_id,
            is_public=group_data.is_public,
            max_members=group_data.max_members,
            image_url=group_data.image_url,
            invite_code=invite_code
        )
        
        self.db.add(group)
        self.db.flush()  # Get the group ID
        
        # Add creator as admin member
        creator_membership = GroupMember(
            group_id=group.id,
            user_id=creator_id,
            role=GroupRoleEnum.admin
        )
        
        self.db.add(creator_membership)
        self.db.commit()
        self.db.refresh(group)
        
        return group

    async def update_group(self, group_id: UUID, user_id: UUID, update_data: GroupUpdate) -> Group:
        """Update group details (admin only)"""
        group = self.db.query(Group).filter(Group.id == group_id).first()
        
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Group not found"
            )
        
        # Check if user is admin
        membership = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_id,
            GroupMember.role == GroupRoleEnum.admin
        ).first()
        
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only group admins can update group details"
            )
        
        # Update fields
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(group, field, value)
        
        group.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(group)
        
        return group

    async def delete_group(self, group_id: UUID, user_id: UUID) -> bool:
        """Delete a group (admin only)"""
        group = self.db.query(Group).filter(Group.id == group_id).first()
        
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Group not found"
            )
        
        # Check if user is admin
        membership = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_id,
            GroupMember.role == GroupRoleEnum.admin
        ).first()
        
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only group admins can delete the group"
            )
        
        # Delete all related data
        self.db.query(GroupMessage).filter(GroupMessage.group_id == group_id).delete()
        self.db.query(GroupMember).filter(GroupMember.group_id == group_id).delete()
        self.db.delete(group)
        
        self.db.commit()
        
        return True

    async def get_user_groups(self, user_id: UUID, skip: int = 0, limit: int = 20) -> Tuple[List[Group], int]:
        """Get groups that user is a member of"""
        query = self.db.query(Group).join(GroupMember).filter(
            GroupMember.user_id == user_id
        ).options(
            joinedload(Group.creator),
            joinedload(Group.members)
        )
        
        total_count = query.count()
        groups = query.order_by(desc(Group.created_at)).offset(skip).limit(limit).all()
        
        return groups, total_count

    async def join_group(self, group_id: UUID, user_id: UUID, join_data: Optional[GroupJoinRequest] = None) -> GroupMember:
        """Join a group"""
        group = self.db.query(Group).filter(Group.id == group_id).first()
        
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Group not found"
            )
        
        # Check if user is already a member
        existing_membership = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_id
        ).first()
        
        if existing_membership:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User is already a member of this group"
            )
        
        # Check group capacity
        member_count = self.db.query(GroupMember).filter(GroupMember.group_id == group_id).count()
        if member_count >= group.max_members:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Group is at maximum capacity"
            )
        
        # For private groups, check invite code
        if not group.is_public:
            if not join_data or not join_data.invite_code or join_data.invite_code != group.invite_code:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid invite code for private group"
                )
        
        # Create membership
        membership = GroupMember(
            group_id=group_id,
            user_id=user_id,
            role=GroupRoleEnum.member
        )
        
        self.db.add(membership)
        self.db.commit()
        self.db.refresh(membership)
        
        return membership

    async def leave_group(self, group_id: UUID, user_id: UUID) -> bool:
        """Leave a group"""
        membership = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_id
        ).first()
        
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership not found"
            )
        
        # Check if user is the only admin
        if membership.role == GroupRoleEnum.admin:
            admin_count = self.db.query(GroupMember).filter(
                GroupMember.group_id == group_id,
                GroupMember.role == GroupRoleEnum.admin
            ).count()
            
            if admin_count == 1:
                # Transfer admin to another member or delete group if no other members
                other_members = self.db.query(GroupMember).filter(
                    GroupMember.group_id == group_id,
                    GroupMember.user_id != user_id
                ).first()
                
                if other_members:
                    other_members.role = GroupRoleEnum.admin
                else:
                    # Delete the group if no other members
                    await self.delete_group(group_id, user_id)
                    return True
        
        self.db.delete(membership)
        self.db.commit()
        
        return True

    async def get_group_members(self, group_id: UUID, user_id: UUID, skip: int = 0, limit: int = 50) -> Tuple[List[GroupMember], int]:
        """Get group members (members only)"""
        # Verify user is a member
        membership = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_id
        ).first()
        
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only group members can view member list"
            )
        
        query = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id
        ).options(joinedload(GroupMember.user))
        
        total_count = query.count()
        members = query.order_by(GroupMember.joined_at).offset(skip).limit(limit).all()
        
        return members, total_count

    async def invite_users_to_group(self, group_id: UUID, inviter_id: UUID, invite_data: GroupInviteRequest) -> dict:
        """Invite users to a group (admin only)"""
        # Check if user is admin
        membership = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == inviter_id,
            GroupMember.role == GroupRoleEnum.admin
        ).first()
        
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only group admins can invite users"
            )
        
        group = self.db.query(Group).filter(Group.id == group_id).first()
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Group not found"
            )
        
        # In a real implementation, this would send notifications/emails
        # For now, we'll just return the invite code and user list
        
        invited_users = self.db.query(User).filter(User.id.in_(invite_data.user_ids)).all()
        
        return {
            "group_name": group.name,
            "invite_code": group.invite_code,
            "invited_users": [{"id": str(user.id), "name": user.name, "email": user.email} for user in invited_users],
            "message": invite_data.message
        }

    # Group Chat Methods
    async def send_group_message(self, group_id: UUID, sender_id: UUID, message_data: GroupMessageCreate) -> GroupMessage:
        """Send a message to a group"""
        # Verify user is a member
        membership = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == sender_id
        ).first()
        
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only group members can send messages"
            )
        
        message = GroupMessage(
            group_id=group_id,
            sender_id=sender_id,
            content=message_data.content,
            message_type=message_data.message_type,
            metadata=message_data.metadata
        )
        
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)
        
        return message

    async def get_group_messages(self, group_id: UUID, user_id: UUID, skip: int = 0, limit: int = 50) -> Tuple[List[GroupMessage], int]:
        """Get group messages (members only)"""
        # Verify user is a member
        membership = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == user_id
        ).first()
        
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only group members can view messages"
            )
        
        query = self.db.query(GroupMessage).filter(
            GroupMessage.group_id == group_id
        ).options(joinedload(GroupMessage.sender))
        
        total_count = query.count()
        messages = query.order_by(desc(GroupMessage.created_at)).offset(skip).limit(limit).all()
        
        return messages, total_count

    async def share_meal_in_group(self, group_id: UUID, user_id: UUID, share_data: ShareMealRequest) -> GroupMessage:
        """Share a meal in a group"""
        # Verify meal belongs to user
        meal = self.db.query(Meal).filter(
            Meal.id == share_data.meal_id,
            Meal.user_id == user_id
        ).first()
        
        if not meal:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Meal not found or not authorized"
            )
        
        # Create message with meal data
        content = share_data.message or f"Shared a meal: {meal.name}"
        metadata = {
            "meal_id": str(meal.id),
            "meal_name": meal.name,
            "calories": meal.calories,
            "protein": meal.protein,
            "carbs": meal.carbs,
            "fat": meal.fat,
            "image_url": meal.image_url
        }
        
        message_data = GroupMessageCreate(
            content=content,
            message_type="meal_share",
            metadata=metadata
        )
        
        return await self.send_group_message(group_id, user_id, message_data)

    async def share_workout_in_group(self, group_id: UUID, user_id: UUID, share_data: ShareWorkoutRequest) -> GroupMessage:
        """Share a workout in a group"""
        # Verify workout belongs to user
        workout = self.db.query(Workout).filter(
            Workout.id == share_data.workout_id,
            Workout.user_id == user_id
        ).first()
        
        if not workout:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Workout not found or not authorized"
            )
        
        # Create message with workout data
        content = share_data.message or f"Shared a workout: {workout.name}"
        metadata = {
            "workout_id": str(workout.id),
            "workout_name": workout.name,
            "duration": workout.duration,
            "calories": workout.calories,
            "exercise_count": len(workout.exercises) if workout.exercises else 0
        }
        
        message_data = GroupMessageCreate(
            content=content,
            message_type="workout_share",
            metadata=metadata
        )
        
        return await self.send_group_message(group_id, user_id, message_data)

    # Utility Methods
    def _generate_invite_code(self) -> str:
        """Generate a unique invite code for groups"""
        while True:
            code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
            existing = self.db.query(Group).filter(Group.invite_code == code).first()
            if not existing:
                return code

    async def generate_qr_code(self, user_id: UUID) -> dict:
        """Generate QR code data for adding friends"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Generate temporary token for QR code
        token = secrets.token_urlsafe(32)
        expires_at = datetime.utcnow() + timedelta(hours=24)
        
        qr_data = {
            "type": "friend_request",
            "user_id": str(user_id),
            "user_name": user.name,
            "token": token,
            "expires_at": expires_at.isoformat()
        }
        
        # In a real implementation, you'd store the token in Redis or database
        # and validate it when someone scans the QR code
        
        return {
            "qr_code_data": str(qr_data),
            "expires_at": expires_at
        }

    async def process_nfc_share(self, user_id: UUID, nfc_data: dict) -> dict:
        """Process NFC contact sharing"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Create NFC share data
        share_data = {
            "type": "nfc_contact",
            "user_id": str(user_id),
            "user_name": user.name,
            "user_email": user.email,
            "avatar_url": user.avatar_url,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return share_data