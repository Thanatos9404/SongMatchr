"""Tests for image analysis service."""

import pytest
from unittest.mock import Mock, patch
from app.services.image_analysis import ImageAnalysisService


class TestImageAnalysisService:
    """Test image analysis functionality."""
    
    @pytest.mark.asyncio
    async def test_service_initialization(self):
        """Test service initializes with CLIP model."""
        with patch('app.services.image_analysis.CLIPModel') as mock_model, \
             patch('app.services.image_analysis.CLIPProcessor') as mock_processor:
            
            service = ImageAnalysisService()
            assert service is not None
    
    def test_rgb_to_color_name(self):
        """Test RGB to color name conversion."""
        import numpy as np
        
        with patch('app.services.image_analysis.CLIPModel'), \
             patch('app.services.image_analysis.CLIPProcessor'):
            
            service = ImageAnalysisService()
            
            # Test primary colors
            assert service._rgb_to_color_name(np.array([255, 0, 0])) == "red"
            assert service._rgb_to_color_name(np.array([0, 255, 0])) == "green"
            assert service._rgb_to_color_name(np.array([0, 0, 255])) == "blue"
            assert service._rgb_to_color_name(np.array([255, 255, 255])) == "white"
            assert service._rgb_to_color_name(np.array([0, 0, 0])) == "black"
    
    def test_calculate_energy_score(self):
        """Test energy score calculation."""
        from PIL import Image
        import numpy as np
        
        with patch('app.services.image_analysis.CLIPModel'), \
             patch('app.services.image_analysis.CLIPProcessor'):
            
            service = ImageAnalysisService()
            
            # Create a mock image
            img_array = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
            img = Image.fromarray(img_array, 'RGB')
            
            colors = [
                {"name": "red", "rgb": [200, 50, 50], "percentage": 40},
                {"name": "yellow", "rgb": [200, 200, 50], "percentage": 30},
            ]
            
            mood_scores = {
                "happy": 0.7,
                "energetic": 0.6,
                "calm": 0.2,
            }
            
            energy = service._calculate_energy_score(img, colors, mood_scores)
            
            assert 0.0 <= energy <= 1.0
            # Should be relatively high for happy/energetic mood
            assert energy > 0.4
