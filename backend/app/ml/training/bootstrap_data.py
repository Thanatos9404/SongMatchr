"""Bootstrap training data generation using heuristics and synthetic examples."""

import asyncio
import random
from typing import List, Dict, Any
import structlog
from sqlalchemy import select

from app.db.session import async_session_maker
from app.db.models import TrainingData
from app.services.heuristic_scorer import HeuristicScorer

logger = structlog.get_logger()


class BootstrapDataGenerator:
    """Generate bootstrap training data for initial model training."""
    
    def __init__(self):
        """Initialize bootstrap data generator."""
        self.heuristic_scorer = HeuristicScorer()
    
    async def generate_synthetic_data(self, num_examples: int = 1000) -> List[Dict[str, Any]]:
        """Generate synthetic training examples.
        
        Args:
            num_examples: Number of examples to generate
            
        Returns:
            List of training examples
        """
        logger.info("generating_synthetic_data", num_examples=num_examples)
        
        examples = []
        
        # Define mood-audio feature mappings for synthetic generation
        mood_configs = {
            "happy": {
                "valence": (0.6, 1.0),
                "energy": (0.5, 1.0),
                "danceability": (0.5, 1.0),
                "tempo": (100, 180),
                "energy_score": (0.6, 0.9),
            },
            "sad": {
                "valence": (0.0, 0.4),
                "energy": (0.0, 0.5),
                "danceability": (0.0, 0.5),
                "tempo": (60, 120),
                "energy_score": (0.1, 0.4),
            },
            "energetic": {
                "valence": (0.5, 1.0),
                "energy": (0.7, 1.0),
                "danceability": (0.6, 1.0),
                "tempo": (120, 200),
                "energy_score": (0.7, 1.0),
            },
            "calm": {
                "valence": (0.3, 0.7),
                "energy": (0.0, 0.4),
                "danceability": (0.0, 0.4),
                "tempo": (60, 100),
                "energy_score": (0.1, 0.4),
            },
            "romantic": {
                "valence": (0.4, 0.7),
                "energy": (0.2, 0.6),
                "danceability": (0.3, 0.7),
                "tempo": (70, 120),
                "energy_score": (0.3, 0.6),
            },
        }
        
        for i in range(num_examples):
            # Randomly select mood
            mood = random.choice(list(mood_configs.keys()))
            config = mood_configs[mood]
            
            # Generate image features
            image_features = {
                "mood": mood,
                "energy_score": random.uniform(*config["energy_score"]),
                "objects": random.sample(["people", "nature", "urban", "food", "music"], k=2),
                "colors": [{"name": "blue", "percentage": 40}],
            }
            
            # Generate matching track (positive example)
            matching_track_features = {
                "valence": random.uniform(*config["valence"]),
                "energy": random.uniform(*config["energy"]),
                "danceability": random.uniform(*config["danceability"]),
                "tempo": random.uniform(*config["tempo"]),
                "acousticness": random.uniform(0.0, 1.0),
                "instrumentalness": random.uniform(0.0, 0.5),
                "speechiness": random.uniform(0.0, 0.3),
                "liveness": random.uniform(0.0, 0.5),
            }
            
            # Positive example (matching track)
            examples.append({
                "image_features": image_features,
                "track_features": matching_track_features,
                "spotify_track_id": f"synthetic_match_{i}",
                "user_features": {"has_spotify": True, "track_count": random.randint(10, 500)},
                "label": random.uniform(0.7, 1.0),  # High relevance
                "label_source": "synthetic",
                "is_synthetic": True,
            })
            
            # Generate mismatching track (negative example)
            # Use opposite mood configuration
            opposite_moods = {
                "happy": "sad",
                "sad": "happy",
                "energetic": "calm",
                "calm": "energetic",
                "romantic": "energetic",
            }
            opposite_mood = opposite_moods.get(mood, "sad")
            opposite_config = mood_configs[opposite_mood]
            
            mismatching_track_features = {
                "valence": random.uniform(*opposite_config["valence"]),
                "energy": random.uniform(*opposite_config["energy"]),
                "danceability": random.uniform(*opposite_config["danceability"]),
                "tempo": random.uniform(*opposite_config["tempo"]),
                "acousticness": random.uniform(0.0, 1.0),
                "instrumentalness": random.uniform(0.0, 0.5),
                "speechiness": random.uniform(0.0, 0.3),
                "liveness": random.uniform(0.0, 0.5),
            }
            
            # Negative example (mismatching track)
            examples.append({
                "image_features": image_features,
                "track_features": mismatching_track_features,
                "spotify_track_id": f"synthetic_mismatch_{i}",
                "user_features": {"has_spotify": True, "track_count": random.randint(10, 500)},
                "label": random.uniform(0.0, 0.3),  # Low relevance
                "label_source": "synthetic",
                "is_synthetic": True,
            })
        
        logger.info("synthetic_data_generated", count=len(examples))
        return examples
    
    async def save_to_database(self, examples: List[Dict[str, Any]]):
        """Save training examples to database.
        
        Args:
            examples: List of training examples
        """
        async with async_session_maker() as db:
            for example in examples:
                training_data = TrainingData(
                    image_features=example["image_features"],
                    track_features=example["track_features"],
                    spotify_track_id=example["spotify_track_id"],
                    user_features=example.get("user_features"),
                    label=example["label"],
                    label_source=example["label_source"],
                    is_synthetic=example.get("is_synthetic", False),
                )
                db.add(training_data)
            
            await db.commit()
        
        logger.info("training_data_saved_to_db", count=len(examples))
    
    async def generate_and_save(self, num_examples: int = 1000):
        """Generate synthetic data and save to database.
        
        Args:
            num_examples: Number of examples to generate
        """
        examples = await self.generate_synthetic_data(num_examples)
        await self.save_to_database(examples)
        
        logger.info("bootstrap_data_generation_complete", total_examples=len(examples))


async def main():
    """Main function to run bootstrap data generation."""
    generator = BootstrapDataGenerator()
    await generator.generate_and_save(num_examples=2000)
    print("Bootstrap data generation complete!")


if __name__ == "__main__":
    asyncio.run(main())
