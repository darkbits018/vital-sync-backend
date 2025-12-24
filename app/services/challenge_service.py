"""
Challenge system service layer
"""
from datetime import datetime, date, timedelta
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func, desc
from fastapi import HTTPException, status

from app.models.user import User
from app.models.challenge import (
    Challenge, ChallengeGoal, ChallengeMember, ChallengeProgress,
    ChallengeCategoryEnum, ChallengeStatusEnum, GoalTypeEnum
)
from app.models.workout import Workout
from app.models.nutrition import Meal
from app.schemas.challenge import (
    ChallengeCreate, ChallengeUpdate, ChallengeProgressUpdate,
    ChallengeInviteRequest, ChallengeFilter
)


class ChallengeService:
    def __init__(self, db: Session):
        self.db = db

    # Challenge Management Methods
    async def create_challenge(self, creator_id: UUID, challenge_data: ChallengeCreate) -> Challenge:
        """Create a new challenge"""
        # Create challenge
        challenge = Challenge(
            name=challenge_data.name,
            description=challenge_data.description,
            start_date=challenge_data.start_date,
            end_date=challenge_data.end_date,
            creator_id=creator_id,
            is_public=challenge_data.is_public,
            rules=challenge_data.rules,
            rewards=challenge_data.rewards,
            category=challenge_data.category,
            max_members=challenge_data.max_members,
            image_url=challenge_data.image_url,
            status=self._determine_status(challenge_data.start_date, challenge_data.end_date)
        )
        
        self.db.add(challenge)
        self.db.flush()  # Get the challenge ID
        
        # Create goals
        for goal_data in challenge_data.goals:
            goal = ChallengeGoal(
                challenge_id=challenge.id,
                name=goal_data.name,
                description=goal_data.description,
                target_value=goal_data.target_value,
                unit=goal_data.unit,
                goal_type=goal_data.goal_type,
                deadline=goal_data.deadline,
                is_required=goal_data.is_required,
                weight=goal_data.weight
            )
            self.db.add(goal)
        
        # Add creator as first member
        creator_member = ChallengeMember(
            challenge_id=challenge.id,
            user_id=creator_id
        )
        self.db.add(creator_member)
        
        self.db.commit()
        self.db.refresh(challenge)
        
        return challenge

    async def update_challenge(self, challenge_id: UUID, user_id: UUID, update_data: ChallengeUpdate) -> Challenge:
        """Update challenge details (creator only)"""
        challenge = self.db.query(Challenge).filter(Challenge.id == challenge_id).first()
        
        if not challenge:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Challenge not found"
            )
        
        # Check if user is creator
        if challenge.creator_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only challenge creator can update challenge details"
            )
        
        # Don't allow updates to active or completed challenges
        if challenge.status in [ChallengeStatusEnum.active, ChallengeStatusEnum.completed]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot update active or completed challenges"
            )
        
        # Update fields
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(challenge, field, value)
        
        # Update status if dates changed
        if 'start_date' in update_dict or 'end_date' in update_dict:
            challenge.status = self._determine_status(challenge.start_date, challenge.end_date)
        
        challenge.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(challenge)
        
        return challenge

    async def delete_challenge(self, challenge_id: UUID, user_id: UUID) -> bool:
        """Delete a challenge (creator only)"""
        challenge = self.db.query(Challenge).filter(Challenge.id == challenge_id).first()
        
        if not challenge:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Challenge not found"
            )
        
        # Check if user is creator
        if challenge.creator_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only challenge creator can delete the challenge"
            )
        
        # Mark as cancelled instead of deleting
        challenge.status = ChallengeStatusEnum.cancelled
        challenge.is_active = False
        challenge.updated_at = datetime.utcnow()
        
        self.db.commit()
        
        return True

    async def get_challenges(self, user_id: UUID, filters: Optional[ChallengeFilter] = None,
                           skip: int = 0, limit: int = 20) -> Tuple[List[Challenge], int]:
        """Get challenges with filtering"""
        query = self.db.query(Challenge).filter(Challenge.is_active == True)
        
        if filters:
            if filters.category:
                query = query.filter(Challenge.category == filters.category)
            if filters.status:
                query = query.filter(Challenge.status == filters.status)
            if filters.is_public is not None:
                query = query.filter(Challenge.is_public == filters.is_public)
            if filters.search:
                query = query.filter(Challenge.name.ilike(f"%{filters.search}%"))
            if filters.creator_id:
                query = query.filter(Challenge.creator_id == filters.creator_id)
        
        # Update statuses based on current date
        await self._update_challenge_statuses()
        
        total_count = query.count()
        challenges = query.order_by(desc(Challenge.created_at)).offset(skip).limit(limit).all()
        
        return challenges, total_count

    async def get_challenge_by_id(self, challenge_id: UUID, user_id: UUID) -> Challenge:
        """Get challenge by ID with full details"""
        challenge = self.db.query(Challenge).options(
            joinedload(Challenge.goals),
            joinedload(Challenge.members),
            joinedload(Challenge.creator)
        ).filter(Challenge.id == challenge_id).first()
        
        if not challenge:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Challenge not found"
            )
        
        return challenge

    # Member Management Methods
    async def join_challenge(self, challenge_id: UUID, user_id: UUID) -> ChallengeMember:
        """Join a challenge"""
        challenge = self.db.query(Challenge).filter(Challenge.id == challenge_id).first()
        
        if not challenge:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Challenge not found"
            )
        
        # Check if challenge is active or upcoming
        if challenge.status not in [ChallengeStatusEnum.upcoming, ChallengeStatusEnum.active]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot join completed or cancelled challenges"
            )
        
        # Check if user is already a member
        existing_member = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.user_id == user_id,
            ChallengeMember.is_active == True
        ).first()
        
        if existing_member:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User is already a member of this challenge"
            )
        
        # Check member capacity
        member_count = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.is_active == True
        ).count()
        
        if member_count >= challenge.max_members:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Challenge is at maximum capacity"
            )
        
        # Create membership
        member = ChallengeMember(
            challenge_id=challenge_id,
            user_id=user_id
        )
        
        self.db.add(member)
        self.db.commit()
        self.db.refresh(member)
        
        return member

    async def leave_challenge(self, challenge_id: UUID, user_id: UUID) -> bool:
        """Leave a challenge"""
        member = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.user_id == user_id,
            ChallengeMember.is_active == True
        ).first()
        
        if not member:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership not found"
            )
        
        # Mark as inactive instead of deleting
        member.is_active = False
        
        self.db.commit()
        
        return True

    async def get_challenge_members(self, challenge_id: UUID, skip: int = 0, limit: int = 50) -> Tuple[List[ChallengeMember], int]:
        """Get challenge members"""
        query = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.is_active == True
        ).options(joinedload(ChallengeMember.user))
        
        total_count = query.count()
        members = query.order_by(ChallengeMember.current_score.desc()).offset(skip).limit(limit).all()
        
        return members, total_count

    # Progress Tracking Methods
    async def update_progress(self, challenge_id: UUID, user_id: UUID, progress_data: ChallengeProgressUpdate) -> ChallengeProgress:
        """Update user progress for a challenge goal"""
        # Verify membership
        member = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.user_id == user_id,
            ChallengeMember.is_active == True
        ).first()
        
        if not member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not a member of this challenge"
            )
        
        # Verify goal belongs to challenge
        goal = self.db.query(ChallengeGoal).filter(
            ChallengeGoal.id == progress_data.goal_id,
            ChallengeGoal.challenge_id == challenge_id
        ).first()
        
        if not goal:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Goal not found for this challenge"
            )
        
        # Create or update progress record
        progress = self.db.query(ChallengeProgress).filter(
            ChallengeProgress.challenge_id == challenge_id,
            ChallengeProgress.member_id == member.id,
            ChallengeProgress.goal_id == progress_data.goal_id,
            ChallengeProgress.progress_date == date.today()
        ).first()
        
        if progress:
            progress.current_value = progress_data.current_value
            progress.notes = progress_data.notes
            progress.metadata = progress_data.metadata
            progress.updated_at = datetime.utcnow()
        else:
            progress = ChallengeProgress(
                challenge_id=challenge_id,
                member_id=member.id,
                goal_id=progress_data.goal_id,
                current_value=progress_data.current_value,
                notes=progress_data.notes,
                metadata=progress_data.metadata
            )
            self.db.add(progress)
        
        self.db.commit()
        self.db.refresh(progress)
        
        # Recalculate member score and completion
        await self._recalculate_member_stats(member.id)
        
        return progress

    async def get_user_progress(self, challenge_id: UUID, user_id: UUID) -> List[ChallengeProgress]:
        """Get user's progress for all goals in a challenge"""
        member = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.user_id == user_id,
            ChallengeMember.is_active == True
        ).first()
        
        if not member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not a member of this challenge"
            )
        
        progress_records = self.db.query(ChallengeProgress).filter(
            ChallengeProgress.member_id == member.id
        ).options(joinedload(ChallengeProgress.goal)).all()
        
        return progress_records

    # Leaderboard Methods
    async def get_leaderboard(self, challenge_id: UUID, skip: int = 0, limit: int = 50) -> dict:
        """Get challenge leaderboard"""
        challenge = self.db.query(Challenge).filter(Challenge.id == challenge_id).first()
        
        if not challenge:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Challenge not found"
            )
        
        # Recalculate all member stats
        await self._recalculate_leaderboard(challenge_id)
        
        # Get members ordered by score
        members = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.is_active == True
        ).options(joinedload(ChallengeMember.user)).order_by(
            desc(ChallengeMember.current_score),
            ChallengeMember.joined_at
        ).offset(skip).limit(limit).all()
        
        total_members = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.is_active == True
        ).count()
        
        return {
            "challenge_id": challenge_id,
            "challenge_name": challenge.name,
            "total_members": total_members,
            "leaderboard": members
        }

    # Invitation Methods
    async def invite_users(self, challenge_id: UUID, inviter_id: UUID, invite_data: ChallengeInviteRequest) -> dict:
        """Invite users to a challenge"""
        challenge = self.db.query(Challenge).filter(Challenge.id == challenge_id).first()
        
        if not challenge:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Challenge not found"
            )
        
        # Check if user is creator or member
        is_creator = challenge.creator_id == inviter_id
        is_member = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.user_id == inviter_id,
            ChallengeMember.is_active == True
        ).first() is not None
        
        if not (is_creator or is_member):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only challenge creator or members can invite users"
            )
        
        # Get invited users
        invited_users = self.db.query(User).filter(User.id.in_(invite_data.user_ids)).all()
        
        # In a real implementation, this would send notifications/emails
        return {
            "challenge_name": challenge.name,
            "challenge_id": str(challenge_id),
            "invited_users": [{"id": str(user.id), "name": user.name, "email": user.email} for user in invited_users],
            "message": invite_data.message
        }

    # Template Methods
    async def get_challenge_templates(self) -> List[dict]:
        """Get predefined challenge templates"""
        templates = [
            {
                "name": "30-Day Workout Challenge",
                "description": "Complete 30 workouts in 30 days",
                "category": ChallengeCategoryEnum.workouts,
                "duration_days": 30,
                "suggested_goals": [
                    {"name": "Total Workouts", "target_value": 30, "unit": "workouts", "goal_type": "total"},
                    {"name": "Workout Streak", "target_value": 7, "unit": "days", "goal_type": "streak"}
                ],
                "rules_template": "Complete at least one workout per day for 30 consecutive days",
                "rewards_template": "Achievement badge and bragging rights!"
            },
            {
                "name": "Meal Prep Master",
                "description": "Log all meals for 21 days",
                "category": ChallengeCategoryEnum.meals,
                "duration_days": 21,
                "suggested_goals": [
                    {"name": "Meals Logged", "target_value": 63, "unit": "meals", "goal_type": "total"},
                    {"name": "Daily Average", "target_value": 3, "unit": "meals/day", "goal_type": "daily_average"}
                ],
                "rules_template": "Log at least 3 meals per day for 21 days",
                "rewards_template": "Nutrition tracking pro badge"
            },
            {
                "name": "Weight Loss Sprint",
                "description": "Lose weight in 8 weeks",
                "category": ChallengeCategoryEnum.weight,
                "duration_days": 56,
                "suggested_goals": [
                    {"name": "Weight Loss", "target_value": 5, "unit": "kg", "goal_type": "target_value"}
                ],
                "rules_template": "Achieve your weight loss goal through healthy diet and exercise",
                "rewards_template": "Weight loss champion badge"
            }
        ]
        
        return templates

    # Utility Methods
    def _determine_status(self, start_date: date, end_date: date) -> ChallengeStatusEnum:
        """Determine challenge status based on dates"""
        today = date.today()
        
        if today < start_date:
            return ChallengeStatusEnum.upcoming
        elif start_date <= today <= end_date:
            return ChallengeStatusEnum.active
        else:
            return ChallengeStatusEnum.completed

    async def _update_challenge_statuses(self):
        """Update challenge statuses based on current date"""
        today = date.today()
        
        # Update upcoming to active
        self.db.query(Challenge).filter(
            Challenge.status == ChallengeStatusEnum.upcoming,
            Challenge.start_date <= today,
            Challenge.is_active == True
        ).update({"status": ChallengeStatusEnum.active})
        
        # Update active to completed
        self.db.query(Challenge).filter(
            Challenge.status == ChallengeStatusEnum.active,
            Challenge.end_date < today,
            Challenge.is_active == True
        ).update({"status": ChallengeStatusEnum.completed})
        
        self.db.commit()

    async def _recalculate_member_stats(self, member_id: UUID):
        """Recalculate member score and completion percentage"""
        member = self.db.query(ChallengeMember).filter(ChallengeMember.id == member_id).first()
        if not member:
            return
        
        # Get all goals for the challenge
        goals = self.db.query(ChallengeGoal).filter(
            ChallengeGoal.challenge_id == member.challenge_id
        ).all()
        
        if not goals:
            return
        
        total_score = 0.0
        total_weight = 0.0
        
        for goal in goals:
            # Get latest progress for this goal
            progress = self.db.query(ChallengeProgress).filter(
                ChallengeProgress.member_id == member_id,
                ChallengeProgress.goal_id == goal.id
            ).order_by(desc(ChallengeProgress.progress_date)).first()
            
            if progress:
                # Calculate progress percentage
                progress_pct = min((progress.current_value / goal.target_value) * 100, 100)
                # Weight the score
                total_score += progress_pct * goal.weight
                total_weight += goal.weight
        
        # Calculate final score and completion
        if total_weight > 0:
            member.current_score = total_score / total_weight
            member.completion_percentage = member.current_score
        
        self.db.commit()

    async def _recalculate_leaderboard(self, challenge_id: UUID):
        """Recalculate ranks for all members"""
        members = self.db.query(ChallengeMember).filter(
            ChallengeMember.challenge_id == challenge_id,
            ChallengeMember.is_active == True
        ).order_by(desc(ChallengeMember.current_score), ChallengeMember.joined_at).all()
        
        for rank, member in enumerate(members, start=1):
            member.rank = rank
        
        self.db.commit()