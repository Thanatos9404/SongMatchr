"""Image analysis service using CLIP and computer vision."""

import torch
from PIL import Image
import numpy as np
from typing import Dict, Any, List
import structlog
from transformers import CLIPProcessor, CLIPModel
from collections import Counter

from app.core.config import settings

logger = structlog.get_logger()


class ImageAnalysisService:
    """Service for analyzing images using CLIP and CV techniques."""
    
    def __init__(self):
        """Initialize CLIP model and processor."""
        self.model = None
        self.processor = None
        self._load_model()
    
    def _load_model(self):
        """Load CLIP model."""
        try:
            logger.info("loading_clip_model", model_name=settings.CLIP_MODEL_NAME)
            self.model = CLIPModel.from_pretrained(settings.CLIP_MODEL_NAME)
            self.processor = CLIPProcessor.from_pretrained(settings.CLIP_MODEL_NAME)
            self.model.eval()
            logger.info("clip_model_loaded")
        except Exception as e:
            logger.error("clip_model_load_failed", error=str(e))
            raise
    
    async def analyze_image(self, image_path: str) -> Dict[str, Any]:
        """Analyze an image and extract features.
        
        Args:
            image_path: Path to image file
            
        Returns:
            Dictionary with analysis results:
                - mood: Detected mood (e.g., 'happy', 'sad', 'energetic')
                - objects: List of detected objects/concepts
                - colors: Dominant colors
                - energy_score: Energy level (0-1)
                - embeddings: CLIP image embeddings
                - metadata: Additional metadata
        """
        try:
            # Load image
            image = Image.open(image_path).convert("RGB")
            
            # Extract mood using CLIP
            mood, mood_scores = await self._extract_mood(image)
            
            # Extract objects/concepts
            objects = await self._extract_objects(image)
            
            # Extract dominant colors
            colors = self._extract_colors(image)
            
            # Calculate energy score from colors and composition
            energy_score = self._calculate_energy_score(image, colors, mood_scores)
            
            # Get image embeddings
            embeddings = await self._get_embeddings(image)
            
            result = {
                "mood": mood,
                "objects": objects,
                "colors": colors,
                "energy_score": energy_score,
                "embeddings": embeddings.tolist() if isinstance(embeddings, np.ndarray) else embeddings,
                "metadata": {
                    "mood_scores": mood_scores,
                    "size": image.size,
                },
            }
            
            logger.info(
                "image_analyzed",
                image_path=image_path,
                mood=mood,
                energy=energy_score,
                num_objects=len(objects)
            )
            
            return result
            
        except Exception as e:
            logger.error("image_analysis_error", image_path=image_path, error=str(e))
            raise
    
    async def _extract_mood(self, image: Image.Image) -> tuple[str, Dict[str, float]]:
        """Extract mood from image using CLIP zero-shot classification.
        
        Args:
            image: PIL Image
            
        Returns:
            Tuple of (mood, scores)
        """
        mood_labels = [
            "happy cheerful joyful",
            "sad melancholic somber",
            "energetic dynamic vibrant",
            "calm peaceful serene",
            "romantic loving intimate",
            "intense dramatic powerful",
            "chill relaxed laid-back",
        ]
        
        inputs = self.processor(
            text=mood_labels,
            images=image,
            return_tensors="pt",
            padding=True
        )
        
        with torch.no_grad():
            outputs = self.model(**inputs)
            logits_per_image = outputs.logits_per_image
            probs = logits_per_image.softmax(dim=1).squeeze().numpy()
        
        mood_scores = {
            "happy": float(probs[0]),
            "sad": float(probs[1]),
            "energetic": float(probs[2]),
            "calm": float(probs[3]),
            "romantic": float(probs[4]),
            "intense": float(probs[5]),
            "chill": float(probs[6]),
        }
        
        # Get dominant mood
        dominant_mood = max(mood_scores, key=mood_scores.get)
        
        return dominant_mood, mood_scores
    
    async def _extract_objects(self, image: Image.Image) -> List[str]:
        """Extract objects/concepts from image using CLIP.
        
        Args:
            image: PIL Image
            
        Returns:
            List of detected concepts
        """
        concept_labels = [
            "people person human",
            "nature landscape outdoor",
            "urban city building",
            "beach ocean water",
            "mountain sky sunset",
            "food dining restaurant",
            "party celebration event",
            "sports activity fitness",
            "music concert performance",
            "art creative design",
            "animals pets wildlife",
            "night evening darkness",
            "bright sunny daylight",
            "indoor interior room",
        ]
        
        inputs = self.processor(
            text=concept_labels,
            images=image,
            return_tensors="pt",
            padding=True
        )
        
        with torch.no_grad():
            outputs = self.model(**inputs)
            logits_per_image = outputs.logits_per_image
            probs = logits_per_image.softmax(dim=1).squeeze().numpy()
        
        # Get concepts above threshold
        threshold = 0.15
        concepts = []
        concept_names = [
            "people", "nature", "urban", "beach", "mountain",
            "food", "party", "sports", "music", "art",
            "animals", "night", "bright", "indoor"
        ]
        
        for i, prob in enumerate(probs):
            if prob > threshold:
                concepts.append(concept_names[i])
        
        return concepts[:5]  # Top 5 concepts
    
    def _extract_colors(self, image: Image.Image) -> List[Dict[str, Any]]:
        """Extract dominant colors from image.
        
        Args:
            image: PIL Image
            
        Returns:
            List of dominant colors with RGB values and percentages
        """
        # Resize for faster processing
        img_small = image.resize((150, 150))
        pixels = np.array(img_small).reshape(-1, 3)
        
        # Quantize colors
        from sklearn.cluster import KMeans
        n_colors = 5
        kmeans = KMeans(n_clusters=n_colors, random_state=42, n_init=10)
        kmeans.fit(pixels)
        
        # Get color counts
        labels = kmeans.labels_
        label_counts = Counter(labels)
        total_pixels = len(labels)
        
        colors = []
        for i in range(n_colors):
            rgb = kmeans.cluster_centers_[i].astype(int)
            percentage = (label_counts[i] / total_pixels) * 100
            
            # Convert to color name approximation
            color_name = self._rgb_to_color_name(rgb)
            
            colors.append({
                "name": color_name,
                "rgb": rgb.tolist(),
                "percentage": round(percentage, 2),
            })
        
        # Sort by percentage
        colors.sort(key=lambda x: x["percentage"], reverse=True)
        
        return colors
    
    def _rgb_to_color_name(self, rgb: np.ndarray) -> str:
        """Convert RGB to approximate color name.
        
        Args:
            rgb: RGB array
            
        Returns:
            Color name
        """
        r, g, b = rgb
        
        # Simple heuristic color naming
        if r > 200 and g > 200 and b > 200:
            return "white"
        elif r < 50 and g < 50 and b < 50:
            return "black"
        elif r < 100 and g < 100 and b < 100:
            return "gray"
        elif r > g and r > b:
            if g > 100:
                return "orange" if g > b else "red"
            return "red"
        elif g > r and g > b:
            return "green"
        elif b > r and b > g:
            return "blue"
        elif r > 150 and g > 150:
            return "yellow"
        elif r > 150 and b > 150:
            return "purple"
        elif b > 150 and g > 150:
            return "cyan"
        else:
            return "brown"
    
    def _calculate_energy_score(
        self,
        image: Image.Image,
        colors: List[Dict[str, Any]],
        mood_scores: Dict[str, float]
    ) -> float:
        """Calculate energy score based on colors and mood.
        
        Args:
            image: PIL Image
            colors: Dominant colors
            mood_scores: Mood classification scores
            
        Returns:
            Energy score (0-1)
        """
        # Energy from mood
        mood_energy = (
            mood_scores.get("energetic", 0) * 1.0 +
            mood_scores.get("intense", 0) * 0.9 +
            mood_scores.get("happy", 0) * 0.7 +
            mood_scores.get("chill", 0) * 0.3 +
            mood_scores.get("calm", 0) * 0.2 +
            mood_scores.get("sad", 0) * 0.1
        )
        
        # Energy from colors (bright colors = higher energy)
        color_energy = 0
        for color in colors[:3]:  # Top 3 colors
            rgb = color["rgb"]
            brightness = sum(rgb) / (3 * 255)  # Normalized brightness
            saturation = (max(rgb) - min(rgb)) / 255  # Normalized saturation
            weight = color["percentage"] / 100
            
            color_energy += (brightness * 0.5 + saturation * 0.5) * weight
        
        # Combine
        energy_score = (mood_energy * 0.6 + color_energy * 0.4)
        
        return min(max(energy_score, 0.0), 1.0)
    
    async def _get_embeddings(self, image: Image.Image) -> np.ndarray:
        """Get CLIP image embeddings.
        
        Args:
            image: PIL Image
            
        Returns:
            Image embeddings
        """
        inputs = self.processor(images=image, return_tensors="pt")
        
        with torch.no_grad():
            image_features = self.model.get_image_features(**inputs)
            embeddings = image_features.squeeze().numpy()
        
        return embeddings
