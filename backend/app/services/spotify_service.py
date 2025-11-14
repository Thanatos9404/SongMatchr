"""Spotify API service for data ingestion."""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import httpx
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.core.security import encryption_manager
from app.db.models import User, UserTrack

logger = structlog.get_logger()


class SpotifyService:
    """Service for interacting with Spotify API."""
    
    def __init__(self, user: User):
        """Initialize Spotify service for a user.
        
        Args:
            user: User with Spotify OAuth tokens
        """
        self.user = user
        self.access_token = None
        
        if user.spotify_access_token:
            try:
                self.access_token = encryption_manager.decrypt(user.spotify_access_token)
            except Exception as e:
                logger.error("failed_to_decrypt_spotify_token", user_id=user.id, error=str(e))
    
    async def _refresh_token_if_needed(self, db: AsyncSession):
        """Refresh access token if expired.
        
        Args:
            db: Database session
        """
        if not self.user.spotify_token_expires_at:
            return
        
        if datetime.utcnow() >= self.user.spotify_token_expires_at - timedelta(minutes=5):
            logger.info("refreshing_spotify_token", user_id=self.user.id)
            
            if not self.user.spotify_refresh_token:
                raise ValueError("No refresh token available")
            
            refresh_token = encryption_manager.decrypt(self.user.spotify_refresh_token)
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://accounts.spotify.com/api/token",
                    data={
                        "grant_type": "refresh_token",
                        "refresh_token": refresh_token,
                        "client_id": settings.SPOTIFY_CLIENT_ID,
                        "client_secret": settings.SPOTIFY_CLIENT_SECRET,
                    },
                )
                response.raise_for_status()
                token_data = response.json()
            
            self.access_token = token_data["access_token"]
            self.user.spotify_access_token = encryption_manager.encrypt(self.access_token)
            self.user.spotify_token_expires_at = datetime.utcnow() + timedelta(
                seconds=token_data.get("expires_in", 3600)
            )
            
            await db.commit()
            logger.info("spotify_token_refreshed", user_id=self.user.id)
    
    async def get_user_top_tracks(
        self,
        db: AsyncSession,
        time_range: str = "medium_term",
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get user's top tracks.
        
        Args:
            db: Database session
            time_range: Time range ('short_term', 'medium_term', 'long_term')
            limit: Max results
            
        Returns:
            List of top tracks
        """
        await self._refresh_token_if_needed(db)
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.spotify.com/v1/me/top/tracks",
                headers={"Authorization": f"Bearer {self.access_token}"},
                params={"time_range": time_range, "limit": limit},
            )
            response.raise_for_status()
            data = response.json()
        
        tracks = []
        for item in data.get("items", []):
            tracks.append({
                "spotify_track_id": item["id"],
                "track_name": item["name"],
                "artist_name": ", ".join([artist["name"] for artist in item["artists"]]),
                "album_name": item["album"]["name"],
                "preview_url": item.get("preview_url"),
                "spotify_url": item["external_urls"]["spotify"],
                "popularity": item.get("popularity"),
            })
        
        logger.info("fetched_top_tracks", user_id=self.user.id, count=len(tracks), time_range=time_range)
        return tracks
    
    async def get_recently_played(
        self,
        db: AsyncSession,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get user's recently played tracks.
        
        Args:
            db: Database session
            limit: Max results
            
        Returns:
            List of recently played tracks
        """
        await self._refresh_token_if_needed(db)
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.spotify.com/v1/me/player/recently-played",
                headers={"Authorization": f"Bearer {self.access_token}"},
                params={"limit": limit},
            )
            response.raise_for_status()
            data = response.json()
        
        tracks = []
        seen = set()
        for item in data.get("items", []):
            track = item["track"]
            if track["id"] not in seen:
                seen.add(track["id"])
                tracks.append({
                    "spotify_track_id": track["id"],
                    "track_name": track["name"],
                    "artist_name": ", ".join([artist["name"] for artist in track["artists"]]),
                    "album_name": track["album"]["name"],
                    "preview_url": track.get("preview_url"),
                    "spotify_url": track["external_urls"]["spotify"],
                    "played_at": item.get("played_at"),
                })
        
        logger.info("fetched_recently_played", user_id=self.user.id, count=len(tracks))
        return tracks
    
    async def get_playlist_tracks(
        self,
        db: AsyncSession,
        playlist_id: str
    ) -> List[Dict[str, Any]]:
        """Get tracks from a playlist.
        
        Args:
            db: Database session
            playlist_id: Spotify playlist ID
            
        Returns:
            List of tracks
        """
        await self._refresh_token_if_needed(db)
        
        tracks = []
        offset = 0
        limit = 100
        
        async with httpx.AsyncClient() as client:
            while True:
                response = await client.get(
                    f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks",
                    headers={"Authorization": f"Bearer {self.access_token}"},
                    params={"offset": offset, "limit": limit},
                )
                response.raise_for_status()
                data = response.json()
                
                for item in data.get("items", []):
                    if item["track"]:
                        track = item["track"]
                        tracks.append({
                            "spotify_track_id": track["id"],
                            "track_name": track["name"],
                            "artist_name": ", ".join([artist["name"] for artist in track["artists"]]),
                            "album_name": track["album"]["name"],
                            "preview_url": track.get("preview_url"),
                            "spotify_url": track["external_urls"]["spotify"],
                        })
                
                if not data.get("next"):
                    break
                offset += limit
        
        logger.info("fetched_playlist_tracks", playlist_id=playlist_id, count=len(tracks))
        return tracks
    
    async def get_user_playlists(self, db: AsyncSession) -> List[Dict[str, Any]]:
        """Get user's playlists.
        
        Args:
            db: Database session
            
        Returns:
            List of playlists
        """
        await self._refresh_token_if_needed(db)
        
        playlists = []
        offset = 0
        limit = 50
        
        async with httpx.AsyncClient() as client:
            while True:
                response = await client.get(
                    "https://api.spotify.com/v1/me/playlists",
                    headers={"Authorization": f"Bearer {self.access_token}"},
                    params={"offset": offset, "limit": limit},
                )
                response.raise_for_status()
                data = response.json()
                
                for item in data.get("items", []):
                    playlists.append({
                        "id": item["id"],
                        "name": item["name"],
                        "tracks_count": item["tracks"]["total"],
                    })
                
                if not data.get("next"):
                    break
                offset += limit
        
        logger.info("fetched_user_playlists", user_id=self.user.id, count=len(playlists))
        return playlists
    
    async def get_audio_features(
        self,
        db: AsyncSession,
        track_ids: List[str]
    ) -> Dict[str, Dict[str, Any]]:
        """Get audio features for tracks.
        
        Args:
            db: Database session
            track_ids: List of Spotify track IDs
            
        Returns:
            Dictionary mapping track ID to audio features
        """
        await self._refresh_token_if_needed(db)
        
        features = {}
        
        # Process in batches of 100 (Spotify API limit)
        batch_size = 100
        for i in range(0, len(track_ids), batch_size):
            batch = track_ids[i:i + batch_size]
            
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.spotify.com/v1/audio-features",
                    headers={"Authorization": f"Bearer {self.access_token}"},
                    params={"ids": ",".join(batch)},
                )
                response.raise_for_status()
                data = response.json()
            
            for item in data.get("audio_features", []):
                if item:
                    features[item["id"]] = {
                        "danceability": item.get("danceability"),
                        "energy": item.get("energy"),
                        "key": item.get("key"),
                        "loudness": item.get("loudness"),
                        "mode": item.get("mode"),
                        "speechiness": item.get("speechiness"),
                        "acousticness": item.get("acousticness"),
                        "instrumentalness": item.get("instrumentalness"),
                        "liveness": item.get("liveness"),
                        "valence": item.get("valence"),
                        "tempo": item.get("tempo"),
                        "duration_ms": item.get("duration_ms"),
                        "time_signature": item.get("time_signature"),
                    }
        
        logger.info("fetched_audio_features", count=len(features))
        return features
    
    async def ingest_user_data(self, db: AsyncSession) -> Dict[str, int]:
        """Ingest all user data from Spotify.
        
        Args:
            db: Database session
            
        Returns:
            Statistics on ingested data
        """
        stats = {"top_tracks": 0, "recent_tracks": 0, "playlist_tracks": 0}
        
        try:
            # Get top tracks
            top_tracks = await self.get_user_top_tracks(db, time_range="medium_term")
            await self._save_user_tracks(db, top_tracks, "top_tracks")
            stats["top_tracks"] = len(top_tracks)
            
            # Get recently played
            recent_tracks = await self.get_recently_played(db)
            await self._save_user_tracks(db, recent_tracks, "recent")
            stats["recent_tracks"] = len(recent_tracks)
            
            # Get playlists and their tracks (limit to first 5 playlists)
            playlists = await self.get_user_playlists(db)
            for playlist in playlists[:5]:
                playlist_tracks = await self.get_playlist_tracks(db, playlist["id"])
                await self._save_user_tracks(db, playlist_tracks, "playlist", playlist["id"])
                stats["playlist_tracks"] += len(playlist_tracks)
            
            # Get audio features for all tracks
            all_track_ids = list(set(
                [t["spotify_track_id"] for t in top_tracks] +
                [t["spotify_track_id"] for t in recent_tracks]
            ))
            audio_features = await self.get_audio_features(db, all_track_ids)
            
            # Update tracks with audio features
            result = await db.execute(
                select(UserTrack).where(
                    UserTrack.user_id == self.user.id,
                    UserTrack.spotify_track_id.in_(all_track_ids)
                )
            )
            user_tracks = result.scalars().all()
            for track in user_tracks:
                if track.spotify_track_id in audio_features:
                    track.audio_features = audio_features[track.spotify_track_id]
            
            await db.commit()
            
            logger.info("user_data_ingested", user_id=self.user.id, stats=stats)
            return stats
            
        except Exception as e:
            logger.error("user_data_ingestion_failed", user_id=self.user.id, error=str(e))
            raise
    
    async def _save_user_tracks(
        self,
        db: AsyncSession,
        tracks: List[Dict[str, Any]],
        source: str,
        source_id: Optional[str] = None
    ):
        """Save user tracks to database.
        
        Args:
            db: Database session
            tracks: List of tracks
            source: Source type
            source_id: Optional source ID (e.g., playlist ID)
        """
        for track_data in tracks:
            # Check if track already exists
            result = await db.execute(
                select(UserTrack).where(
                    UserTrack.user_id == self.user.id,
                    UserTrack.spotify_track_id == track_data["spotify_track_id"],
                    UserTrack.source == source
                )
            )
            existing = result.scalar_one_or_none()
            
            if existing:
                existing.last_updated = datetime.utcnow()
            else:
                user_track = UserTrack(
                    user_id=self.user.id,
                    spotify_track_id=track_data["spotify_track_id"],
                    track_name=track_data["track_name"],
                    artist_name=track_data["artist_name"],
                    album_name=track_data.get("album_name"),
                    source=source,
                    source_id=source_id,
                )
                db.add(user_track)
        
        await db.commit()
