"""
Authentication router for login/register endpoints
"""
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, EmailStr
from typing import Optional
from app.auth import auth_manager
from app.models import TokenResponse
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


class GoogleAuthRequest(BaseModel):
    """Google OAuth authentication request"""
    id_token: Optional[str] = None
    access_token: Optional[str] = None


class LoginRequest(BaseModel):
    """Standard login request"""
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    """User registration request"""
    email: EmailStr
    password: str


@router.post("/google", response_model=TokenResponse)
async def google_login(request: GoogleAuthRequest):
    """
    Authenticate with Google OAuth
    Accepts either id_token or access_token
    """
    try:
        return await auth_manager.google_login(
            id_token_str=request.id_token,
            access_token_str=request.access_token
        )
    except Exception as e:
        logger.error(f"Google login failed: {e}")
        raise


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """Standard email/password login"""
    try:
        return await auth_manager.login_user(request.email, request.password)
    except Exception as e:
        logger.error(f"Login failed: {e}")
        raise


@router.post("/register", response_model=TokenResponse)
async def register(request: RegisterRequest):
    """Register a new user with email/password"""
    try:
        user = await auth_manager.register_user(request.email, request.password)
        return await auth_manager.login_user(request.email, request.password)
    except Exception as e:
        logger.error(f"Registration failed: {e}")
        raise
