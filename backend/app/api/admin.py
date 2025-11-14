"""Admin API endpoints for debugging and monitoring."""

from typing import Dict, Any, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from pydantic import BaseModel
from datetime import datetime, timedelta
import structlog

from app.core.dependencies import get_db
from app.db.models import User, Image, Recommendation, Feedback, TrendingTrack

logger = structlog.get_logger()
router = APIRouter()


class StatsResponse(BaseModel):
    """System statistics."""
    total_users: int
    total_images: int
    total_recommendations: int
    total_feedback: int
    positive_feedback_rate: float
    ml_usage_rate: float
    avg_recommendations_per_image: float


class ModelMetrics(BaseModel):
    """ML model performance metrics."""
    model_type: str
    total_recommendations: int
    positive_feedback: int
    negative_feedback: int
    acceptance_rate: float
    avg_score: float


@router.get("/stats", response_model=StatsResponse)
async def get_system_stats(
    db: AsyncSession = Depends(get_db),
):
    """Get system-wide statistics.
    
    Args:
        db: Database session
        
    Returns:
        System statistics
    """
    # Count totals
    total_users = (await db.execute(select(func.count(User.id)))).scalar() or 0
    total_images = (await db.execute(select(func.count(Image.id)))).scalar() or 0
    total_recs = (await db.execute(select(func.count(Recommendation.id)))).scalar() or 0
    total_feedback = (await db.execute(select(func.count(Feedback.id)))).scalar() or 0
    
    # Positive feedback rate
    positive_feedback = (
        await db.execute(select(func.count(Feedback.id)).where(Feedback.is_positive == True))
    ).scalar() or 0
    positive_rate = (positive_feedback / total_feedback * 100) if total_feedback > 0 else 0
    
    # ML usage rate
    ml_recs = (
        await db.execute(select(func.count(Recommendation.id)).where(Recommendation.model_type == "ml"))
    ).scalar() or 0
    ml_rate = (ml_recs / total_recs * 100) if total_recs > 0 else 0
    
    # Avg recommendations per image
    avg_recs = (total_recs / total_images) if total_images > 0 else 0
    
    return StatsResponse(
        total_users=total_users,
        total_images=total_images,
        total_recommendations=total_recs,
        total_feedback=total_feedback,
        positive_feedback_rate=round(positive_rate, 2),
        ml_usage_rate=round(ml_rate, 2),
        avg_recommendations_per_image=round(avg_recs, 2),
    )


@router.get("/metrics", response_model=List[ModelMetrics])
async def get_model_metrics(
    db: AsyncSession = Depends(get_db),
    days: int = Query(default=30, ge=1, le=365),
):
    """Get ML model performance metrics.
    
    Args:
        db: Database session
        days: Number of days to analyze
        
    Returns:
        Model performance metrics
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    
    # Get metrics by model type
    result = await db.execute(
        select(
            Recommendation.model_type,
            func.count(Recommendation.id).label("total"),
            func.avg(Recommendation.score).label("avg_score"),
        )
        .where(Recommendation.created_at >= cutoff_date)
        .group_by(Recommendation.model_type)
    )
    
    metrics = []
    for row in result:
        model_type = row.model_type
        total = row.total
        avg_score = row.avg_score or 0
        
        # Get feedback counts for this model type
        feedback_result = await db.execute(
            select(
                func.count(Feedback.id).filter(Feedback.is_positive == True).label("positive"),
                func.count(Feedback.id).filter(Feedback.is_positive == False).label("negative"),
            )
            .join(Recommendation, Recommendation.id == Feedback.recommendation_id)
            .where(
                Recommendation.model_type == model_type,
                Recommendation.created_at >= cutoff_date
            )
        )
        feedback_row = feedback_result.one_or_none()
        
        positive = feedback_row.positive if feedback_row else 0
        negative = feedback_row.negative if feedback_row else 0
        total_feedback = positive + negative
        acceptance_rate = (positive / total_feedback * 100) if total_feedback > 0 else 0
        
        metrics.append(
            ModelMetrics(
                model_type=model_type,
                total_recommendations=total,
                positive_feedback=positive,
                negative_feedback=negative,
                acceptance_rate=round(acceptance_rate, 2),
                avg_score=round(avg_score, 4),
            )
        )
    
    return metrics


@router.get("/trending")
async def get_trending_tracks(
    db: AsyncSession = Depends(get_db),
    region: str = Query(default="global"),
    limit: int = Query(default=20, le=50),
):
    """Get current trending tracks.
    
    Args:
        db: Database session
        region: Region code
        limit: Max results
        
    Returns:
        List of trending tracks
    """
    now = datetime.utcnow()
    
    result = await db.execute(
        select(TrendingTrack)
        .where(
            TrendingTrack.region == region,
            TrendingTrack.valid_from <= now,
            TrendingTrack.valid_until >= now
        )
        .order_by(TrendingTrack.rank)
        .limit(limit)
    )
    
    tracks = result.scalars().all()
    
    return [
        {
            "spotify_track_id": track.spotify_track_id,
            "track_name": track.track_name,
            "artist_name": track.artist_name,
            "rank": track.rank,
            "trend_score": track.trend_score,
            "source": track.source,
        }
        for track in tracks
    ]
