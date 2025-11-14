"""Feedback API endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from datetime import datetime
import structlog

from app.core.dependencies import get_db, get_current_user
from app.db.models import User, Recommendation, Feedback

logger = structlog.get_logger()
router = APIRouter()


class FeedbackRequest(BaseModel):
    """Feedback submission request."""
    recommendation_id: int
    is_positive: bool
    comment: Optional[str] = None


class FeedbackResponse(BaseModel):
    """Feedback response."""
    id: int
    recommendation_id: int
    is_positive: bool
    comment: Optional[str]
    created_at: datetime


@router.post("/", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    feedback_request: FeedbackRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit feedback on a recommendation.
    
    Args:
        feedback_request: Feedback data
        user: Current user
        db: Database session
        
    Returns:
        Created feedback
    """
    # Verify recommendation belongs to user
    result = await db.execute(
        select(Recommendation).where(
            Recommendation.id == feedback_request.recommendation_id,
            Recommendation.user_id == user.id
        )
    )
    recommendation = result.scalar_one_or_none()
    
    if not recommendation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recommendation not found"
        )
    
    # Check if feedback already exists
    result = await db.execute(
        select(Feedback).where(Feedback.recommendation_id == recommendation.id)
    )
    existing_feedback = result.scalar_one_or_none()
    
    if existing_feedback:
        # Update existing feedback
        existing_feedback.is_positive = feedback_request.is_positive
        existing_feedback.comment = feedback_request.comment
        await db.commit()
        await db.refresh(existing_feedback)
        
        logger.info(
            "feedback_updated",
            user_id=user.id,
            feedback_id=existing_feedback.id,
            is_positive=feedback_request.is_positive
        )
        
        return FeedbackResponse(
            id=existing_feedback.id,
            recommendation_id=existing_feedback.recommendation_id,
            is_positive=existing_feedback.is_positive,
            comment=existing_feedback.comment,
            created_at=existing_feedback.created_at,
        )
    
    # Create context features for training
    context_features = {
        "image_mood": recommendation.image.mood if recommendation.image else None,
        "image_energy": recommendation.image.energy_score if recommendation.image else None,
        "track_score": recommendation.score,
        "rank": recommendation.rank,
        "model_type": recommendation.model_type,
        "audio_features": recommendation.audio_features,
    }
    
    # Create new feedback
    feedback = Feedback(
        user_id=user.id,
        recommendation_id=recommendation.id,
        is_positive=feedback_request.is_positive,
        comment=feedback_request.comment,
        context_features=context_features,
    )
    
    db.add(feedback)
    await db.commit()
    await db.refresh(feedback)
    
    logger.info(
        "feedback_submitted",
        user_id=user.id,
        feedback_id=feedback.id,
        recommendation_id=recommendation.id,
        is_positive=feedback_request.is_positive
    )
    
    return FeedbackResponse(
        id=feedback.id,
        recommendation_id=feedback.recommendation_id,
        is_positive=feedback.is_positive,
        comment=feedback.comment,
        created_at=feedback.created_at,
    )


@router.get("/{recommendation_id}", response_model=FeedbackResponse)
async def get_feedback(
    recommendation_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get feedback for a recommendation.
    
    Args:
        recommendation_id: Recommendation ID
        user: Current user
        db: Database session
        
    Returns:
        Feedback if exists
    """
    # Verify recommendation belongs to user
    result = await db.execute(
        select(Recommendation).where(
            Recommendation.id == recommendation_id,
            Recommendation.user_id == user.id
        )
    )
    recommendation = result.scalar_one_or_none()
    
    if not recommendation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recommendation not found"
        )
    
    # Get feedback
    result = await db.execute(
        select(Feedback).where(Feedback.recommendation_id == recommendation_id)
    )
    feedback = result.scalar_one_or_none()
    
    if not feedback:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No feedback found for this recommendation"
        )
    
    return FeedbackResponse(
        id=feedback.id,
        recommendation_id=feedback.recommendation_id,
        is_positive=feedback.is_positive,
        comment=feedback.comment,
        created_at=feedback.created_at,
    )
