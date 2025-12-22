"""
Authentication API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Dict, Any
from datetime import datetime

from app.database import get_db
from app.dependencies import verify_firebase_token, get_current_user
from app.services.auth_service import AuthService
from app.schemas.user import UserCreate, UserResponse, UserUpdate, MacroTargetsResponse
from app.models.user import User

router = APIRouter()


@router.post("/register", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
async def register_user(
    user_data: UserCreate,
    firebase_token: str,
    db: Session = Depends(get_db)
):
    """
    Register a new user with Firebase authentication
    
    Args:
        user_data: User profile data
        firebase_token: Firebase ID token
        db: Database session
        
    Returns:
        User profile and macro targets
    """
    auth_service = AuthService(db)
    
    try:
        result = await auth_service.register_user(
            firebase_token=firebase_token,
            user_data=user_data.dict()
        )
        
        return {
            "message": "User registered successfully",
            "user": result["user"],
            "macro_targets": result["macro_targets"]
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )


@router.post("/login", response_model=Dict[str, Any])
async def login_user(
    token_data: Dict[str, str] = Depends(verify_firebase_token),
    db: Session = Depends(get_db)
):
    """
    Login user with Firebase token
    
    Args:
        token_data: Verified Firebase token data
        db: Database session
        
    Returns:
        User profile and login status
    """
    auth_service = AuthService(db)
    
    try:
        # Extract token from request body if needed
        firebase_token = token_data.get("token")  # Adjust based on your token passing method
        
        result = await auth_service.get_or_create_user(firebase_token)
        
        if result.get("requires_registration"):
            return {
                "message": "Registration required",
                "requires_registration": True,
                "firebase_uid": result["firebase_uid"],
                "email": result.get("email")
            }
        
        return {
            "message": "Login successful",
            "user": result["user"],
            "macro_targets": result["macro_targets"],
            "is_new_user": result.get("is_new_user", False)
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )


@router.get("/profile", response_model=Dict[str, Any])
async def get_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get current user profile and macro targets
    
    Args:
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        User profile and macro targets
    """
    auth_service = AuthService(db)
    
    try:
        # Get macro targets
        from app.services.user_service import UserService
        user_service = UserService(db)
        macro_targets = await user_service.get_user_macro_targets(current_user.id)
        
        # Get user stats
        stats = await user_service.get_user_stats(current_user.id)
        
        # Get profile completion
        completion = await user_service.get_user_profile_completion(current_user.id)
        
        return {
            "user": current_user,
            "macro_targets": macro_targets,
            "stats": stats,
            "profile_completion": completion
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch profile"
        )


@router.put("/profile", response_model=Dict[str, Any])
async def update_user_profile(
    update_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update user profile
    
    Args:
        update_data: Profile update data
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Updated user profile and macro targets
    """
    auth_service = AuthService(db)
    
    try:
        result = await auth_service.update_user_profile(
            user_id=str(current_user.id),
            update_data=update_data.dict(exclude_unset=True)
        )
        
        return {
            "message": "Profile updated successfully",
            "user": result["user"],
            "macro_targets": result["macro_targets"]
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update profile"
        )


@router.delete("/account", response_model=Dict[str, str])
async def delete_user_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete user account
    
    Args:
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Deletion confirmation
    """
    auth_service = AuthService(db)
    
    try:
        success = await auth_service.delete_user_account(
            user_id=str(current_user.id),
            firebase_uid=current_user.firebase_uid
        )
        
        if success:
            return {"message": "Account deleted successfully"}
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete account"
            )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete account"
        )


@router.post("/logout", response_model=Dict[str, str])
async def logout_user(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Logout user by revoking Firebase refresh tokens
    
    Args:
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Logout confirmation
    """
    auth_service = AuthService(db)
    
    try:
        success = await auth_service.revoke_user_sessions(current_user.firebase_uid)
        
        if success:
            return {"message": "Logged out successfully"}
        else:
            return {"message": "Logout completed (some sessions may remain active)"}
    except Exception as e:
        return {"message": "Logout completed"}


@router.post("/refresh-token", response_model=Dict[str, Any])
async def refresh_user_token(
    token_data: Dict[str, str] = Depends(verify_firebase_token),
    db: Session = Depends(get_db)
):
    """
    Refresh user session with new Firebase token
    
    Args:
        token_data: Verified Firebase token data
        db: Database session
        
    Returns:
        Updated user session info
    """
    try:
        firebase_uid = token_data.get("uid")
        
        from app.services.user_service import UserService
        user_service = UserService(db)
        user = await user_service.get_user_by_firebase_uid(firebase_uid)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Update last activity
        user.updated_at = datetime.utcnow()
        db.commit()
        
        return {
            "message": "Token refreshed successfully",
            "user_id": str(user.id),
            "email": user.email
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token refresh failed"
        )