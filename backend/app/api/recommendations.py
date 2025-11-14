"""Recommendation API endpoints."""

from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel
from datetime import datetime
import structlog

from app.core.config import settings
from app.core.dependencies import get_db, get_current_user
from app.db.models import User, Image, Recommendation
from app.services.recommendation_service import RecommendationService

logger = structlog.get_logger()
router = APIRouter()


class TrackRecommendation(BaseModel):
    """Individual track recommendation."""
    id: int
    spotify_track_id: str
    track_name: str
    artist_name: str
    album_name: Optional[str]
    preview_url: Optional[str]
    spotify_url: str
    rank: int
    score: float
    model_type: str
    explanation: str
    source_signals: Dict[str, Any]
    feature_contributions: Optional[Dict[str, float]]


class RecommendationResponse(BaseModel):
    """Recommendation response."""
    image_id: int
    recommendations: List[TrackRecommendation]
    model_type: str
    generated_at: datetime


class SuggestRequest(BaseModel):
    """Request for song suggestions."""
    image_id: int


@router.post("/suggest", response_model=RecommendationResponse)
async def get_suggestions(
    request: SuggestRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get song suggestions for an image.
    
    Args:
        request: Request with image ID
        user: Current user
        db: Database session
        
    Returns:
        Top 5 song recommendations
    """
    # Get image
    result = await db.execute(
        select(Image).where(Image.id == request.image_id, Image.user_id == user.id)
    )
    image = result.scalar_one_or_none()
    
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found"
        )
    
    # Check if recommendations already exist
    result = await db.execute(
        select(Recommendation)
        .where(
            Recommendation.image_id == image.id,
            Recommendation.user_id == user.id
        )
        .order_by(Recommendation.rank)
    )
    existing_recs = result.scalars().all()
    
    if existing_recs:
        logger.info("returning_cached_recommendations", image_id=image.id, count=len(existing_recs))
        return RecommendationResponse(
            image_id=image.id,
            recommendations=[
                TrackRecommendation(
                    id=rec.id,
                    spotify_track_id=rec.spotify_track_id,
                    track_name=rec.track_name,
                    artist_name=rec.artist_name,
                    album_name=rec.album_name,
                    preview_url=rec.preview_url,
                    spotify_url=rec.spotify_url,
                    rank=rec.rank,
                    score=rec.score,
                    model_type=rec.model_type,
                    explanation=rec.explanation,
                    source_signals=rec.source_signals,
                    feature_contributions=rec.feature_contributions,
                )
                for rec in existing_recs
            ],
            model_type=existing_recs[0].model_type if existing_recs else "unknown",
            generated_at=existing_recs[0].created_at if existing_recs else datetime.utcnow(),
        )
    
    # Generate new recommendations
    logger.info("generating_recommendations", user_id=user.id, image_id=image.id)
    
    try:
        recommendation_service = RecommendationService(db)
        recommendations = await recommendation_service.generate_recommendations(user, image)
    except Exception as e:
        logger.error("recommendation_generation_failed", user_id=user.id, image_id=image.id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate recommendations"
        )
    
    if not recommendations:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No recommendations could be generated"
        )
    
    # Save recommendations to database
    db_recs = []
    for i, rec in enumerate(recommendations[:settings.TOP_K_RECOMMENDATIONS], 1):
        db_rec = Recommendation(
            user_id=user.id,
            image_id=image.id,
            spotify_track_id=rec["spotify_track_id"],
            track_name=rec["track_name"],
            artist_name=rec["artist_name"],
            album_name=rec.get("album_name"),
            preview_url=rec.get("preview_url"),
            spotify_url=rec["spotify_url"],
            rank=i,
            score=rec["score"],
            model_type=rec["model_type"],
            explanation=rec["explanation"],
            source_signals=rec["source_signals"],
            feature_contributions=rec.get("feature_contributions"),
            audio_features=rec.get("audio_features"),
        )
        db.add(db_rec)
        db_recs.append(db_rec)
    
    await db.commit()
    
    # Refresh to get IDs
    for db_rec in db_recs:
        await db.refresh(db_rec)
    
    logger.info(
        "recommendations_generated",
        user_id=user.id,
        image_id=image.id,
        count=len(db_recs),
        model_type=db_recs[0].model_type
    )
    
    return RecommendationResponse(
        image_id=image.id,
        recommendations=[
            TrackRecommendation(
                id=rec.id,
                spotify_track_id=rec.spotify_track_id,
                track_name=rec.track_name,
                artist_name=rec.artist_name,
                album_name=rec.album_name,
                preview_url=rec.preview_url,
                spotify_url=rec.spotify_url,
                rank=rec.rank,
                score=rec.score,
                model_type=rec.model_type,
                explanation=rec.explanation,
                source_signals=rec.source_signals,
                feature_contributions=rec.feature_contributions,
            )
            for rec in db_recs
        ],
        model_type=db_recs[0].model_type,
        generated_at=db_recs[0].created_at,
    )


@router.get("/history", response_model=List[RecommendationResponse])
async def get_recommendation_history(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=10, le=50),
    offset: int = Query(default=0, ge=0),
):
    """Get user's recommendation history.
    
    Args:
        user: Current user
        db: Database session
        limit: Max results
        offset: Results offset
        
    Returns:
        List of past recommendations
    """
    # Get unique images with recommendations
    result = await db.execute(
        select(Image)
        .join(Recommendation)
        .where(Image.user_id == user.id)
        .distinct()
        .order_by(desc(Image.created_at))
        .limit(limit)
        .offset(offset)
    )
    images = result.scalars().all()
    
    history = []
    for image in images:
        # Get recommendations for this image
        rec_result = await db.execute(
            select(Recommendation)
            .where(Recommendation.image_id == image.id)
            .order_by(Recommendation.rank)
        )
        recs = rec_result.scalars().all()
        
        if recs:
            history.append(
                RecommendationResponse(
                    image_id=image.id,
                    recommendations=[
                        TrackRecommendation(
                            id=rec.id,
                            spotify_track_id=rec.spotify_track_id,
                            track_name=rec.track_name,
                            artist_name=rec.artist_name,
                            album_name=rec.album_name,
                            preview_url=rec.preview_url,
                            spotify_url=rec.spotify_url,
                            rank=rec.rank,
                            score=rec.score,
                            model_type=rec.model_type,
                            explanation=rec.explanation,
                            source_signals=rec.source_signals,
                            feature_contributions=rec.feature_contributions,
                        )
                        for rec in recs
                    ],
                    model_type=recs[0].model_type,
                    generated_at=recs[0].created_at,
                )
            )
    
    return history
