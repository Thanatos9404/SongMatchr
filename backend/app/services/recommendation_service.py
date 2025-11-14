"""Main recommendation service orchestrating all components."""

from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import structlog

from app.core.config import settings
from app.db.models import User, Image, UserTrack, TrendingTrack
from app.services.spotify_service import SpotifyService
from app.services.heuristic_scorer import HeuristicScorer
from app.services.trending_service import TrendingService

logger = structlog.get_logger()


class RecommendationService:
    """Service for generating song recommendations."""
    
    def __init__(self, db: AsyncSession):
        """Initialize recommendation service.
        
        Args:
            db: Database session
        """
        self.db = db
        self.heuristic_scorer = HeuristicScorer()
        self.trending_service = TrendingService()
    
    async def generate_recommendations(
        self,
        user: User,
        image: Image,
    ) -> List[Dict[str, Any]]:
        """Generate top-K song recommendations for an image.
        
        Args:
            user: User requesting recommendations
            image: Image to analyze
            
        Returns:
            List of top-K recommendations
        """
        logger.info("starting_recommendation_generation", user_id=user.id, image_id=image.id)
        
        # 1. Gather user context
        user_context = await self._gather_user_context(user)
        
        # 2. Get candidate pool
        candidates = await self._get_candidate_pool(user, user_context)
        
        if not candidates:
            logger.warning("no_candidates_found", user_id=user.id)
            return []
        
        # 3. Extract image features
        image_features = self._extract_image_features(image)
        
        # 4. Get trending scores
        trending_scores = await self._get_trending_scores()
        
        # 5. Score all candidates
        scored_candidates = []
        for candidate in candidates:
            try:
                # Get audio features if not already present
                if not candidate.get("audio_features") and user.spotify_access_token:
                    spotify_service = SpotifyService(user)
                    audio_features = await spotify_service.get_audio_features(
                        self.db,
                        [candidate["spotify_track_id"]]
                    )
                    candidate["audio_features"] = audio_features.get(candidate["spotify_track_id"], {})
                
                # Try ML ranking first if enabled
                if settings.USE_ML_RANKING:
                    try:
                        from app.ml.inference import ModelInference
                        model_inference = ModelInference()
                        
                        score_result = model_inference.score_track(
                            candidate,
                            image_features,
                            user_context,
                        )
                        
                        scored_candidates.append({
                            **candidate,
                            "score": score_result["score"],
                            "model_type": "ml",
                            "explanation": score_result["explanation"],
                            "source_signals": score_result["source_signals"],
                            "feature_contributions": score_result.get("feature_contributions"),
                        })
                        continue
                        
                    except Exception as e:
                        logger.warning("ml_scoring_failed", error=str(e))
                        if not settings.FALLBACK_TO_HEURISTIC:
                            continue
                
                # Use heuristic scoring
                score_result = self.heuristic_scorer.score_track(
                    candidate,
                    image_features,
                    user_context,
                    trending_scores,
                )
                
                scored_candidates.append({
                    **candidate,
                    "score": score_result["score"],
                    "model_type": "heuristic",
                    "explanation": score_result["explanation"],
                    "source_signals": score_result["scores_breakdown"],
                })
                
            except Exception as e:
                logger.error("candidate_scoring_failed", candidate_id=candidate.get("spotify_track_id"), error=str(e))
                continue
        
        # 6. Rank and select top-K
        scored_candidates.sort(key=lambda x: x["score"], reverse=True)
        top_k = scored_candidates[:settings.TOP_K_RECOMMENDATIONS]
        
        logger.info(
            "recommendations_generated",
            user_id=user.id,
            image_id=image.id,
            candidates_scored=len(scored_candidates),
            top_k=len(top_k),
            model_type=top_k[0]["model_type"] if top_k else "none"
        )
        
        return top_k
    
    async def _gather_user_context(self, user: User) -> Dict[str, Any]:
        """Gather user context for recommendations.
        
        Args:
            user: User
            
        Returns:
            User context dictionary
        """
        context = {
            "user_id": user.id,
            "region": user.region,
            "language": user.language,
            "user_tracks": [],
            "has_spotify": user.spotify_user_id is not None,
            "has_instagram": user.instagram_user_id is not None,
        }
        
        # Get user's tracks
        if user.spotify_user_id:
            try:
                # Try to ingest fresh data if needed
                spotify_service = SpotifyService(user)
                
                # Check if we have recent data
                result = await self.db.execute(
                    select(UserTrack)
                    .where(UserTrack.user_id == user.id)
                    .limit(1)
                )
                existing_tracks = result.scalar_one_or_none()
                
                # Ingest data if no tracks or old data
                if not existing_tracks:
                    logger.info("ingesting_spotify_data", user_id=user.id)
                    await spotify_service.ingest_user_data(self.db)
                
            except Exception as e:
                logger.warning("spotify_data_ingestion_failed", user_id=user.id, error=str(e))
        
        # Load user tracks from DB
        result = await self.db.execute(
            select(UserTrack).where(UserTrack.user_id == user.id)
        )
        user_tracks = result.scalars().all()
        
        context["user_tracks"] = [
            {
                "spotify_track_id": track.spotify_track_id,
                "track_name": track.track_name,
                "artist_name": track.artist_name,
                "source": track.source,
                "audio_features": track.audio_features,
                "affinity_score": track.affinity_score,
            }
            for track in user_tracks
        ]
        
        logger.info("user_context_gathered", user_id=user.id, track_count=len(context["user_tracks"]))
        return context
    
    async def _get_candidate_pool(
        self,
        user: User,
        user_context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Generate candidate pool of tracks to rank.
        
        Args:
            user: User
            user_context: User context
            
        Returns:
            List of candidate tracks
        """
        candidates = []
        seen_ids = set()
        
        # 1. Add user's top tracks (with some diversity)
        user_tracks = user_context.get("user_tracks", [])[:30]
        for track in user_tracks:
            if track["spotify_track_id"] not in seen_ids:
                candidates.append({
                    "spotify_track_id": track["spotify_track_id"],
                    "track_name": track["track_name"],
                    "artist_name": track["artist_name"],
                    "album_name": None,
                    "preview_url": None,
                    "spotify_url": f"https://open.spotify.com/track/{track['spotify_track_id']}",
                    "audio_features": track.get("audio_features"),
                    "source": "user_library",
                })
                seen_ids.add(track["spotify_track_id"])
        
        # 2. Add trending tracks
        trending_tracks = await self.trending_service.get_trending_tracks(
            region=user_context.get("region", "global")
        )
        
        for track in trending_tracks[:50]:
            if track["spotify_track_id"] not in seen_ids:
                candidates.append({
                    **track,
                    "spotify_url": f"https://open.spotify.com/track/{track['spotify_track_id']}",
                    "source": "trending",
                })
                seen_ids.add(track["spotify_track_id"])
        
        # 3. Add tracks from database (popular recommendations)
        result = await self.db.execute(
            select(TrendingTrack)
            .where(TrendingTrack.region == user_context.get("region", "global"))
            .limit(30)
        )
        db_trending = result.scalars().all()
        
        for track in db_trending:
            if track.spotify_track_id not in seen_ids:
                candidates.append({
                    "spotify_track_id": track.spotify_track_id,
                    "track_name": track.track_name,
                    "artist_name": track.artist_name,
                    "album_name": track.album_name,
                    "preview_url": None,
                    "spotify_url": f"https://open.spotify.com/track/{track.spotify_track_id}",
                    "audio_features": track.audio_features,
                    "source": "db_trending",
                })
                seen_ids.add(track.spotify_track_id)
        
        logger.info("candidate_pool_generated", user_id=user.id, candidate_count=len(candidates))
        
        return candidates[:settings.CANDIDATE_POOL_SIZE]
    
    def _extract_image_features(self, image: Image) -> Dict[str, Any]:
        """Extract features from image for recommendation.
        
        Args:
            image: Image record
            
        Returns:
            Feature dictionary
        """
        return {
            "mood": image.mood,
            "objects": image.objects.get("objects", []) if image.objects else [],
            "colors": image.colors.get("colors", []) if image.colors else [],
            "energy_score": image.energy_score,
            "embeddings": image.image_embeddings,
        }
    
    async def _get_trending_scores(self) -> Dict[str, float]:
        """Get trending scores for tracks.
        
        Returns:
            Dictionary mapping track ID to trend score
        """
        result = await self.db.execute(
            select(TrendingTrack)
        )
        trending_tracks = result.scalars().all()
        
        scores = {}
        for track in trending_tracks:
            scores[track.spotify_track_id] = track.trend_score
        
        return scores
