"""
Rewards and Achievements Service Layer
"""
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, desc, func
from fastapi import HTTPException, status
from typing import List, Optional, Tuple, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta

from app.models.rewards import (
    Reward, UserReward, Achievement, UserAchievement, 
    UserPoints, PointTransaction, RewardStatusEnum,
    AchievementTypeEnum, AchievementCategoryEnum
)
from app.models.user import User
from app.models.challenge import Challenge, ChallengeMember
from app.schemas.rewards import (
    RewardCreate, RewardUpdate, AchievementCreate, AchievementUpdate,
    ClaimRewardRequest, AchievementProgressUpdate
)


class RewardsService:
    """Service for managing rewards and achievements"""
    
    def __init__(self, db: Session):
        self.db = db

    # Reward Management
    async def get_rewards(
        self, 
        user_id: Optional[UUID] = None,
        reward_type: Optional[str] = None,
        is_active: Optional[bool] = None,
        skip: int = 0, 
        limit: int = 20
    ) -> Tuple[List[Reward], int]:
        """Get rewards with optional filtering"""
        query = self.db.query(Reward)
        
        if is_active is not None:
            query = query.filter(Reward.is_active == is_active)
        
        if reward_type:
            query = query.filter(Reward.reward_type == reward_type)
        
        # Filter by availability dates
        now = datetime.utcnow()
        query = query.filter(
            or_(
                Reward.start_date.is_(None),
                Reward.start_date <= now
            )
        ).filter(
            or_(
                Reward.end_date.is_(None),
                Reward.end_date >= now
            )
        )
        
        total_count = query.count()
        rewards = query.order_by(desc(Reward.created_at)).offset(skip).limit(limit).all()
        
        # If user_id provided, add user-specific information
        if user_id and rewards:
            await self._add_user_reward_info(rewards, user_id)
        
        return rewards, total_count

    async def get_reward(self, reward_id: UUID, user_id: Optional[UUID] = None) -> Reward:
        """Get specific reward by ID"""
        reward = self.db.query(Reward).filter(Reward.id == reward_id).first()
        
        if not reward:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reward not found"
            )
        
        if user_id:
            await self._add_user_reward_info([reward], user_id)
        
        return reward

    async def create_reward(self, reward_data: RewardCreate) -> Reward:
        """Create a new reward"""
        reward = Reward(
            name=reward_data.name,
            description=reward_data.description,
            reward_type=reward_data.reward_type,
            value=reward_data.value,
            image_url=reward_data.image_url,
            icon_url=reward_data.icon_url,
            is_active=reward_data.is_active,
            start_date=reward_data.start_date,
            end_date=reward_data.end_date,
            max_claims=reward_data.max_claims,
            required_points=reward_data.required_points,
            required_achievement_ids=reward_data.required_achievement_ids,
            required_challenge_ids=reward_data.required_challenge_ids,
            metadata=reward_data.metadata
        )
        
        self.db.add(reward)
        self.db.commit()
        self.db.refresh(reward)
        
        return reward

    async def update_reward(self, reward_id: UUID, update_data: RewardUpdate) -> Reward:
        """Update an existing reward"""
        reward = self.db.query(Reward).filter(Reward.id == reward_id).first()
        
        if not reward:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reward not found"
            )
        
        # Update fields
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(reward, field, value)
        
        reward.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(reward)
        
        return reward

    async def delete_reward(self, reward_id: UUID) -> bool:
        """Delete a reward"""
        reward = self.db.query(Reward).filter(Reward.id == reward_id).first()
        
        if not reward:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reward not found"
            )
        
        # Check if reward has been claimed
        claims_count = self.db.query(UserReward).filter(UserReward.reward_id == reward_id).count()
        if claims_count > 0:
            # Soft delete by deactivating
            reward.is_active = False
            self.db.commit()
        else:
            # Hard delete if no claims
            self.db.delete(reward)
            self.db.commit()
        
        return True

    async def claim_reward(self, reward_id: UUID, user_id: UUID, claim_data: ClaimRewardRequest) -> UserReward:
        """Claim a reward for a user"""
        # Get reward and validate
        reward = await self.get_reward(reward_id)
        
        if not reward.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reward is not active"
            )
        
        # Check if reward is available (date range)
        now = datetime.utcnow()
        if reward.start_date and reward.start_date > now:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reward is not yet available"
            )
        
        if reward.end_date and reward.end_date < now:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reward has expired"
            )
        
        # Check max claims
        if reward.max_claims and reward.current_claims >= reward.max_claims:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reward claim limit reached"
            )
        
        # Check if user already claimed this reward
        existing_claim = self.db.query(UserReward).filter(
            UserReward.user_id == user_id,
            UserReward.reward_id == reward_id
        ).first()
        
        if existing_claim:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reward already claimed"
            )
        
        # Check user requirements
        await self._validate_reward_requirements(reward, user_id)
        
        # Create user reward
        user_reward = UserReward(
            user_id=user_id,
            reward_id=reward_id,
            status=RewardStatusEnum.claimed,
            notes=claim_data.notes,
            expires_at=reward.end_date
        )
        
        # Update reward claim count
        reward.current_claims += 1
        
        # Deduct points if required
        if reward.required_points and reward.required_points > 0:
            await self._deduct_user_points(
                user_id, 
                reward.required_points, 
                "reward_claim", 
                f"Claimed reward: {reward.name}",
                reward_id
            )
        
        self.db.add(user_reward)
        self.db.commit()
        self.db.refresh(user_reward)
        
        return user_reward

    async def get_user_rewards(
        self, 
        user_id: UUID, 
        status: Optional[RewardStatusEnum] = None,
        skip: int = 0, 
        limit: int = 20
    ) -> Tuple[List[UserReward], int]:
        """Get user's claimed rewards"""
        query = self.db.query(UserReward).filter(UserReward.user_id == user_id).options(
            joinedload(UserReward.reward)
        )
        
        if status:
            query = query.filter(UserReward.status == status)
        
        total_count = query.count()
        user_rewards = query.order_by(desc(UserReward.claimed_at)).offset(skip).limit(limit).all()
        
        return user_rewards, total_count

    # Achievement Management
    async def get_achievements(
        self, 
        user_id: Optional[UUID] = None,
        category: Optional[AchievementCategoryEnum] = None,
        achievement_type: Optional[AchievementTypeEnum] = None,
        is_active: Optional[bool] = None,
        include_hidden: bool = False,
        skip: int = 0, 
        limit: int = 20
    ) -> Tuple[List[Achievement], int]:
        """Get achievements with optional filtering"""
        query = self.db.query(Achievement)
        
        if is_active is not None:
            query = query.filter(Achievement.is_active == is_active)
        
        if category:
            query = query.filter(Achievement.category == category)
        
        if achievement_type:
            query = query.filter(Achievement.achievement_type == achievement_type)
        
        if not include_hidden:
            query = query.filter(Achievement.is_hidden == False)
        
        total_count = query.count()
        achievements = query.order_by(desc(Achievement.created_at)).offset(skip).limit(limit).all()
        
        # If user_id provided, add user-specific information
        if user_id and achievements:
            await self._add_user_achievement_info(achievements, user_id)
        
        return achievements, total_count

    async def get_achievement(self, achievement_id: UUID, user_id: Optional[UUID] = None) -> Achievement:
        """Get specific achievement by ID"""
        achievement = self.db.query(Achievement).filter(Achievement.id == achievement_id).first()
        
        if not achievement:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Achievement not found"
            )
        
        if user_id:
            await self._add_user_achievement_info([achievement], user_id)
        
        return achievement

    async def create_achievement(self, achievement_data: AchievementCreate) -> Achievement:
        """Create a new achievement"""
        achievement = Achievement(
            name=achievement_data.name,
            description=achievement_data.description,
            achievement_type=achievement_data.achievement_type,
            category=achievement_data.category,
            difficulty=achievement_data.difficulty,
            icon_url=achievement_data.icon_url,
            badge_url=achievement_data.badge_url,
            color=achievement_data.color,
            target_value=achievement_data.target_value,
            target_unit=achievement_data.target_unit,
            criteria=achievement_data.criteria,
            points_reward=achievement_data.points_reward,
            reward_ids=achievement_data.reward_ids,
            is_active=achievement_data.is_active,
            is_hidden=achievement_data.is_hidden,
            metadata=achievement_data.metadata
        )
        
        self.db.add(achievement)
        self.db.commit()
        self.db.refresh(achievement)
        
        return achievement

    async def update_achievement(self, achievement_id: UUID, update_data: AchievementUpdate) -> Achievement:
        """Update an existing achievement"""
        achievement = self.db.query(Achievement).filter(Achievement.id == achievement_id).first()
        
        if not achievement:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Achievement not found"
            )
        
        # Update fields
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(achievement, field, value)
        
        achievement.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(achievement)
        
        return achievement

    async def delete_achievement(self, achievement_id: UUID) -> bool:
        """Delete an achievement"""
        achievement = self.db.query(Achievement).filter(Achievement.id == achievement_id).first()
        
        if not achievement:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Achievement not found"
            )
        
        # Check if achievement has user progress
        progress_count = self.db.query(UserAchievement).filter(
            UserAchievement.achievement_id == achievement_id
        ).count()
        
        if progress_count > 0:
            # Soft delete by deactivating
            achievement.is_active = False
            self.db.commit()
        else:
            # Hard delete if no progress
            self.db.delete(achievement)
            self.db.commit()
        
        return True

    async def get_user_achievements(
        self, 
        user_id: UUID,
        is_unlocked: Optional[bool] = None,
        category: Optional[AchievementCategoryEnum] = None,
        skip: int = 0, 
        limit: int = 20
    ) -> Tuple[List[UserAchievement], int]:
        """Get user's achievement progress"""
        query = self.db.query(UserAchievement).filter(
            UserAchievement.user_id == user_id
        ).options(
            joinedload(UserAchievement.achievement)
        )
        
        if is_unlocked is not None:
            query = query.filter(UserAchievement.is_unlocked == is_unlocked)
        
        if category:
            query = query.join(Achievement).filter(Achievement.category == category)
        
        total_count = query.count()
        user_achievements = query.order_by(
            desc(UserAchievement.is_unlocked),
            desc(UserAchievement.progress_percentage),
            desc(UserAchievement.updated_at)
        ).offset(skip).limit(limit).all()
        
        return user_achievements, total_count

    async def update_achievement_progress(
        self, 
        achievement_id: UUID, 
        user_id: UUID, 
        progress_data: AchievementProgressUpdate
    ) -> UserAchievement:
        """Update user's progress on an achievement"""
        # Get or create user achievement
        user_achievement = self.db.query(UserAchievement).filter(
            UserAchievement.user_id == user_id,
            UserAchievement.achievement_id == achievement_id
        ).first()
        
        achievement = await self.get_achievement(achievement_id)
        
        if not user_achievement:
            # Create new progress record
            user_achievement = UserAchievement(
                user_id=user_id,
                achievement_id=achievement_id,
                target_progress=achievement.target_value or 1.0,
                current_progress=0.0,
                progress_percentage=0.0
            )
            self.db.add(user_achievement)
        
        # Update progress
        user_achievement.current_progress = progress_data.progress_value
        user_achievement.progress_data = progress_data.progress_data
        user_achievement.notes = progress_data.notes
        user_achievement.updated_at = datetime.utcnow()
        
        # Calculate progress percentage
        if user_achievement.target_progress > 0:
            user_achievement.progress_percentage = min(
                (user_achievement.current_progress / user_achievement.target_progress) * 100, 
                100.0
            )
        
        # Check if achievement is unlocked
        if not user_achievement.is_unlocked and user_achievement.progress_percentage >= 100.0:
            await self._unlock_achievement(user_achievement, achievement)
        
        self.db.commit()
        self.db.refresh(user_achievement)
        
        return user_achievement

    async def unlock_achievement(self, achievement_id: UUID, user_id: UUID) -> UserAchievement:
        """Manually unlock an achievement for a user"""
        user_achievement = self.db.query(UserAchievement).filter(
            UserAchievement.user_id == user_id,
            UserAchievement.achievement_id == achievement_id
        ).first()
        
        achievement = await self.get_achievement(achievement_id)
        
        if not user_achievement:
            # Create new achievement record
            user_achievement = UserAchievement(
                user_id=user_id,
                achievement_id=achievement_id,
                target_progress=achievement.target_value or 1.0,
                current_progress=achievement.target_value or 1.0,
                progress_percentage=100.0
            )
            self.db.add(user_achievement)
        
        if not user_achievement.is_unlocked:
            await self._unlock_achievement(user_achievement, achievement)
        
        self.db.commit()
        self.db.refresh(user_achievement)
        
        return user_achievement

    # Points Management
    async def get_user_points(self, user_id: UUID) -> UserPoints:
        """Get user's points balance"""
        user_points = self.db.query(UserPoints).filter(UserPoints.user_id == user_id).first()
        
        if not user_points:
            # Create initial points record
            user_points = UserPoints(user_id=user_id)
            self.db.add(user_points)
            self.db.commit()
            self.db.refresh(user_points)
        
        return user_points

    async def get_points_history(
        self, 
        user_id: UUID, 
        transaction_type: Optional[str] = None,
        skip: int = 0, 
        limit: int = 20
    ) -> Tuple[List[PointTransaction], int, int]:
        """Get user's points transaction history"""
        user_points = await self.get_user_points(user_id)
        
        query = self.db.query(PointTransaction).filter(
            PointTransaction.user_points_id == user_points.id
        )
        
        if transaction_type:
            query = query.filter(PointTransaction.transaction_type == transaction_type)
        
        total_count = query.count()
        transactions = query.order_by(desc(PointTransaction.created_at)).offset(skip).limit(limit).all()
        
        return transactions, total_count, user_points.available_points

    # Challenge Rewards
    async def get_challenge_rewards(self, challenge_id: UUID, user_id: Optional[UUID] = None) -> Dict[str, Any]:
        """Get rewards and achievements for a specific challenge"""
        challenge = self.db.query(Challenge).filter(Challenge.id == challenge_id).first()
        
        if not challenge:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Challenge not found"
            )
        
        # Get challenge-specific rewards
        rewards = self.db.query(Reward).filter(
            Reward.required_challenge_ids.contains([str(challenge_id)]),
            Reward.is_active == True
        ).all()
        
        # Get challenge-related achievements
        achievements = self.db.query(Achievement).filter(
            Achievement.category == AchievementCategoryEnum.challenge,
            Achievement.is_active == True
        ).all()
        
        # Add user-specific info if requested
        if user_id:
            if rewards:
                await self._add_user_reward_info(rewards, user_id)
            if achievements:
                await self._add_user_achievement_info(achievements, user_id)
        
        # Calculate total points available
        total_points = sum(achievement.points_reward for achievement in achievements)
        
        return {
            "challenge_id": challenge_id,
            "challenge_name": challenge.name,
            "rewards": rewards,
            "achievements": achievements,
            "total_points_available": total_points
        }

    # Private Helper Methods
    async def _add_user_reward_info(self, rewards: List[Reward], user_id: UUID):
        """Add user-specific information to rewards"""
        user_points = await self.get_user_points(user_id)
        
        # Get user's claimed rewards
        claimed_reward_ids = {
            ur.reward_id for ur in self.db.query(UserReward).filter(
                UserReward.user_id == user_id
            ).all()
        }
        
        for reward in rewards:
            reward.user_has_claimed = reward.id in claimed_reward_ids
            reward.is_claimable = (
                not reward.user_has_claimed and
                reward.is_active and
                (not reward.required_points or user_points.available_points >= reward.required_points)
            )

    async def _add_user_achievement_info(self, achievements: List[Achievement], user_id: UUID):
        """Add user-specific information to achievements"""
        # Get user's achievement progress
        user_achievements = {
            ua.achievement_id: ua for ua in self.db.query(UserAchievement).filter(
                UserAchievement.user_id == user_id,
                UserAchievement.achievement_id.in_([a.id for a in achievements])
            ).all()
        }
        
        for achievement in achievements:
            user_achievement = user_achievements.get(achievement.id)
            if user_achievement:
                achievement.user_progress = user_achievement.current_progress
                achievement.progress_percentage = user_achievement.progress_percentage
                achievement.is_unlocked = user_achievement.is_unlocked
                achievement.unlocked_at = user_achievement.unlocked_at
            else:
                achievement.user_progress = 0.0
                achievement.progress_percentage = 0.0
                achievement.is_unlocked = False
                achievement.unlocked_at = None

    async def _validate_reward_requirements(self, reward: Reward, user_id: UUID):
        """Validate if user meets reward requirements"""
        # Check points requirement
        if reward.required_points and reward.required_points > 0:
            user_points = await self.get_user_points(user_id)
            if user_points.available_points < reward.required_points:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Insufficient points. Required: {reward.required_points}, Available: {user_points.available_points}"
                )
        
        # Check achievement requirements
        if reward.required_achievement_ids:
            unlocked_achievements = self.db.query(UserAchievement).filter(
                UserAchievement.user_id == user_id,
                UserAchievement.achievement_id.in_(reward.required_achievement_ids),
                UserAchievement.is_unlocked == True
            ).count()
            
            if unlocked_achievements < len(reward.required_achievement_ids):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Required achievements not unlocked"
                )
        
        # Check challenge requirements
        if reward.required_challenge_ids:
            completed_challenges = self.db.query(ChallengeMember).join(Challenge).filter(
                ChallengeMember.user_id == user_id,
                Challenge.id.in_(reward.required_challenge_ids),
                Challenge.status == "completed"
            ).count()
            
            if completed_challenges < len(reward.required_challenge_ids):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Required challenges not completed"
                )

    async def _unlock_achievement(self, user_achievement: UserAchievement, achievement: Achievement):
        """Unlock an achievement and award points/rewards"""
        user_achievement.is_unlocked = True
        user_achievement.unlocked_at = datetime.utcnow()
        user_achievement.progress_percentage = 100.0
        
        # Award points
        if achievement.points_reward > 0:
            await self._award_user_points(
                user_achievement.user_id,
                achievement.points_reward,
                "achievement_unlock",
                f"Unlocked achievement: {achievement.name}",
                achievement.id
            )

    async def _award_user_points(
        self, 
        user_id: UUID, 
        points: int, 
        transaction_type: str, 
        description: str,
        reference_id: Optional[UUID] = None
    ):
        """Award points to a user"""
        user_points = await self.get_user_points(user_id)
        
        # Update points balance
        user_points.total_points += points
        user_points.available_points += points
        user_points.lifetime_earned += points
        user_points.last_earned_at = datetime.utcnow()
        user_points.updated_at = datetime.utcnow()
        
        # Create transaction record
        transaction = PointTransaction(
            user_points_id=user_points.id,
            amount=points,
            transaction_type=transaction_type,
            description=description,
            reference_id=reference_id,
            reference_type="achievement" if transaction_type == "achievement_unlock" else None
        )
        
        self.db.add(transaction)

    async def _deduct_user_points(
        self, 
        user_id: UUID, 
        points: int, 
        transaction_type: str, 
        description: str,
        reference_id: Optional[UUID] = None
    ):
        """Deduct points from a user"""
        user_points = await self.get_user_points(user_id)
        
        if user_points.available_points < points:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Insufficient points"
            )
        
        # Update points balance
        user_points.available_points -= points
        user_points.spent_points += points
        user_points.lifetime_spent += points
        user_points.last_spent_at = datetime.utcnow()
        user_points.updated_at = datetime.utcnow()
        
        # Create transaction record
        transaction = PointTransaction(
            user_points_id=user_points.id,
            amount=-points,
            transaction_type=transaction_type,
            description=description,
            reference_id=reference_id,
            reference_type="reward" if transaction_type == "reward_claim" else None
        )
        
        self.db.add(transaction)