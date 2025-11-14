"""Instagram API service for data ingestion."""

from typing import List, Dict, Any
import httpx
import structlog
import re

from app.core.security import encryption_manager
from app.db.models import User

logger = structlog.get_logger()


class InstagramService:
    """Service for interacting with Instagram Basic Display API."""
    
    def __init__(self, user: User):
        """Initialize Instagram service for a user.
        
        Args:
            user: User with Instagram OAuth token
        """
        self.user = user
        self.access_token = None
        
        if user.instagram_access_token:
            try:
                self.access_token = encryption_manager.decrypt(user.instagram_access_token)
            except Exception as e:
                logger.error("failed_to_decrypt_instagram_token", user_id=user.id, error=str(e))
    
    async def get_user_media(self, limit: int = 25) -> List[Dict[str, Any]]:
        """Get user's media posts.
        
        Note: Instagram Basic Display API only provides basic media info.
        Song data in Reels/Stories is NOT available via API.
        
        Args:
            limit: Max results
            
        Returns:
            List of media posts
        """
        if not self.access_token:
            raise ValueError("No Instagram access token available")
        
        media_list = []
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://graph.instagram.com/me/media",
                    params={
                        "fields": "id,caption,media_type,media_url,thumbnail_url,timestamp,permalink",
                        "access_token": self.access_token,
                        "limit": limit,
                    },
                )
                response.raise_for_status()
                data = response.json()
            
            for item in data.get("data", []):
                media_list.append({
                    "id": item["id"],
                    "caption": item.get("caption", ""),
                    "media_type": item.get("media_type"),
                    "media_url": item.get("media_url"),
                    "thumbnail_url": item.get("thumbnail_url"),
                    "timestamp": item.get("timestamp"),
                    "permalink": item.get("permalink"),
                })
            
            logger.info("fetched_instagram_media", user_id=self.user.id, count=len(media_list))
            return media_list
            
        except Exception as e:
            logger.error("instagram_media_fetch_failed", user_id=self.user.id, error=str(e))
            raise
    
    def extract_song_mentions_from_caption(self, caption: str) -> List[Dict[str, str]]:
        """Extract potential song mentions from caption using heuristics.
        
        This is a fallback since Instagram API doesn't provide song metadata.
        
        Args:
            caption: Instagram post caption
            
        Returns:
            List of potential song mentions
        """
        songs = []
        
        # Common patterns for song mentions
        patterns = [
            r'(?:song|track|music):\s*["""]?([^"""]+)["""]?',
            r'🎵\s*([^\n🎵]+)',
            r'♫\s*([^\n♫]+)',
            r'listening to\s+["""]?([^"""]+)["""]?',
            r'now playing\s+["""]?([^"""]+)["""]?',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, caption, re.IGNORECASE)
            for match in matches:
                song_info = match.strip()
                if len(song_info) > 3 and len(song_info) < 100:
                    # Try to parse "Track - Artist" format
                    if " - " in song_info:
                        parts = song_info.split(" - ", 1)
                        songs.append({
                            "track": parts[0].strip(),
                            "artist": parts[1].strip(),
                            "source": "caption_heuristic",
                        })
                    else:
                        songs.append({
                            "track": song_info,
                            "artist": None,
                            "source": "caption_heuristic",
                        })
        
        # Extract hashtags that might be songs
        hashtag_pattern = r'#([a-zA-Z0-9_]+)'
        hashtags = re.findall(hashtag_pattern, caption)
        
        # Common music-related hashtags to filter
        music_keywords = ['nowplaying', 'music', 'song', 'track', 'listening']
        for hashtag in hashtags:
            if any(keyword in hashtag.lower() for keyword in music_keywords):
                continue
            # If hashtag looks like it could be a song/artist name (not too short)
            if len(hashtag) > 3:
                songs.append({
                    "track": hashtag.replace('_', ' '),
                    "artist": None,
                    "source": "hashtag_heuristic",
                })
        
        logger.debug("extracted_song_mentions", caption_length=len(caption), songs_found=len(songs))
        return songs
    
    async def ingest_user_data(self) -> Dict[str, Any]:
        """Ingest user data from Instagram.
        
        Returns:
            Statistics and extracted data
        """
        try:
            media = await self.get_user_media(limit=25)
            
            # Extract song mentions from captions
            song_mentions = []
            for item in media:
                caption = item.get("caption", "")
                if caption:
                    mentions = self.extract_song_mentions_from_caption(caption)
                    for mention in mentions:
                        mention["post_id"] = item["id"]
                        mention["post_timestamp"] = item.get("timestamp")
                        song_mentions.append(mention)
            
            stats = {
                "media_count": len(media),
                "song_mentions": len(song_mentions),
                "note": "Instagram API does not provide song data from Reels/Stories",
            }
            
            logger.info("instagram_data_ingested", user_id=self.user.id, stats=stats)
            
            return {
                "media": media,
                "song_mentions": song_mentions,
                "stats": stats,
            }
            
        except Exception as e:
            logger.error("instagram_ingestion_failed", user_id=self.user.id, error=str(e))
            raise
