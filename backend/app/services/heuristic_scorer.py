"""Heuristic scoring for song recommendations."""

import json
from typing import Dict, Any, List
from datetime import datetime, timedelta
import structlog

logger = structlog.get_logger()


class HeuristicScorer:
    """Heuristic-based recommendation scorer.
    
    This serves as both a fallback when ML model is unavailable
    and as a way to generate bootstrap training labels.
    """
    
    def __init__(self, weights_path: str = None):
        """Initialize heuristic scorer.
        
        Args:
            weights_path: Optional path to weights.json file
        """
        self.logger = structlog.get_logger()
        self.config = self._load_config(weights_path)
        self.weights = self.config["weights"]
        self.thresholds = self.config["thresholds"]
        self.audio_mappings = self.config["audio_feature_mappings"]
        self.color_mappings = self.config["color_mood_mappings"]
    
    def _load_config(self, weights_path: str = None) -> Dict[str, Any]:
        """Load configuration from JSON file.
        
        Args:
            weights_path: Path to weights.json file
            
        Returns:
            Configuration dictionary
        """
        # Try different paths
        if weights_path is None:
            import os
            possible_paths = [
                "config/weights.json",
                "../config/weights.json",
                "../../config/weights.json",
                os.path.join(os.path.dirname(__file__), "../../../config/weights.json"),
            ]
        else:
            possible_paths = [weights_path]
        
        for path in possible_paths:
            try:
                with open(path, 'r') as f:
                    config = json.load(f)
                logger.info("weights_config_loaded", path=path)
                return config
            except FileNotFoundError:
                continue
            except Exception as e:
                logger.error("weights_config_load_error", path=path, error=str(e))
                continue
        
        # If no config file found, use defaults
        logger.warning("weights_config_not_found_using_defaults")
        # Return default weights
        return {
                "weights": {
                    "user_affinity_weight": 0.30,
                    "audio_feature_match_weight": 0.25,
                    "trend_score_weight": 0.20,
                    "region_match_weight": 0.10,
                    "recency_weight": 0.10,
                    "novelty_penalty_weight": 0.05,
                },
                "thresholds": {
                    "min_user_affinity": 0.0,
                    "min_audio_match": 0.0,
                    "min_trend_score": 0.0,
                    "max_track_age_days": 730,
                    "novelty_boost_threshold": 0.3,
                },
                "audio_feature_mappings": {},
                "color_mood_mappings": {},
            }
    
    def score_track(
        self,
        track: Dict[str, Any],
        image_features: Dict[str, Any],
        user_context: Dict[str, Any],
        trending_scores: Dict[str, float],
    ) -> Dict[str, Any]:
        """Score a candidate track.
        
        Args:
            track: Track information with audio features
            image_features: Image analysis results
            user_context: User preferences and history
            trending_scores: Trending scores by track ID
            
        Returns:
            Dictionary with score and explanation
        """
        scores = {}
        explanations = []
        
        # 1. User affinity score
        user_affinity = self._calculate_user_affinity(
            track["spotify_track_id"],
            user_context.get("user_tracks", [])
        )
        scores["user_affinity"] = user_affinity
        if user_affinity > 0.5:
            explanations.append(f"in your top tracks")
        elif user_affinity > 0.3:
            explanations.append(f"by an artist you listen to")
        
        # 2. Audio feature match score
        audio_match = self._calculate_audio_match(
            track.get("audio_features", {}),
            image_features
        )
        scores["audio_match"] = audio_match
        if audio_match > 0.6:
            explanations.append(f"matches the {image_features.get('mood', 'mood')} vibe")
        
        # 3. Trend score
        trend_score = trending_scores.get(track["spotify_track_id"], 0.0)
        scores["trend_score"] = trend_score
        if trend_score > 0.5:
            explanations.append("trending now")
        
        # 4. Region match score
        region_match = self._calculate_region_match(
            track,
            user_context.get("region")
        )
        scores["region_match"] = region_match
        
        # 5. Recency score
        recency = self._calculate_recency_score(track)
        scores["recency"] = recency
        if recency > 0.7:
            explanations.append("fresh release")
        
        # 6. Novelty penalty (prefer some discovery)
        novelty_penalty = self._calculate_novelty_penalty(user_affinity)
        scores["novelty_penalty"] = novelty_penalty
        
        # Calculate weighted final score
        final_score = (
            self.weights["user_affinity_weight"] * user_affinity +
            self.weights["audio_feature_match_weight"] * audio_match +
            self.weights["trend_score_weight"] * trend_score +
            self.weights["region_match_weight"] * region_match +
            self.weights["recency_weight"] * recency -
            self.weights["novelty_penalty_weight"] * novelty_penalty
        )
        
        # Generate explanation
        explanation = self._generate_explanation(
            track,
            image_features,
            scores,
            explanations
        )
        
        return {
            "score": final_score,
            "scores_breakdown": scores,
            "explanation": explanation,
            "source_signals": list(scores.keys()),
        }
    
    def _calculate_user_affinity(
        self,
        track_id: str,
        user_tracks: List[Dict[str, Any]]
    ) -> float:
        """Calculate user's affinity to a track.
        
        Args:
            track_id: Spotify track ID
            user_tracks: User's track history
            
        Returns:
            Affinity score (0-1)
        """
        # Check if track is in user's library
        for user_track in user_tracks:
            if user_track["spotify_track_id"] == track_id:
                # Higher score for top tracks
                if user_track.get("source") == "top_tracks":
                    return 0.9
                elif user_track.get("source") == "recent":
                    return 0.7
                elif user_track.get("source") == "playlist":
                    return 0.6
                return 0.5
        
        return 0.0
    
    def _calculate_audio_match(
        self,
        audio_features: Dict[str, Any],
        image_features: Dict[str, Any]
    ) -> float:
        """Calculate how well audio features match image features.
        
        Args:
            audio_features: Spotify audio features
            image_features: Image analysis results
            
        Returns:
            Match score (0-1)
        """
        if not audio_features:
            return 0.5  # Neutral if no audio features
        
        mood = image_features.get("mood", "happy")
        energy_score = image_features.get("energy_score", 0.5)
        
        # Get expected ranges for this mood
        mood_mapping = self.audio_mappings.get(mood, {})
        
        if not mood_mapping:
            # Fallback to energy-based matching
            return self._match_by_energy(audio_features, energy_score)
        
        # Calculate match for each feature
        matches = []
        
        # Valence match
        valence = audio_features.get("valence", 0.5)
        valence_range = mood_mapping.get("valence", [0, 1])
        valence_match = 1.0 if valence_range[0] <= valence <= valence_range[1] else 0.0
        matches.append(valence_match)
        
        # Energy match
        energy = audio_features.get("energy", 0.5)
        energy_range = mood_mapping.get("energy", [0, 1])
        energy_match = 1.0 if energy_range[0] <= energy <= energy_range[1] else 0.0
        matches.append(energy_match * 1.2)  # Weight energy more
        
        # Danceability match
        danceability = audio_features.get("danceability", 0.5)
        dance_range = mood_mapping.get("danceability", [0, 1])
        dance_match = 1.0 if dance_range[0] <= danceability <= dance_range[1] else 0.0
        matches.append(dance_match)
        
        # Tempo match
        tempo = audio_features.get("tempo", 120)
        tempo_range = mood_mapping.get("tempo", [60, 180])
        tempo_match = 1.0 if tempo_range[0] <= tempo <= tempo_range[1] else 0.0
        matches.append(tempo_match)
        
        # Average match
        return min(sum(matches) / len(matches), 1.0)
    
    def _match_by_energy(
        self,
        audio_features: Dict[str, Any],
        image_energy: float
    ) -> float:
        """Fallback matching based on energy.
        
        Args:
            audio_features: Audio features
            image_energy: Image energy score
            
        Returns:
            Match score
        """
        track_energy = audio_features.get("energy", 0.5)
        energy_diff = abs(track_energy - image_energy)
        
        # Convert difference to similarity (0 diff = 1.0 match)
        return max(1.0 - energy_diff, 0.0)
    
    def _calculate_region_match(
        self,
        track: Dict[str, Any],
        user_region: str
    ) -> float:
        """Calculate region match score.
        
        Args:
            track: Track info
            user_region: User's region code
            
        Returns:
            Region match score (0-1)
        """
        # This would be enhanced with actual regional data
        # For now, return neutral
        return 0.5
    
    def _calculate_recency_score(self, track: Dict[str, Any]) -> float:
        """Calculate recency score based on release date.
        
        Args:
            track: Track info
            
        Returns:
            Recency score (0-1)
        """
        # Would need release date from track
        # For now, return neutral
        return 0.5
    
    def _calculate_novelty_penalty(self, user_affinity: float) -> float:
        """Calculate novelty penalty to encourage discovery.
        
        Args:
            user_affinity: User's affinity to track
            
        Returns:
            Penalty score (0-1)
        """
        # Penalize very familiar tracks slightly to encourage discovery
        if user_affinity > 0.8:
            return 0.3
        elif user_affinity > 0.6:
            return 0.1
        return 0.0
    
    def _generate_explanation(
        self,
        track: Dict[str, Any],
        image_features: Dict[str, Any],
        scores: Dict[str, float],
        key_points: List[str]
    ) -> str:
        """Generate human-readable explanation.
        
        Args:
            track: Track info
            image_features: Image features
            scores: Score breakdown
            key_points: Key explanation points
            
        Returns:
            Explanation string
        """
        if not key_points:
            # Generic explanation
            mood = image_features.get("mood", "vibe")
            return f"This track complements your photo's {mood} mood and your music taste."
        
        # Combine key points into explanation
        explanation_parts = key_points[:2]  # Top 2 reasons
        
        if len(explanation_parts) == 1:
            return f"Perfect match because it's {explanation_parts[0]}."
        elif len(explanation_parts) == 2:
            return f"Great choice because it's {explanation_parts[0]} and {explanation_parts[1]}."
        else:
            return "A well-rounded match for your photo and taste."
