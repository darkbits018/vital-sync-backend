"""
Challenge system API endpoints
"""
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.challenge import ChallengeStatusEnum, ChallengeCategoryEnum
from app.services.challenge_service import ChallengeService
from app.schemas.challenge import (
    # Challenge Schemas
    ChallengeCreate, ChallengeUpdate, ChallengeResponse, ChallengeListResponse,
    ChallengeMemberResponse, ChallengeInviteRequest, ChallengeTemplate,
    # Progress Schemas
    ChallengeProgressUpdate, ChallengeProgressResponse,
    # Leaderboard Schemas
    LeaderboardResponse, LeaderboardEntry,
    # Filter Schemas
    ChallengeFilter, PaginationParams, ChallengeStats
)


router = APIRouter(prefix="/challenges", tags=["challenges"])


# Challenge Management Endpoints
@router.get("", response_model=List[ChallengeListResponse])
async def get_challenges(
    category: Optional[ChallengeCategoryEnum] = Query(None),
    status: Optional[ChallengeStatusEnum] = Query(None),
    is_public: Optional[bool] = Query(None),
    search: Optional[str] = Query(None, min_length=1, max_length=100),
    creator_id: Optional[UUID] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get challenges with filtering and pagination"""
    service = ChallengeService(db)
    filters = ChallengeFilter(
        category=category,
        status=status,
        is_public=is_public,
        search=search,
        creator_id=creator_id
    )
    
    challenges, total_count = await service.get_challenges(current_user.id, filters, skip, limit)
    
    result = []
    for challenge in challenges:
        # Check if user is a member
        user_membership = next(
            (member for member in challenge.members if member.user_id == current_user.id and member.is_active),
            None
        )
        
        result.append(ChallengeListResponse(
            id=challenge.id,
            name=challenge.name,
            description=challenge.description,
            start_date=challenge.start_date,
            end_date=challenge.end_date,
            category=challenge.category,
            max_members=challenge.max_members,
            member_count=len([m for m in challenge.members if m.is_active]),
            image_url=challenge.image_url,
            status=challenge.status,
            is_public=challenge.is_public,
            user_is_member=user_membership is not None,
            created_at=challenge.created_at
        ))
    
    return result


@router.post("", response_model=ChallengeResponse, status_code=status.HTTP_201_CREATED)
async def create_challenge(
    challenge_data: ChallengeCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new challenge"""
    service = ChallengeService(db)
    challenge = await service.create_challenge(current_user.id, challenge_data)
    
    return ChallengeResponse(
        id=challenge.id,
        name=challenge.name,
        description=challenge.description,
        start_date=challenge.start_date,
        end_date=challenge.end_date,
        creator_id=challenge.creator_id,
        is_active=challenge.is_active,
        is_public=challenge.is_public,
        rules=challenge.rules,
        rewards=challenge.rewards,
        category=challenge.category,
        max_members=challenge.max_members,
        image_url=challenge.image_url,
        status=challenge.status,
        created_at=challenge.created_at,
        updated_at=challenge.updated_at,
        creator_name=challenge.creator.name,
        member_count=len([m for m in challenge.members if m.is_active]),
        goals=[],  # Will be populated by service
        user_is_member=True,  # Creator is automatically a member
        user_rank=1,
        user_score=0.0
    )


@router.get("/{challenge_id}", response_model=ChallengeResponse)
async def get_challenge(
    challenge_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get challenge details by ID"""
    service = ChallengeService(db)
    challenge = await service.get_challenge_by_id(challenge_id, current_user.id)
    
    # Check if user is a member
    user_membership = next(
        (member for member in challenge.members if member.user_id == current_user.id and member.is_active),
        None
    )
    
    return ChallengeResponse(
        id=challenge.id,
        name=challenge.name,
        description=challenge.description,
        start_date=challenge.start_date,
        end_date=challenge.end_date,
        creator_id=challenge.creator_id,
        is_active=challenge.is_active,
        is_public=challenge.is_public,
        rules=challenge.rules,
        rewards=challenge.rewards,
        category=challenge.category,
        max_members=challenge.max_members,
        image_url=challenge.image_url,
        status=challenge.status,
        created_at=challenge.created_at,
        updated_at=challenge.updated_at,
        creator_name=challenge.creator.name,
        member_count=len([m for m in challenge.members if m.is_active]),
        goals=[
            {
                "id": goal.id,
                "challenge_id": goal.challenge_id,
                "name": goal.name,
                "description": goal.description,
                "target_value": goal.target_value,
                "unit": goal.unit,
                "goal_type": goal.goal_type,
                "deadline": goal.deadline,
                "is_required": goal.is_required,
                "weight": goal.weight,
                "created_at": goal.created_at
            }
            for goal in challenge.goals
        ],
        user_is_member=user_membership is not None,
        user_rank=user_membership.rank if user_membership else None,
        user_score=user_membership.current_score if user_membership else None
    )


@router.put("/{challenge_id}", response_model=ChallengeResponse)
async def update_challenge(
    challenge_id: UUID,
    update_data: ChallengeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update challenge details (creator only)"""
    service = ChallengeService(db)
    challenge = await service.update_challenge(challenge_id, current_user.id, update_data)
    
    return ChallengeResponse(
        id=challenge.id,
        name=challenge.name,
        description=challenge.description,
        start_date=challenge.start_date,
        end_date=challenge.end_date,
        creator_id=challenge.creator_id,
        is_active=challenge.is_active,
        is_public=challenge.is_public,
        rules=challenge.rules,
        rewards=challenge.rewards,
        category=challenge.category,
        max_members=challenge.max_members,
        image_url=challenge.image_url,
        status=challenge.status,
        created_at=challenge.created_at,
        updated_at=challenge.updated_at,
        creator_name=challenge.creator.name,
        member_count=len([m for m in challenge.members if m.is_active]),
        goals=[],  # Will be populated by service
        user_is_member=True,
        user_rank=1,
        user_score=0.0
    )


@router.delete("/{challenge_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_challenge(
    challenge_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a challenge (creator only)"""
    service = ChallengeService(db)
    await service.delete_challenge(challenge_id, current_user.id)


# Member Management Endpoints
@router.post("/{challenge_id}/join", response_model=dict, status_code=status.HTTP_201_CREATED)
async def join_challenge(
    challenge_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Join a challenge"""
    service = ChallengeService(db)
    member = await service.join_challenge(challenge_id, current_user.id)
    
    return {
        "message": "Successfully joined the challenge",
        "member_id": str(member.id),
        "joined_at": member.joined_at
    }


@router.delete("/{challenge_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
async def leave_challenge(
    challenge_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Leave a challenge"""
    service = ChallengeService(db)
    await service.leave_challenge(challenge_id, current_user.id)


@router.get("/{challenge_id}/members", response_model=List[ChallengeMemberResponse])
async def get_challenge_members(
    challenge_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get challenge members"""
    service = ChallengeService(db)
    members, total_count = await service.get_challenge_members(challenge_id, skip, limit)
    
    return [
        ChallengeMemberResponse(
            id=member.id,
            user_id=member.user_id,
            joined_at=member.joined_at,
            is_active=member.is_active,
            current_score=member.current_score,
            rank=member.rank,
            completion_percentage=member.completion_percentage,
            user_name=member.user.name,
            user_email=member.user.email,
            user_avatar_url=member.user.avatar_url
        )
        for member in members
    ]


@router.post("/{challenge_id}/invite", response_model=dict)
async def invite_users_to_challenge(
    challenge_id: UUID,
    invite_data: ChallengeInviteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Invite users to a challenge"""
    service = ChallengeService(db)
    result = await service.invite_users(challenge_id, current_user.id, invite_data)
    
    return result


# Progress Tracking Endpoints
@router.put("/{challenge_id}/progress", response_model=ChallengeProgressResponse)
async def update_challenge_progress(
    challenge_id: UUID,
    progress_data: ChallengeProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user progress for a challenge goal"""
    service = ChallengeService(db)
    progress = await service.update_progress(challenge_id, current_user.id, progress_data)
    
    return ChallengeProgressResponse(
        id=progress.id,
        challenge_id=progress.challenge_id,
        member_id=progress.member_id,
        goal_id=progress.goal_id,
        current_value=progress.current_value,
        progress_date=progress.progress_date,
        notes=progress.notes,
        metadata=progress.metadata,
        created_at=progress.created_at,
        updated_at=progress.updated_at,
        goal_name=progress.goal.name,
        goal_target_value=progress.goal.target_value,
        goal_unit=progress.goal.unit,
        goal_type=progress.goal.goal_type,
        progress_percentage=min((progress.current_value / progress.goal.target_value) * 100, 100)
    )


@router.get("/{challenge_id}/progress", response_model=List[ChallengeProgressResponse])
async def get_user_progress(
    challenge_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's progress for all goals in a challenge"""
    service = ChallengeService(db)
    progress_records = await service.get_user_progress(challenge_id, current_user.id)
    
    return [
        ChallengeProgressResponse(
            id=progress.id,
            challenge_id=progress.challenge_id,
            member_id=progress.member_id,
            goal_id=progress.goal_id,
            current_value=progress.current_value,
            progress_date=progress.progress_date,
            notes=progress.notes,
            metadata=progress.metadata,
            created_at=progress.created_at,
            updated_at=progress.updated_at,
            goal_name=progress.goal.name,
            goal_target_value=progress.goal.target_value,
            goal_unit=progress.goal.unit,
            goal_type=progress.goal.goal_type,
            progress_percentage=min((progress.current_value / progress.goal.target_value) * 100, 100)
        )
        for progress in progress_records
    ]


# Leaderboard Endpoints
@router.get("/{challenge_id}/leaderboard", response_model=LeaderboardResponse)
async def get_challenge_leaderboard(
    challenge_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get challenge leaderboard"""
    service = ChallengeService(db)
    leaderboard_data = await service.get_leaderboard(challenge_id, skip, limit)
    
    leaderboard_entries = [
        LeaderboardEntry(
            rank=member.rank or 0,
            user_id=member.user_id,
            user_name=member.user.name,
            user_avatar_url=member.user.avatar_url,
            current_score=member.current_score,
            completion_percentage=member.completion_percentage,
            joined_at=member.joined_at
        )
        for member in leaderboard_data["leaderboard"]
    ]
    
    # Find current user's entry
    user_entry = next(
        (entry for entry in leaderboard_entries if entry.user_id == current_user.id),
        None
    )
    
    return LeaderboardResponse(
        challenge_id=challenge_id,
        challenge_name=leaderboard_data["challenge_name"],
        total_members=leaderboard_data["total_members"],
        leaderboard=leaderboard_entries,
        user_entry=user_entry
    )


# Template Endpoints
@router.get("/templates", response_model=List[ChallengeTemplate])
async def get_challenge_templates(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get predefined challenge templates"""
    service = ChallengeService(db)
    templates = await service.get_challenge_templates()
    
    return [ChallengeTemplate(**template) for template in templates]