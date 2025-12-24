"""
Rewards and Achievements API Endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.services.rewards_service import RewardsService
from app.services.rewards_seeder import RewardsSeeder
from app.schemas.rewards import (
    # Reward schemas
    RewardResponse, RewardCreate, RewardUpdate, RewardListResponse,
    UserRewardResponse, UserRewardListResponse, ClaimRewardRequest,
    # Achievement schemas
    AchievementResponse, AchievementCreate, AchievementUpdate, AchievementListResponse,
    UserAchievementResponse, UserAchievementListResponse, AchievementProgressUpdate,
    # Points schemas
    UserPointsResponse, PointTransactionResponse, PointsHistoryResponse,
    # Challenge rewards
    ChallengeRewardResponse,
    # Enums
    RewardStatusEnum, AchievementCategoryEnum, AchievementTypeEnum
)

router = APIRouter()


# Reward Endpoints
@router.get("/rewards", response_model=RewardListResponse)
async def get_rewards(
    reward_type: Optional[str] = Query(None, description="Filter by reward type"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of items to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get available rewards"""
    service = RewardsService(db)
    rewards, total_count = await service.get_rewards(
        user_id=current_user.id,
        reward_type=reward_type,
        is_active=is_active,
        skip=skip,
        limit=limit
    )
    
    return RewardListResponse(
        rewards=[
            RewardResponse(
                id=reward.id,
                name=reward.name,
                description=reward.description,
                reward_type=reward.reward_type,
                value=reward.value,
                image_url=reward.image_url,
                icon_url=reward.icon_url,
                is_active=reward.is_active,
                start_date=reward.start_date,
                end_date=reward.end_date,
                max_claims=reward.max_claims,
                current_claims=reward.current_claims,
                required_points=reward.required_points,
                required_achievement_ids=reward.required_achievement_ids,
                required_challenge_ids=reward.required_challenge_ids,
                metadata=reward.metadata,
                created_at=reward.created_at,
                updated_at=reward.updated_at,
                is_claimable=getattr(reward, 'is_claimable', None),
                user_has_claimed=getattr(reward, 'user_has_claimed', None)
            )
            for reward in rewards
        ],
        total_count=total_count,
        has_more=skip + limit < total_count
    )


@router.get("/rewards/{reward_id}", response_model=RewardResponse)
async def get_reward(
    reward_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get specific reward by ID"""
    service = RewardsService(db)
    reward = await service.get_reward(reward_id, current_user.id)
    
    return RewardResponse(
        id=reward.id,
        name=reward.name,
        description=reward.description,
        reward_type=reward.reward_type,
        value=reward.value,
        image_url=reward.image_url,
        icon_url=reward.icon_url,
        is_active=reward.is_active,
        start_date=reward.start_date,
        end_date=reward.end_date,
        max_claims=reward.max_claims,
        current_claims=reward.current_claims,
        required_points=reward.required_points,
        required_achievement_ids=reward.required_achievement_ids,
        required_challenge_ids=reward.required_challenge_ids,
        metadata=reward.metadata,
        created_at=reward.created_at,
        updated_at=reward.updated_at,
        is_claimable=getattr(reward, 'is_claimable', None),
        user_has_claimed=getattr(reward, 'user_has_claimed', None)
    )


@router.post("/rewards/{reward_id}/claim", response_model=UserRewardResponse)
async def claim_reward(
    reward_id: UUID,
    claim_data: ClaimRewardRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Claim a reward"""
    service = RewardsService(db)
    user_reward = await service.claim_reward(reward_id, current_user.id, claim_data)
    
    return UserRewardResponse(
        id=user_reward.id,
        reward_id=user_reward.reward_id,
        status=user_reward.status,
        claimed_at=user_reward.claimed_at,
        expires_at=user_reward.expires_at,
        used_at=user_reward.used_at,
        metadata=user_reward.metadata,
        notes=user_reward.notes,
        reward_name=user_reward.reward.name,
        reward_description=user_reward.reward.description,
        reward_type=user_reward.reward.reward_type,
        reward_value=user_reward.reward.value,
        reward_image_url=user_reward.reward.image_url,
        reward_icon_url=user_reward.reward.icon_url
    )


@router.get("/rewards/user/{user_id}", response_model=UserRewardListResponse)
async def get_user_rewards(
    user_id: UUID,
    status: Optional[RewardStatusEnum] = Query(None, description="Filter by reward status"),
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of items to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's claimed rewards"""
    # Users can only view their own rewards unless achievements are public
    if user_id != current_user.id:
        # Check if target user has public achievements
        target_user = db.query(User).filter(User.id == user_id).first()
        if not target_user or not target_user.is_achievements_public:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot view private rewards"
            )
    
    service = RewardsService(db)
    user_rewards, total_count = await service.get_user_rewards(
        user_id=user_id,
        status=status,
        skip=skip,
        limit=limit
    )
    
    return UserRewardListResponse(
        rewards=[
            UserRewardResponse(
                id=user_reward.id,
                reward_id=user_reward.reward_id,
                status=user_reward.status,
                claimed_at=user_reward.claimed_at,
                expires_at=user_reward.expires_at,
                used_at=user_reward.used_at,
                metadata=user_reward.metadata,
                notes=user_reward.notes,
                reward_name=user_reward.reward.name,
                reward_description=user_reward.reward.description,
                reward_type=user_reward.reward.reward_type,
                reward_value=user_reward.reward.value,
                reward_image_url=user_reward.reward.image_url,
                reward_icon_url=user_reward.reward.icon_url
            )
            for user_reward in user_rewards
        ],
        total_count=total_count,
        has_more=skip + limit < total_count
    )


# Achievement Endpoints
@router.get("/achievements", response_model=AchievementListResponse)
async def get_achievements(
    category: Optional[AchievementCategoryEnum] = Query(None, description="Filter by category"),
    achievement_type: Optional[AchievementTypeEnum] = Query(None, description="Filter by type"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    include_hidden: bool = Query(False, description="Include hidden achievements"),
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of items to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get available achievements"""
    service = RewardsService(db)
    achievements, total_count = await service.get_achievements(
        user_id=current_user.id,
        category=category,
        achievement_type=achievement_type,
        is_active=is_active,
        include_hidden=include_hidden,
        skip=skip,
        limit=limit
    )
    
    return AchievementListResponse(
        achievements=[
            AchievementResponse(
                id=achievement.id,
                name=achievement.name,
                description=achievement.description,
                achievement_type=achievement.achievement_type,
                category=achievement.category,
                difficulty=achievement.difficulty,
                icon_url=achievement.icon_url,
                badge_url=achievement.badge_url,
                color=achievement.color,
                target_value=achievement.target_value,
                target_unit=achievement.target_unit,
                criteria=achievement.criteria,
                points_reward=achievement.points_reward,
                reward_ids=achievement.reward_ids,
                is_active=achievement.is_active,
                is_hidden=achievement.is_hidden,
                metadata=achievement.metadata,
                created_at=achievement.created_at,
                updated_at=achievement.updated_at,
                user_progress=getattr(achievement, 'user_progress', None),
                progress_percentage=getattr(achievement, 'progress_percentage', None),
                is_unlocked=getattr(achievement, 'is_unlocked', None),
                unlocked_at=getattr(achievement, 'unlocked_at', None)
            )
            for achievement in achievements
        ],
        total_count=total_count,
        has_more=skip + limit < total_count
    )


@router.get("/achievements/{achievement_id}", response_model=AchievementResponse)
async def get_achievement(
    achievement_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get specific achievement by ID"""
    service = RewardsService(db)
    achievement = await service.get_achievement(achievement_id, current_user.id)
    
    return AchievementResponse(
        id=achievement.id,
        name=achievement.name,
        description=achievement.description,
        achievement_type=achievement.achievement_type,
        category=achievement.category,
        difficulty=achievement.difficulty,
        icon_url=achievement.icon_url,
        badge_url=achievement.badge_url,
        color=achievement.color,
        target_value=achievement.target_value,
        target_unit=achievement.target_unit,
        criteria=achievement.criteria,
        points_reward=achievement.points_reward,
        reward_ids=achievement.reward_ids,
        is_active=achievement.is_active,
        is_hidden=achievement.is_hidden,
        metadata=achievement.metadata,
        created_at=achievement.created_at,
        updated_at=achievement.updated_at,
        user_progress=getattr(achievement, 'user_progress', None),
        progress_percentage=getattr(achievement, 'progress_percentage', None),
        is_unlocked=getattr(achievement, 'is_unlocked', None),
        unlocked_at=getattr(achievement, 'unlocked_at', None)
    )


@router.post("/achievements/{achievement_id}/unlock", response_model=UserAchievementResponse)
async def unlock_achievement(
    achievement_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Manually unlock an achievement"""
    service = RewardsService(db)
    user_achievement = await service.unlock_achievement(achievement_id, current_user.id)
    
    return UserAchievementResponse(
        id=user_achievement.id,
        achievement_id=user_achievement.achievement_id,
        current_progress=user_achievement.current_progress,
        target_progress=user_achievement.target_progress,
        progress_percentage=user_achievement.progress_percentage,
        is_unlocked=user_achievement.is_unlocked,
        unlocked_at=user_achievement.unlocked_at,
        progress_data=user_achievement.progress_data,
        notes=user_achievement.notes,
        created_at=user_achievement.created_at,
        updated_at=user_achievement.updated_at,
        achievement_name=user_achievement.achievement.name,
        achievement_description=user_achievement.achievement.description,
        achievement_type=user_achievement.achievement.achievement_type,
        category=user_achievement.achievement.category,
        difficulty=user_achievement.achievement.difficulty,
        icon_url=user_achievement.achievement.icon_url,
        badge_url=user_achievement.achievement.badge_url,
        color=user_achievement.achievement.color,
        points_reward=user_achievement.achievement.points_reward
    )


@router.get("/achievements/user/{user_id}", response_model=UserAchievementListResponse)
async def get_user_achievements(
    user_id: UUID,
    is_unlocked: Optional[bool] = Query(None, description="Filter by unlocked status"),
    category: Optional[AchievementCategoryEnum] = Query(None, description="Filter by category"),
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of items to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's achievement progress"""
    # Users can only view their own achievements unless achievements are public
    if user_id != current_user.id:
        # Check if target user has public achievements
        target_user = db.query(User).filter(User.id == user_id).first()
        if not target_user or not target_user.is_achievements_public:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot view private achievements"
            )
    
    service = RewardsService(db)
    user_achievements, total_count = await service.get_user_achievements(
        user_id=user_id,
        is_unlocked=is_unlocked,
        category=category,
        skip=skip,
        limit=limit
    )
    
    return UserAchievementListResponse(
        achievements=[
            UserAchievementResponse(
                id=user_achievement.id,
                achievement_id=user_achievement.achievement_id,
                current_progress=user_achievement.current_progress,
                target_progress=user_achievement.target_progress,
                progress_percentage=user_achievement.progress_percentage,
                is_unlocked=user_achievement.is_unlocked,
                unlocked_at=user_achievement.unlocked_at,
                progress_data=user_achievement.progress_data,
                notes=user_achievement.notes,
                created_at=user_achievement.created_at,
                updated_at=user_achievement.updated_at,
                achievement_name=user_achievement.achievement.name,
                achievement_description=user_achievement.achievement.description,
                achievement_type=user_achievement.achievement.achievement_type,
                category=user_achievement.achievement.category,
                difficulty=user_achievement.achievement.difficulty,
                icon_url=user_achievement.achievement.icon_url,
                badge_url=user_achievement.achievement.badge_url,
                color=user_achievement.achievement.color,
                points_reward=user_achievement.achievement.points_reward
            )
            for user_achievement in user_achievements
        ],
        total_count=total_count,
        has_more=skip + limit < total_count
    )


@router.get("/achievements/progress", response_model=UserAchievementListResponse)
async def get_achievement_progress(
    is_unlocked: Optional[bool] = Query(None, description="Filter by unlocked status"),
    category: Optional[AchievementCategoryEnum] = Query(None, description="Filter by category"),
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of items to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user's achievement progress"""
    service = RewardsService(db)
    user_achievements, total_count = await service.get_user_achievements(
        user_id=current_user.id,
        is_unlocked=is_unlocked,
        category=category,
        skip=skip,
        limit=limit
    )
    
    return UserAchievementListResponse(
        achievements=[
            UserAchievementResponse(
                id=user_achievement.id,
                achievement_id=user_achievement.achievement_id,
                current_progress=user_achievement.current_progress,
                target_progress=user_achievement.target_progress,
                progress_percentage=user_achievement.progress_percentage,
                is_unlocked=user_achievement.is_unlocked,
                unlocked_at=user_achievement.unlocked_at,
                progress_data=user_achievement.progress_data,
                notes=user_achievement.notes,
                created_at=user_achievement.created_at,
                updated_at=user_achievement.updated_at,
                achievement_name=user_achievement.achievement.name,
                achievement_description=user_achievement.achievement.description,
                achievement_type=user_achievement.achievement.achievement_type,
                category=user_achievement.achievement.category,
                difficulty=user_achievement.achievement.difficulty,
                icon_url=user_achievement.achievement.icon_url,
                badge_url=user_achievement.achievement.badge_url,
                color=user_achievement.achievement.color,
                points_reward=user_achievement.achievement.points_reward
            )
            for user_achievement in user_achievements
        ],
        total_count=total_count,
        has_more=skip + limit < total_count
    )


# Points Endpoints
@router.get("/points", response_model=UserPointsResponse)
async def get_user_points(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's points balance"""
    service = RewardsService(db)
    user_points = await service.get_user_points(current_user.id)
    
    return UserPointsResponse(
        id=user_points.id,
        user_id=user_points.user_id,
        total_points=user_points.total_points,
        available_points=user_points.available_points,
        spent_points=user_points.spent_points,
        lifetime_earned=user_points.lifetime_earned,
        lifetime_spent=user_points.lifetime_spent,
        last_earned_at=user_points.last_earned_at,
        last_spent_at=user_points.last_spent_at,
        created_at=user_points.created_at,
        updated_at=user_points.updated_at
    )


@router.get("/points/history", response_model=PointsHistoryResponse)
async def get_points_history(
    transaction_type: Optional[str] = Query(None, description="Filter by transaction type"),
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of items to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's points transaction history"""
    service = RewardsService(db)
    transactions, total_count, current_balance = await service.get_points_history(
        user_id=current_user.id,
        transaction_type=transaction_type,
        skip=skip,
        limit=limit
    )
    
    return PointsHistoryResponse(
        transactions=[
            PointTransactionResponse(
                id=transaction.id,
                amount=transaction.amount,
                transaction_type=transaction.transaction_type,
                description=transaction.description,
                reference_id=transaction.reference_id,
                reference_type=transaction.reference_type,
                metadata=transaction.metadata,
                created_at=transaction.created_at
            )
            for transaction in transactions
        ],
        total_count=total_count,
        current_balance=current_balance
    )


# Challenge Rewards Endpoints
@router.get("/rewards/challenges/{challenge_id}", response_model=ChallengeRewardResponse)
async def get_challenge_rewards(
    challenge_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get rewards and achievements for a specific challenge"""
    service = RewardsService(db)
    challenge_rewards = await service.get_challenge_rewards(challenge_id, current_user.id)
    
    return ChallengeRewardResponse(
        challenge_id=challenge_rewards["challenge_id"],
        challenge_name=challenge_rewards["challenge_name"],
        rewards=[
            RewardResponse(
                id=reward.id,
                name=reward.name,
                description=reward.description,
                reward_type=reward.reward_type,
                value=reward.value,
                image_url=reward.image_url,
                icon_url=reward.icon_url,
                is_active=reward.is_active,
                start_date=reward.start_date,
                end_date=reward.end_date,
                max_claims=reward.max_claims,
                current_claims=reward.current_claims,
                required_points=reward.required_points,
                required_achievement_ids=reward.required_achievement_ids,
                required_challenge_ids=reward.required_challenge_ids,
                metadata=reward.metadata,
                created_at=reward.created_at,
                updated_at=reward.updated_at,
                is_claimable=getattr(reward, 'is_claimable', None),
                user_has_claimed=getattr(reward, 'user_has_claimed', None)
            )
            for reward in challenge_rewards["rewards"]
        ],
        achievements=[
            AchievementResponse(
                id=achievement.id,
                name=achievement.name,
                description=achievement.description,
                achievement_type=achievement.achievement_type,
                category=achievement.category,
                difficulty=achievement.difficulty,
                icon_url=achievement.icon_url,
                badge_url=achievement.badge_url,
                color=achievement.color,
                target_value=achievement.target_value,
                target_unit=achievement.target_unit,
                criteria=achievement.criteria,
                points_reward=achievement.points_reward,
                reward_ids=achievement.reward_ids,
                is_active=achievement.is_active,
                is_hidden=achievement.is_hidden,
                metadata=achievement.metadata,
                created_at=achievement.created_at,
                updated_at=achievement.updated_at,
                user_progress=getattr(achievement, 'user_progress', None),
                progress_percentage=getattr(achievement, 'progress_percentage', None),
                is_unlocked=getattr(achievement, 'is_unlocked', None),
                unlocked_at=getattr(achievement, 'unlocked_at', None)
            )
            for achievement in challenge_rewards["achievements"]
        ],
        total_points_available=challenge_rewards["total_points_available"]
    )


# Admin/Development Endpoints
@router.post("/admin/seed-defaults")
async def seed_default_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Seed default achievements and rewards (Development/Admin only)"""
    # In production, this should have proper admin authentication
    seeder = RewardsSeeder(db)
    result = await seeder.seed_all()
    
    return {
        "message": "Default rewards and achievements seeded successfully",
        "achievements_created": result["achievements_created"],
        "rewards_created": result["rewards_created"],
        "total_items": result["total_items"]
    }