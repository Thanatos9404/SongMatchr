"""User management API endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from datetime import datetime
import structlog

from app.core.dependencies import get_db, get_current_user
from app.db.models import User

logger = structlog.get_logger()
router = APIRouter()


class UserProfile(BaseModel):
    """User profile response."""
    id: int
    email: Optional[str]
    region: Optional[str]
    language: Optional[str]
    created_at: datetime
    
    # OAuth status
    spotify_linked: bool
    spotify_user_id: Optional[str]
    spotify_linked_at: Optional[datetime]
    
    instagram_linked: bool
    instagram_user_id: Optional[str]
    instagram_linked_at: Optional[datetime]


class UpdateProfileRequest(BaseModel):
    """Update profile request."""
    region: Optional[str] = None
    language: Optional[str] = None


@router.get("/me", response_model=UserProfile)
async def get_current_user_profile(
    user: User = Depends(get_current_user),
):
    """Get current user's profile.
    
    Args:
        user: Current authenticated user
        
    Returns:
        User profile
    """
    return UserProfile(
        id=user.id,
        email=user.email,
        region=user.region,
        language=user.language,
        created_at=user.created_at,
        spotify_linked=user.spotify_user_id is not None,
        spotify_user_id=user.spotify_user_id,
        spotify_linked_at=user.spotify_linked_at,
        instagram_linked=user.instagram_user_id is not None,
        instagram_user_id=user.instagram_user_id,
        instagram_linked_at=user.instagram_linked_at,
    )


@router.patch("/me", response_model=UserProfile)
async def update_profile(
    update_data: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update current user's profile.
    
    Args:
        update_data: Update data
        user: Current user
        db: Database session
        
    Returns:
        Updated user profile
    """
    if update_data.region is not None:
        user.region = update_data.region
    if update_data.language is not None:
        user.language = update_data.language
    
    await db.commit()
    await db.refresh(user)
    
    logger.info("profile_updated", user_id=user.id)
    
    return UserProfile(
        id=user.id,
        email=user.email,
        region=user.region,
        language=user.language,
        created_at=user.created_at,
        spotify_linked=user.spotify_user_id is not None,
        spotify_user_id=user.spotify_user_id,
        spotify_linked_at=user.spotify_linked_at,
        instagram_linked=user.instagram_user_id is not None,
        instagram_user_id=user.instagram_user_id,
        instagram_linked_at=user.instagram_linked_at,
    )


@router.delete("/me")
async def delete_user_account(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete current user's account and all associated data.
    
    Args:
        user: Current user
        db: Database session
        
    Returns:
        Success message
    """
    user_id = user.id
    
    # Delete user (cascade will delete all related data)
    await db.delete(user)
    await db.commit()
    
    logger.info("user_deleted", user_id=user_id)
    
    return {"message": "Account and all associated data deleted successfully"}
