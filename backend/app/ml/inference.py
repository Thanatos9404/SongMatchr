"""ML model inference for ranking recommendations."""

import os
import pickle
from typing import Dict, Any, List
import numpy as np
import structlog

from app.core.config import settings

logger = structlog.get_logger()


class ModelInference:
    """ML model inference for scoring and ranking tracks."""
    
    def __init__(self, model_path: str = None):
        """Initialize model inference.
        
        Args:
            model_path: Path to saved model (defaults to settings)
        """
        self.model_path = model_path or settings.MODEL_PATH
        self.model = None
        self.feature_names = None
        self._load_model()
    
    def _load_model(self):
        """Load trained model from disk."""
        if not os.path.exists(self.model_path):
            logger.warning("model_not_found", path=self.model_path)
            raise FileNotFoundError(f"Model not found at {self.model_path}")
        
        try:
            with open(self.model_path, 'rb') as f:
                model_data = pickle.load(f)
            
            self.model = model_data.get("model")
            self.feature_names = model_data.get("feature_names", [])
            
            logger.info("model_loaded", path=self.model_path, features=len(self.feature_names))
        except Exception as e:
            logger.error("model_load_failed", path=self.model_path, error=str(e))
            raise
    
    def score_track(
        self,
        track: Dict[str, Any],
        image_features: Dict[str, Any],
        user_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Score a track using the ML model.
        
        Args:
            track: Track information with audio features
            image_features: Image analysis results
            user_context: User preferences and history
            
        Returns:
            Dictionary with score, explanation, and feature contributions
        """
        if not self.model:
            raise ValueError("Model not loaded")
        
        # Extract features
        features = self._extract_features(track, image_features, user_context)
        
        # Create feature vector
        feature_vector = self._create_feature_vector(features)
        
        # Score
        score = self.model.predict([feature_vector])[0]
        
        # Get feature importance/contribution
        feature_contributions = self._get_feature_contributions(feature_vector)
        
        # Generate explanation
        explanation = self._generate_explanation(features, feature_contributions)
        
        return {
            "score": float(score),
            "explanation": explanation,
            "source_signals": list(features.keys()),
            "feature_contributions": feature_contributions,
        }
    
    def _extract_features(
        self,
        track: Dict[str, Any],
        image_features: Dict[str, Any],
        user_context: Dict[str, Any],
    ) -> Dict[str, float]:
        """Extract features for model input.
        
        Args:
            track: Track info
            image_features: Image features
            user_context: User context
            
        Returns:
            Feature dictionary
        """
        features = {}
        
        # Audio features
        audio = track.get("audio_features", {})
        features["valence"] = audio.get("valence", 0.5)
        features["energy"] = audio.get("energy", 0.5)
        features["danceability"] = audio.get("danceability", 0.5)
        features["tempo"] = audio.get("tempo", 120) / 200.0  # Normalize
        features["acousticness"] = audio.get("acousticness", 0.5)
        features["instrumentalness"] = audio.get("instrumentalness", 0.5)
        features["speechiness"] = audio.get("speechiness", 0.5)
        features["liveness"] = audio.get("liveness", 0.5)
        
        # Image features
        features["image_energy"] = image_features.get("energy_score", 0.5)
        
        # Mood matching (one-hot or similarity)
        mood = image_features.get("mood", "happy")
        features[f"mood_{mood}"] = 1.0
        
        # User affinity
        user_tracks = user_context.get("user_tracks", [])
        track_id = track["spotify_track_id"]
        
        is_in_library = any(t["spotify_track_id"] == track_id for t in user_tracks)
        features["user_affinity"] = 1.0 if is_in_library else 0.0
        
        # Audio-image match features
        features["energy_match"] = 1.0 - abs(features["energy"] - features["image_energy"])
        
        # Valence-mood correlation
        mood_valence_map = {
            "happy": 0.8,
            "sad": 0.2,
            "energetic": 0.7,
            "calm": 0.5,
            "romantic": 0.6,
            "intense": 0.6,
            "chill": 0.6,
        }
        expected_valence = mood_valence_map.get(mood, 0.5)
        features["valence_mood_match"] = 1.0 - abs(features["valence"] - expected_valence)
        
        return features
    
    def _create_feature_vector(self, features: Dict[str, float]) -> np.ndarray:
        """Create feature vector from feature dictionary.
        
        Args:
            features: Feature dictionary
            
        Returns:
            Feature vector
        """
        # Create vector in the same order as training
        if self.feature_names:
            vector = []
            for name in self.feature_names:
                vector.append(features.get(name, 0.0))
            return np.array(vector)
        else:
            # Use features as-is
            return np.array(list(features.values()))
    
    def _get_feature_contributions(self, feature_vector: np.ndarray) -> Dict[str, float]:
        """Get feature contributions to the score.
        
        Args:
            feature_vector: Feature vector
            
        Returns:
            Feature contribution dictionary
        """
        # For LightGBM, we can get feature importance
        try:
            if hasattr(self.model, 'feature_importance'):
                importances = self.model.feature_importance(importance_type='gain')
                
                contributions = {}
                for i, name in enumerate(self.feature_names):
                    if i < len(importances):
                        contributions[name] = float(importances[i] * feature_vector[i])
                
                return contributions
        except Exception as e:
            logger.warning("feature_contribution_failed", error=str(e))
        
        # Fallback: use feature values as proxy
        if self.feature_names:
            return {name: float(val) for name, val in zip(self.feature_names, feature_vector)}
        return {}
    
    def _generate_explanation(
        self,
        features: Dict[str, float],
        contributions: Dict[str, float]
    ) -> str:
        """Generate human-readable explanation.
        
        Args:
            features: Extracted features
            contributions: Feature contributions
            
        Returns:
            Explanation string
        """
        # Find top contributing features
        if contributions:
            top_features = sorted(
                contributions.items(),
                key=lambda x: abs(x[1]),
                reverse=True
            )[:3]
        else:
            top_features = []
        
        explanations = []
        
        for feature_name, contrib in top_features:
            if "user_affinity" in feature_name and contrib > 0.5:
                explanations.append("it's in your library")
            elif "energy_match" in feature_name and contrib > 0.5:
                explanations.append("the energy matches your photo")
            elif "valence_mood_match" in feature_name and contrib > 0.5:
                explanations.append("the vibe aligns perfectly")
        
        if explanations:
            return f"Great match because {' and '.join(explanations[:2])}."
        else:
            return "This track complements your photo's mood and your taste."
