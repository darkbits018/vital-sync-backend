"""
Authentication service for user registration and profile management
"""
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
import logging
from datetime import datetime

from app.models.user import User, MacroTargets
from app.utils.firebase_auth import FirebaseAuth
from app.utils.calculations import MacroCalculator
from app.services.user_service import UserService

logger = logging.getLogger(__name__)


class AuthService:
    """Service for handling authentication and user registration"""
    
    def __init__(self, db: Session):
        self.db = db
        self.user_service = UserService(db)
        self.macro_calculator = MacroCalculator()
    
    async def register_user(self, firebase_token: str, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Register a new user with Firebase token validation
        
        Args:
            firebase_token: Firebase ID token
            user_data: User profile data
            
        Returns:
            Dictionary containing user and macro targets
            
        Raises:
            ValueError: If user already exists or validation fails
        """
        # Verify Firebase token
        token_data = FirebaseAuth.verify_token(firebase_token)
        firebase_uid = token_data.get("uid")
        firebase_email = token_data.get("email")
        
        if not firebase_uid:
            raise ValueError("Invalid Firebase token: missing UID")
        
        # Check if user already exists
        existing_user = await self.user_service.get_user_by_firebase_uid(firebase_uid)
        if existing_user:
            raise ValueError("User already registered")
        
        # Check if email already exists
        if firebase_email:
            existing_email_user = await self.user_service.get_user_by_email(firebase_email)
            if existing_email_user:
                raise ValueError("Email already registered")
        
        # Create user
        user_create_data = {
            "firebase_uid": firebase_uid,
            "email": firebase_email or user_data.get("email"),
            **user_data
        }
        
        user = await self.user_service.create_user(user_create_data)
        
        # Calculate and create macro targets
        macro_targets = await self._create_macro_targets(user)
        
        logger.info(f"New user registered: {user.id} ({user.email})")
        
        return {
            "user": user,
            "macro_targets": macro_targets
        }
    
    async def get_or_create_user(self, firebase_token: str) -> Dict[str, Any]:
        """
        Get existing user or create if first time login
        
        Args:
            firebase_token: Firebase ID token
            
        Returns:
            Dictionary containing user and macro targets
        """
        # Verify Firebase token
        token_data = FirebaseAuth.verify_token(firebase_token)
        firebase_uid = token_data.get("uid")
        firebase_email = token_data.get("email")
        
        if not firebase_uid:
            raise ValueError("Invalid Firebase token: missing UID")
        
        # Try to get existing user
        user = await self.user_service.get_user_by_firebase_uid(firebase_uid)
        
        if user:
            # Update last login time
            user.updated_at = datetime.utcnow()
            self.db.commit()
            
            # Get macro targets
            macro_targets = await self.user_service.get_user_macro_targets(user.id)
            
            return {
                "user": user,
                "macro_targets": macro_targets,
                "is_new_user": False
            }
        
        # User doesn't exist - this means they need to complete registration
        return {
            "firebase_uid": firebase_uid,
            "email": firebase_email,
            "is_new_user": True,
            "requires_registration": True
        }
    
    async def update_user_profile(self, user_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update user profile and recalculate macro targets if needed
        
        Args:
            user_id: User ID
            update_data: Updated profile data
            
        Returns:
            Dictionary containing updated user and macro targets
        """
        user = await self.user_service.update_user(user_id, update_data)
        
        # Check if macro-affecting fields were updated
        macro_fields = {"height", "weight", "age", "gender", "goal", "activity_level"}
        if any(field in update_data for field in macro_fields):
            # Recalculate macro targets
            macro_targets = await self._update_macro_targets(user)
            logger.info(f"Macro targets recalculated for user: {user_id}")
        else:
            macro_targets = await self.user_service.get_user_macro_targets(user.id)
        
        return {
            "user": user,
            "macro_targets": macro_targets
        }
    
    async def delete_user_account(self, user_id: str, firebase_uid: str) -> bool:
        """
        Delete user account from both database and Firebase
        
        Args:
            user_id: User ID
            firebase_uid: Firebase UID
            
        Returns:
            True if successful
        """
        try:
            # Delete from database (cascades to related records)
            success = await self.user_service.delete_user(user_id)
            
            if success:
                # Delete from Firebase
                FirebaseAuth.delete_user(firebase_uid)
                logger.info(f"User account deleted: {user_id}")
                return True
            
            return False
        except Exception as e:
            logger.error(f"Error deleting user account: {str(e)}")
            return False
    
    async def revoke_user_sessions(self, firebase_uid: str) -> bool:
        """
        Revoke all user sessions by revoking Firebase refresh tokens
        
        Args:
            firebase_uid: Firebase UID
            
        Returns:
            True if successful
        """
        return FirebaseAuth.revoke_refresh_tokens(firebase_uid)
    
    async def _create_macro_targets(self, user: User) -> MacroTargets:
        """
        Calculate and create macro targets for user
        
        Args:
            user: User model instance
            
        Returns:
            MacroTargets model instance
        """
        # Calculate macros
        bmr = self.macro_calculator.calculate_bmr(user)
        tdee = self.macro_calculator.calculate_tdee(bmr, user.activity_level)
        macros = self.macro_calculator.calculate_goal_macros(tdee, user.goal)
        
        # Create macro targets
        macro_targets = MacroTargets(
            user_id=user.id,
            calories=int(macros["calories"]),
            protein=int(macros["protein"]),
            carbs=int(macros["carbs"]),
            fat=int(macros["fat"]),
            fiber=int(macros.get("fiber", 25)),
            sugar=int(macros.get("sugar", 50))
        )
        
        self.db.add(macro_targets)
        self.db.commit()
        self.db.refresh(macro_targets)
        
        return macro_targets
    
    async def _update_macro_targets(self, user: User) -> MacroTargets:
        """
        Recalculate and update macro targets for user
        
        Args:
            user: User model instance
            
        Returns:
            Updated MacroTargets model instance
        """
        # Get existing macro targets
        macro_targets = await self.user_service.get_user_macro_targets(user.id)
        
        if not macro_targets:
            # Create new if doesn't exist
            return await self._create_macro_targets(user)
        
        # Calculate new macros
        bmr = self.macro_calculator.calculate_bmr(user)
        tdee = self.macro_calculator.calculate_tdee(bmr, user.activity_level)
        macros = self.macro_calculator.calculate_goal_macros(tdee, user.goal)
        
        # Update existing targets
        macro_targets.calories = int(macros["calories"])
        macro_targets.protein = int(macros["protein"])
        macro_targets.carbs = int(macros["carbs"])
        macro_targets.fat = int(macros["fat"])
        macro_targets.fiber = int(macros.get("fiber", 25))
        macro_targets.sugar = int(macros.get("sugar", 50))
        macro_targets.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(macro_targets)
        
        return macro_targets