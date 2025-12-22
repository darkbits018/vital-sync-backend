"""
FastAPI dependencies for authentication and database
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional
import logging

from app.database import get_db
from app.models.user import User
from app.utils.firebase_auth import FirebaseAuth
from app.services.user_service import UserService

logger = logging.getLogger(__name__)

# HTTP Bearer token scheme
security = HTTPBearer()


async def verify_firebase_token(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """
    Verify Firebase JWT token from Authorization header
    
    Args:
        credentials: HTTP Bearer credentials
        
    Returns:
        Decoded Firebase token data
        
    Raises:
        HTTPException: If token is invalid
    """
    token = credentials.credentials
    decoded_token = FirebaseAuth.verify_token(token)
    return decoded_token


async def get_current_user(
    token_data: dict = Depends(verify_firebase_token),
    db: Session = Depends(get_db)
) -> User:
    """
    Get current authenticated user from database
    
    Args:
        token_data: Decoded Firebase token
        db: Database session
        
    Returns:
        User model instance
        
    Raises:
        HTTPException: If user not found
    """
    firebase_uid = token_data.get("uid")
    if not firebase_uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token: missing user ID"
        )
    
    user_service = UserService(db)
    user = await user_service.get_user_by_firebase_uid(firebase_uid)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found. Please complete registration."
        )
    
    return user


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False)),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """
    Get current user if authenticated, otherwise return None
    Used for endpoints that work with or without authentication
    
    Args:
        credentials: Optional HTTP Bearer credentials
        db: Database session
        
    Returns:
        User model instance or None
    """
    if not credentials:
        return None
    
    try:
        token_data = FirebaseAuth.verify_token(credentials.credentials)
        firebase_uid = token_data.get("uid")
        
        if firebase_uid:
            user_service = UserService(db)
            return await user_service.get_user_by_firebase_uid(firebase_uid)
    except Exception as e:
        logger.warning(f"Optional auth failed: {str(e)}")
        return None
    
    return None


async def require_admin_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Require current user to be an admin
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        User model instance
        
    Raises:
        HTTPException: If user is not admin
    """
    # Note: Add admin field to User model if needed
    # For now, we can use email-based admin check
    admin_emails = ["admin@vitalsync.com"]  # Configure in settings
    
    if current_user.email not in admin_emails:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    return current_user


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    """
    Get UserService instance with database session
    
    Args:
        db: Database session
        
    Returns:
        UserService instance
    """
    return UserService(db)