"""
User service for database operations
"""
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional, Dict, Any, List
import uuid
from datetime import datetime

from app.models.user import User, MacroTargets
from app.models.nutrition import Meal
from app.models.workout import Workout


class UserService:
    """Service for user-related database operations"""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def get_user_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID"""
        return self.db.query(User).filter(User.id == user_id).first()
    
    async def get_user_by_firebase_uid(self, firebase_uid: str) -> Optional[User]:
        """Get user by Firebase UID"""
        return self.db.query(User).filter(User.firebase_uid == firebase_uid).first()
    
    async def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        return self.db.query(User).filter(User.email == email.lower()).first()
    
    async def create_user(self, user_data: Dict[str, Any]) -> User:
        """
        Create new user
        
        Args:
            user_data: User creation data
            
        Returns:
            Created User instance
        """
        # Ensure email is lowercase
        if "email" in user_data:
            user_data["email"] = user_data["email"].lower()
        
        user = User(
            id=uuid.uuid4(),
            **user_data
        )
        
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        
        return user
    
    async def update_user(self, user_id: str, update_data: Dict[str, Any]) -> Optional[User]:
        """
        Update user profile
        
        Args:
            user_id: User ID
            update_data: Fields to update
            
        Returns:
            Updated User instance or None if not found
        """
        user = await self.get_user_by_id(user_id)
        if not user:
            return None
        
        # Update fields
        for field, value in update_data.items():
            if hasattr(user, field):
                if field == "email" and value:
                    value = value.lower()
                setattr(user, field, value)
        
        user.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(user)
        
        return user
    
    async def delete_user(self, user_id: str) -> bool:
        """
        Delete user and all related data
        
        Args:
            user_id: User ID
            
        Returns:
            True if successful
        """
        user = await self.get_user_by_id(user_id)
        if not user:
            return False
        
        try:
            # Delete user (cascades to related records)
            self.db.delete(user)
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            return False
    
    async def get_user_macro_targets(self, user_id: str) -> Optional[MacroTargets]:
        """Get user's macro targets"""
        return self.db.query(MacroTargets).filter(MacroTargets.user_id == user_id).first()
    
    async def search_users(self, query: str, limit: int = 20, exclude_user_id: Optional[str] = None) -> List[User]:
        """
        Search users by name or email
        
        Args:
            query: Search query
            limit: Maximum results
            exclude_user_id: User ID to exclude from results
            
        Returns:
            List of matching users
        """
        query_filter = self.db.query(User).filter(
            and_(
                User.name.ilike(f"%{query}%") | User.email.ilike(f"%{query}%"),
                User.id != exclude_user_id if exclude_user_id else True
            )
        )
        
        return query_filter.limit(limit).all()
    
    async def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        """
        Get user statistics
        
        Args:
            user_id: User ID
            
        Returns:
            Dictionary with user stats
        """
        user = await self.get_user_by_id(user_id)
        if not user:
            return {}
        
        # Count meals
        meal_count = self.db.query(Meal).filter(Meal.user_id == user_id).count()
        
        # Count workouts
        workout_count = self.db.query(Workout).filter(Workout.user_id == user_id).count()
        
        # Calculate days since joining
        days_since_joining = (datetime.utcnow() - user.created_at).days
        
        return {
            "total_meals": meal_count,
            "total_workouts": workout_count,
            "days_since_joining": days_since_joining,
            "member_since": user.created_at.isoformat()
        }
    
    async def update_user_avatar(self, user_id: str, avatar_url: str) -> Optional[User]:
        """
        Update user avatar URL
        
        Args:
            user_id: User ID
            avatar_url: New avatar URL
            
        Returns:
            Updated User instance or None if not found
        """
        return await self.update_user(user_id, {"avatar_url": avatar_url})
    
    async def get_users_by_ids(self, user_ids: List[str]) -> List[User]:
        """
        Get multiple users by IDs
        
        Args:
            user_ids: List of user IDs
            
        Returns:
            List of User instances
        """
        return self.db.query(User).filter(User.id.in_(user_ids)).all()
    
    async def check_email_exists(self, email: str, exclude_user_id: Optional[str] = None) -> bool:
        """
        Check if email already exists
        
        Args:
            email: Email to check
            exclude_user_id: User ID to exclude from check
            
        Returns:
            True if email exists
        """
        query = self.db.query(User).filter(User.email == email.lower())
        
        if exclude_user_id:
            query = query.filter(User.id != exclude_user_id)
        
        return query.first() is not None
    
    async def get_user_profile_completion(self, user_id: str) -> Dict[str, Any]:
        """
        Calculate user profile completion percentage
        
        Args:
            user_id: User ID
            
        Returns:
            Dictionary with completion info
        """
        user = await self.get_user_by_id(user_id)
        if not user:
            return {"completion_percentage": 0, "missing_fields": []}
        
        required_fields = ["name", "email", "height", "weight", "age", "gender", "goal", "activity_level"]
        optional_fields = ["avatar_url"]
        
        completed_required = sum(1 for field in required_fields if getattr(user, field) is not None)
        completed_optional = sum(1 for field in optional_fields if getattr(user, field) is not None)
        
        total_fields = len(required_fields) + len(optional_fields)
        completed_fields = completed_required + completed_optional
        
        missing_required = [field for field in required_fields if getattr(user, field) is None]
        missing_optional = [field for field in optional_fields if getattr(user, field) is None]
        
        return {
            "completion_percentage": round((completed_fields / total_fields) * 100, 1),
            "required_completed": completed_required,
            "required_total": len(required_fields),
            "missing_required_fields": missing_required,
            "missing_optional_fields": missing_optional,
            "is_profile_complete": len(missing_required) == 0
        }