"""
Firebase Authentication utilities
"""
import firebase_admin
from firebase_admin import auth, credentials
from fastapi import HTTPException, status
from typing import Optional, Dict
import logging

from app.config import settings

logger = logging.getLogger(__name__)


class FirebaseAuth:
    """Firebase authentication handler"""
    
    _initialized = False
    
    @classmethod
    def initialize(cls):
        """Initialize Firebase Admin SDK"""
        if not cls._initialized:
            try:
                cred = credentials.Certificate(settings.firebase_credentials_path)
                firebase_admin.initialize_app(cred)
                cls._initialized = True
                logger.info("Firebase Admin SDK initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Firebase Admin SDK: {str(e)}")
                raise
    
    @classmethod
    def verify_token(cls, token: str) -> Dict:
        """
        Verify Firebase ID token
        
        Args:
            token: Firebase ID token from client
            
        Returns:
            Decoded token containing user information
            
        Raises:
            HTTPException: If token is invalid or expired
        """
        if not cls._initialized:
            cls.initialize()
        
        try:
            # Verify the token
            decoded_token = auth.verify_id_token(token)
            return decoded_token
        except auth.InvalidIdTokenError:
            logger.warning("Invalid Firebase token provided")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token"
            )
        except auth.ExpiredIdTokenError:
            logger.warning("Expired Firebase token provided")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication token has expired"
            )
        except auth.RevokedIdTokenError:
            logger.warning("Revoked Firebase token provided")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication token has been revoked"
            )
        except Exception as e:
            logger.error(f"Error verifying Firebase token: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Failed to verify authentication token"
            )
    
    @classmethod
    def get_user_by_uid(cls, uid: str) -> Optional[Dict]:
        """
        Get Firebase user information by UID
        
        Args:
            uid: Firebase user UID
            
        Returns:
            User information from Firebase
        """
        if not cls._initialized:
            cls.initialize()
        
        try:
            user = auth.get_user(uid)
            return {
                "uid": user.uid,
                "email": user.email,
                "email_verified": user.email_verified,
                "display_name": user.display_name,
                "photo_url": user.photo_url,
                "disabled": user.disabled,
                "provider_data": [
                    {
                        "provider_id": provider.provider_id,
                        "uid": provider.uid,
                        "email": provider.email
                    }
                    for provider in user.provider_data
                ]
            }
        except auth.UserNotFoundError:
            logger.warning(f"Firebase user not found: {uid}")
            return None
        except Exception as e:
            logger.error(f"Error fetching Firebase user: {str(e)}")
            return None
    
    @classmethod
    def delete_user(cls, uid: str) -> bool:
        """
        Delete Firebase user account
        
        Args:
            uid: Firebase user UID
            
        Returns:
            True if successful, False otherwise
        """
        if not cls._initialized:
            cls.initialize()
        
        try:
            auth.delete_user(uid)
            logger.info(f"Firebase user deleted: {uid}")
            return True
        except Exception as e:
            logger.error(f"Error deleting Firebase user: {str(e)}")
            return False
    
    @classmethod
    def revoke_refresh_tokens(cls, uid: str) -> bool:
        """
        Revoke all refresh tokens for a user
        
        Args:
            uid: Firebase user UID
            
        Returns:
            True if successful, False otherwise
        """
        if not cls._initialized:
            cls.initialize()
        
        try:
            auth.revoke_refresh_tokens(uid)
            logger.info(f"Refresh tokens revoked for user: {uid}")
            return True
        except Exception as e:
            logger.error(f"Error revoking refresh tokens: {str(e)}")
            return False


# Initialize Firebase on module import
try:
    FirebaseAuth.initialize()
except Exception as e:
    logger.warning(f"Firebase initialization deferred: {str(e)}")