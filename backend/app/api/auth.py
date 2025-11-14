"""Authentication API endpoints for OAuth flows."""

from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
import httpx
import structlog

from app.core.config import settings
from app.core.security import create_access_token, encryption_manager
from app.core.dependencies import get_db, get_current_user
from app.db.models import User

logger = structlog.get_logger()
router = APIRouter()


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    user_id: int
    spotify_linked: bool
    instagram_linked: bool


class AuthURLResponse(BaseModel):
    """OAuth authorization URL response."""
    auth_url: str


@router.get("/spotify", response_model=AuthURLResponse)
async def spotify_auth_init():
    """Initialize Spotify OAuth flow.
    
    Returns:
        Authorization URL for user to visit
    """
    if not settings.SPOTIFY_CLIENT_ID:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Spotify OAuth not configured"
        )
    
    scopes = settings.SPOTIFY_SCOPES
    auth_url = (
        f"https://accounts.spotify.com/authorize?"
        f"response_type=code&"
        f"client_id={settings.SPOTIFY_CLIENT_ID}&"
        f"scope={scopes}&"
        f"redirect_uri={settings.SPOTIFY_REDIRECT_URI}"
    )
    
    logger.info("spotify_auth_initiated")
    return AuthURLResponse(auth_url=auth_url)


@router.get("/spotify/callback")
async def spotify_callback(
    code: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Handle Spotify OAuth callback.
    
    Args:
        code: Authorization code from Spotify
        db: Database session
        
    Returns:
        Redirect to frontend with token
    """
    if not code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing code")
    
    # Exchange code for tokens
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                "https://accounts.spotify.com/api/token",
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.SPOTIFY_REDIRECT_URI,
                    "client_id": settings.SPOTIFY_CLIENT_ID,
                    "client_secret": settings.SPOTIFY_CLIENT_SECRET,
                },
            )
            response.raise_for_status()
            token_data = response.json()
        except Exception as e:
            logger.error("spotify_token_exchange_failed", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to exchange code for token"
            )
    
    access_token = token_data["access_token"]
    refresh_token = token_data.get("refresh_token")
    expires_in = token_data.get("expires_in", 3600)
    
    # Get Spotify user profile
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                "https://api.spotify.com/v1/me",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            response.raise_for_status()
            profile = response.json()
        except Exception as e:
            logger.error("spotify_profile_fetch_failed", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to fetch Spotify profile"
            )
    
    spotify_user_id = profile["id"]
    email = profile.get("email")
    region = profile.get("country")
    
    # Find or create user
    result = await db.execute(
        select(User).where(User.spotify_user_id == spotify_user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        user = User(
            spotify_user_id=spotify_user_id,
            email=email,
            region=region,
        )
        db.add(user)
    
    # Update tokens (encrypt sensitive data)
    user.spotify_access_token = encryption_manager.encrypt(access_token)
    if refresh_token:
        user.spotify_refresh_token = encryption_manager.encrypt(refresh_token)
    user.spotify_token_expires_at = datetime.utcnow() + timedelta(seconds=expires_in)
    user.spotify_linked_at = datetime.utcnow()
    user.region = region or user.region
    user.email = email or user.email
    
    await db.commit()
    await db.refresh(user)
    
    logger.info("spotify_linked", user_id=user.id, spotify_user_id=spotify_user_id)
    
    # Create JWT token
    jwt_token = create_access_token({"sub": str(user.id)})
    
    # Redirect to frontend with token
    redirect_url = f"{settings.FRONTEND_URL}/auth/callback?token={jwt_token}"
    return RedirectResponse(url=redirect_url)


@router.get("/instagram", response_model=AuthURLResponse)
async def instagram_auth_init():
    """Initialize Instagram OAuth flow.
    
    Returns:
        Authorization URL for user to visit
    """
    if not settings.INSTAGRAM_APP_ID:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instagram OAuth not configured"
        )
    
    scopes = settings.INSTAGRAM_SCOPES
    auth_url = (
        f"https://api.instagram.com/oauth/authorize?"
        f"client_id={settings.INSTAGRAM_APP_ID}&"
        f"redirect_uri={settings.INSTAGRAM_REDIRECT_URI}&"
        f"scope={scopes}&"
        f"response_type=code"
    )
    
    logger.info("instagram_auth_initiated")
    return AuthURLResponse(auth_url=auth_url)


@router.get("/instagram/callback")
async def instagram_callback(
    code: str = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Handle Instagram OAuth callback.
    
    Args:
        code: Authorization code from Instagram
        db: Database session
        user: Current authenticated user
        
    Returns:
        Redirect to frontend
    """
    if not code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing code")
    
    # Exchange code for token
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                "https://api.instagram.com/oauth/access_token",
                data={
                    "client_id": settings.INSTAGRAM_APP_ID,
                    "client_secret": settings.INSTAGRAM_APP_SECRET,
                    "grant_type": "authorization_code",
                    "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
                    "code": code,
                },
            )
            response.raise_for_status()
            token_data = response.json()
        except Exception as e:
            logger.error("instagram_token_exchange_failed", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to exchange code for token"
            )
    
    access_token = token_data["access_token"]
    instagram_user_id = str(token_data["user_id"])
    
    # Update user
    user.instagram_access_token = encryption_manager.encrypt(access_token)
    user.instagram_user_id = instagram_user_id
    user.instagram_linked_at = datetime.utcnow()
    
    await db.commit()
    
    logger.info("instagram_linked", user_id=user.id, instagram_user_id=instagram_user_id)
    
    # Redirect to frontend
    redirect_url = f"{settings.FRONTEND_URL}/settings?instagram_linked=true"
    return RedirectResponse(url=redirect_url)


@router.post("/spotify/revoke")
async def revoke_spotify(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Revoke Spotify OAuth connection.
    
    Args:
        user: Current user
        db: Database session
        
    Returns:
        Success message
    """
    user.spotify_access_token = None
    user.spotify_refresh_token = None
    user.spotify_token_expires_at = None
    user.spotify_user_id = None
    
    await db.commit()
    
    logger.info("spotify_revoked", user_id=user.id)
    return {"message": "Spotify connection revoked"}


@router.post("/instagram/revoke")
async def revoke_instagram(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Revoke Instagram OAuth connection.
    
    Args:
        user: Current user
        db: Database session
        
    Returns:
        Success message
    """
    user.instagram_access_token = None
    user.instagram_token_expires_at = None
    user.instagram_user_id = None
    
    await db.commit()
    
    logger.info("instagram_revoked", user_id=user.id)
    return {"message": "Instagram connection revoked"}
