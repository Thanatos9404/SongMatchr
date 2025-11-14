"""Tests for heuristic scorer."""

import pytest
from app.services.heuristic_scorer import HeuristicScorer


class TestHeuristicScorer:
    """Test heuristic scorer functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.scorer = HeuristicScorer()
    
    def test_scorer_initialization(self):
        """Test scorer initializes correctly."""
        assert self.scorer is not None
        assert self.scorer.weights is not None
        assert self.scorer.thresholds is not None
    
    def test_score_track_basic(self):
        """Test basic track scoring."""
        track = {
            "spotify_track_id": "test_track_123",
            "track_name": "Test Track",
            "artist_name": "Test Artist",
            "audio_features": {
                "valence": 0.8,
                "energy": 0.7,
                "danceability": 0.6,
                "tempo": 120,
            }
        }
        
        image_features = {
            "mood": "happy",
            "energy_score": 0.7,
            "objects": ["people", "party"],
            "colors": [{"name": "yellow", "percentage": 40}],
        }
        
        user_context = {
            "user_tracks": [],
            "region": "US",
        }
        
        trending_scores = {}
        
        result = self.scorer.score_track(track, image_features, user_context, trending_scores)
        
        assert "score" in result
        assert "scores_breakdown" in result
        assert "explanation" in result
        assert isinstance(result["score"], float)
        assert result["score"] >= 0
    
    def test_audio_feature_match_happy_mood(self):
        """Test audio feature matching for happy mood."""
        audio_features = {
            "valence": 0.9,  # High valence for happy
            "energy": 0.8,
            "danceability": 0.7,
            "tempo": 140,
        }
        
        image_features = {
            "mood": "happy",
            "energy_score": 0.8,
        }
        
        match_score = self.scorer._calculate_audio_match(audio_features, image_features)
        
        # Should have high match for happy mood with high valence
        assert match_score > 0.5
    
    def test_audio_feature_match_sad_mood(self):
        """Test audio feature matching for sad mood."""
        audio_features = {
            "valence": 0.2,  # Low valence for sad
            "energy": 0.3,
            "danceability": 0.2,
            "tempo": 80,
        }
        
        image_features = {
            "mood": "sad",
            "energy_score": 0.2,
        }
        
        match_score = self.scorer._calculate_audio_match(audio_features, image_features)
        
        # Should have high match for sad mood with low valence
        assert match_score > 0.5
    
    def test_user_affinity_calculation(self):
        """Test user affinity calculation."""
        track_id = "track_123"
        
        # User has this track as top track
        user_tracks = [
            {
                "spotify_track_id": "track_123",
                "source": "top_tracks"
            }
        ]
        
        affinity = self.scorer._calculate_user_affinity(track_id, user_tracks)
        
        assert affinity > 0.8  # High affinity for top track
    
    def test_score_weights_sum(self):
        """Test that scorer weights sum reasonably."""
        weights = self.scorer.weights
        total = sum(weights.values())
        
        # Weights should sum to approximately 1.0
        assert abs(total - 1.0) < 0.1
