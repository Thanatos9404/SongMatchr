"""Service for fetching trending music data."""

from typing import List, Dict, Any
from datetime import datetime, timedelta
import httpx
from bs4 import BeautifulSoup
import structlog
import csv
import os

from app.core.config import settings

logger = structlog.get_logger()


class TrendingService:
    """Service for fetching trending tracks from various sources."""
    
    def __init__(self):
        """Initialize trending service."""
        self.cache = {}
        self.cache_expiry = {}
    
    async def get_trending_tracks(self, region: str = "global") -> List[Dict[str, Any]]:
        """Get trending tracks for a region.
        
        Args:
            region: Region code ('global', 'US', 'GB', etc.)
            
        Returns:
            List of trending tracks
        """
        cache_key = f"trending_{region}"
        
        # Check cache
        if cache_key in self.cache:
            if datetime.utcnow() < self.cache_expiry.get(cache_key, datetime.min):
                logger.info("returning_cached_trends", region=region)
                return self.cache[cache_key]
        
        # Try to fetch from Spotify charts
        try:
            tracks = await self._fetch_spotify_charts(region)
            if tracks:
                self.cache[cache_key] = tracks
                self.cache_expiry[cache_key] = datetime.utcnow() + timedelta(
                    hours=settings.TRENDS_CACHE_HOURS
                )
                logger.info("fetched_spotify_charts", region=region, count=len(tracks))
                return tracks
        except Exception as e:
            logger.warning("spotify_charts_fetch_failed", region=region, error=str(e))
        
        # Fallback to static CSV
        try:
            tracks = self._load_fallback_trends()
            logger.info("using_fallback_trends", count=len(tracks))
            return tracks
        except Exception as e:
            logger.error("fallback_trends_load_failed", error=str(e))
            return []
    
    async def _fetch_spotify_charts(self, region: str) -> List[Dict[str, Any]]:
        """Fetch trending tracks from Spotify charts.
        
        Note: This is a polite scraper with caching. In production,
        consider using official Spotify Charts API if available.
        
        Args:
            region: Region code
            
        Returns:
            List of tracks
        """
        # Map region to Spotify chart URL
        region_map = {
            "global": "global",
            "US": "us",
            "GB": "gb",
            "CA": "ca",
            "AU": "au",
        }
        
        chart_region = region_map.get(region, "global")
        url = f"https://charts.spotify.com/charts/view/regional-{chart_region}-weekly/latest"
        
        # Use a polite user agent
        headers = {
            "User-Agent": "SongMatchr/1.0 (Educational Project; +https://github.com/songmatchr)"
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            html = response.text
        
        # Parse HTML
        soup = BeautifulSoup(html, 'html.parser')
        
        # This is a simplified parser - actual Spotify charts structure may vary
        # In production, you'd need to adapt to their actual HTML structure
        tracks = []
        
        # Try to find track entries (structure may vary)
        # This is a placeholder - actual implementation would parse real structure
        logger.warning(
            "spotify_charts_parsing_not_implemented",
            note="Using fallback data. Implement actual parser for production."
        )
        
        return []  # Return empty, will fallback to CSV
    
    def _load_fallback_trends(self) -> List[Dict[str, Any]]:
        """Load fallback trending tracks from CSV.
        
        Returns:
            List of tracks
        """
        fallback_path = settings.FALLBACK_TRENDS_CSV
        
        if not os.path.exists(fallback_path):
            logger.warning("fallback_trends_csv_not_found", path=fallback_path)
            return self._get_hardcoded_fallback()
        
        tracks = []
        with open(fallback_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                tracks.append({
                    "spotify_track_id": row.get("spotify_track_id", ""),
                    "track_name": row.get("track_name", ""),
                    "artist_name": row.get("artist_name", ""),
                    "album_name": row.get("album_name", ""),
                    "trend_score": float(row.get("trend_score", 0.5)),
                    "rank": int(row.get("rank", 999)),
                    "source": "fallback_csv",
                })
        
        return tracks
    
    def _get_hardcoded_fallback(self) -> List[Dict[str, Any]]:
        """Get hardcoded fallback tracks for demo purposes.
        
        Returns:
            List of demo tracks
        """
        # Popular tracks across various genres (example IDs - may not be current)
        return [
            {
                "spotify_track_id": "3n3Ppam7vgaVa1iaRUc9Lp",  # Example
                "track_name": "Blinding Lights",
                "artist_name": "The Weeknd",
                "album_name": "After Hours",
                "trend_score": 0.95,
                "rank": 1,
                "source": "hardcoded_fallback",
            },
            {
                "spotify_track_id": "0VjIjW4GlUZAMYd2vXMi3b",
                "track_name": "Flowers",
                "artist_name": "Miley Cyrus",
                "album_name": "Endless Summer Vacation",
                "trend_score": 0.92,
                "rank": 2,
                "source": "hardcoded_fallback",
            },
            {
                "spotify_track_id": "1BxfuPKGuaTgP7aM0Bbdwr",
                "track_name": "Cruel Summer",
                "artist_name": "Taylor Swift",
                "album_name": "Lover",
                "trend_score": 0.90,
                "rank": 3,
                "source": "hardcoded_fallback",
            },
            # Add more demo tracks...
        ]
    
    async def update_trending_db(self, db, region: str = "global"):
        """Update trending tracks in database.
        
        Args:
            db: Database session
            region: Region code
        """
        from app.db.models import TrendingTrack
        from sqlalchemy import select
        
        tracks = await self.get_trending_tracks(region)
        
        if not tracks:
            logger.warning("no_trending_tracks_to_update", region=region)
            return
        
        # Set validity period
        valid_from = datetime.utcnow()
        valid_until = valid_from + timedelta(hours=settings.TRENDS_CACHE_HOURS)
        
        for track_data in tracks:
            # Check if already exists
            result = await db.execute(
                select(TrendingTrack).where(
                    TrendingTrack.spotify_track_id == track_data["spotify_track_id"],
                    TrendingTrack.region == region,
                    TrendingTrack.valid_until >= datetime.utcnow()
                )
            )
            existing = result.scalar_one_or_none()
            
            if not existing:
                trending_track = TrendingTrack(
                    spotify_track_id=track_data["spotify_track_id"],
                    track_name=track_data["track_name"],
                    artist_name=track_data["artist_name"],
                    album_name=track_data.get("album_name"),
                    region=region,
                    rank=track_data.get("rank", 999),
                    trend_score=track_data.get("trend_score", 0.5),
                    source=track_data.get("source", "unknown"),
                    valid_from=valid_from,
                    valid_until=valid_until,
                )
                db.add(trending_track)
        
        await db.commit()
        logger.info("trending_db_updated", region=region, count=len(tracks))
