"""
Authentication and authorization utilities
"""
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from fastapi import HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.config import settings
from app.models import User, TokenResponse
from app.database import db_manager
import logging
import httpx
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

logger = logging.getLogger(__name__)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT token scheme
security = HTTPBearer()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password"""
    return pwd_context.hash(password)


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify and decode a JWT token"""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError as e:
        logger.error(f"JWT verification failed: {e}")
        return None


async def get_current_user(request: Request) -> Optional[User]:
    """Get the current authenticated user.

    DEV_MODE shortcut: if no Authorization header and DEV_MODE=true, return a stub user.
    """
    if settings.DEV_MODE and (not request.headers.get("Authorization")):
        # Provide a deterministic stub user for local development / testing.
        logger.debug("DEV_MODE active: returning stub user without auth header")
        return User(id="dev-user", email="dev@example.com", preferences={})

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # If Authorization header present in non-dev or dev mode, attempt normal validation
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise credentials_exception
    try:
        scheme, _, token = auth_header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise credentials_exception
        payload = verify_token(token)
        if payload is None:
            raise credentials_exception
        user_id: str = payload.get("sub")
        if not user_id:
            raise credentials_exception
        user_data = await db_manager.get_user(user_id)
        if not user_data:
            raise credentials_exception
        return User(**user_data)
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise credentials_exception


async def authenticate_user(email: str, password: str) -> Optional[User]:
    """Authenticate a user with email and password"""
    try:
    # Lookup via local SQLite database
        user_data = await db_manager.get_user_by_email(email)
        if not user_data:
            return None
        
        if not verify_password(password, user_data.get("password_hash", "")):
            return None
        
        return User(**user_data)
    
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        return None


async def create_user_token(user: User) -> TokenResponse:
    """Create a token response for a user"""
    access_token_expires = timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.id, "email": user.email},
        expires_delta=access_token_expires
    )
    
    # Extract user info from preferences (handle both dict and UserPreferences object)
    user_name = None
    user_picture = None
    if user.preferences:
        if isinstance(user.preferences, dict):
            user_name = user.preferences.get("name")
            user_picture = user.preferences.get("picture")
        else:
            # UserPreferences object - check if attributes exist
            user_name = getattr(user.preferences, "name", None)
            user_picture = getattr(user.preferences, "picture", None)
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.JWT_EXPIRE_MINUTES * 60,
        user_id=user.id,
        user_email=user.email,
        user_name=user_name,
        user_picture=user_picture
    )


class AuthManager:
    """Authentication manager class"""
    
    @staticmethod
    async def register_user(email: str, password: str, preferences: Optional[Dict[str, Any]] = None) -> Optional[User]:
        """Register a new user"""
        try:
            # Check if user already exists
            existing_user = await db_manager.get_user_by_email(email)
            if existing_user:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="User with this email already exists"
                )
            
            # Hash password
            password_hash = get_password_hash(password)
            
            # Create user data
            user_data = {
                "email": email,
                "password_hash": password_hash,
                "preferences": preferences or {}
            }
            
            # Create user in database (SQLite)
            created_user = await db_manager.create_user(user_data)
            if not created_user:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to create user"
                )
            
            return User(**created_user)
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"User registration error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal server error during registration"
            )
    
    @staticmethod
    async def login_user(email: str, password: str) -> TokenResponse:
        """Login a user and return token"""
        user = await authenticate_user(email, password)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        return await create_user_token(user)
    
    @staticmethod
    async def refresh_token(current_user: User) -> TokenResponse:
        """Refresh user token"""
        return await create_user_token(current_user)

    @staticmethod
    async def verify_google_token(token: str, token_type: str = "id_token") -> Optional[Dict[str, Any]]:
        """Verify Google OAuth token (ID token or access token)"""
        try:
            # For both id_token and access_token, use Google's userinfo endpoint
            # This is more reliable in async context
            async with httpx.AsyncClient() as client:
                if token_type == "id_token":
                    # For ID tokens, we can decode them or verify via tokeninfo endpoint
                    response = await client.get(
                        f"https://oauth2.googleapis.com/tokeninfo?id_token={token}"
                    )
                else:  # access_token
                    # Verify access token by calling Google's userinfo endpoint
                    response = await client.get(
                        "https://www.googleapis.com/oauth2/v2/userinfo",
                        headers={"Authorization": f"Bearer {token}"}
                    )
                
                if response.status_code == 200:
                    userinfo = response.json()
                    return {
                        "email": userinfo.get("email"),
                        "name": userinfo.get("name"),
                        "picture": userinfo.get("picture"),
                        "sub": userinfo.get("sub") or userinfo.get("id")
                    }
                else:
                    logger.error(f"Failed to verify {token_type}: {response.status_code} - {response.text}")
                    return None
        except Exception as e:
            logger.error(f"Google token verification error: {e}", exc_info=True)
            return None

    @staticmethod
    async def google_login(id_token_str: Optional[str] = None, access_token_str: Optional[str] = None) -> TokenResponse:
        """Login or register user with Google OAuth"""
        try:
            # Verify the token
            google_user_info = None
            if id_token_str:
                google_user_info = await auth_manager.verify_google_token(id_token_str, "id_token")
            elif access_token_str:
                google_user_info = await auth_manager.verify_google_token(access_token_str, "access_token")
            
            if not google_user_info:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid Google token"
                )
            
            email = google_user_info.get("email")
            if not email:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email not provided by Google"
                )
            
            # Check if user exists
            existing_user = await db_manager.get_user_by_email(email)
            
            if existing_user:
                # User exists, create token
                user = User(**existing_user)
            else:
                # Create new user
                user_data = {
                    "email": email,
                    "password_hash": "",  # No password for OAuth users
                    "preferences": {
                        "name": google_user_info.get("name"),
                        "picture": google_user_info.get("picture"),
                        "google_sub": google_user_info.get("sub")
                    }
                }
                created_user = await db_manager.create_user(user_data)
                if not created_user:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Failed to create user"
                    )
                user = User(**created_user)
            
            return await create_user_token(user)
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Google login error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal server error during Google login"
            )


# Global auth manager instance
auth_manager = AuthManager()