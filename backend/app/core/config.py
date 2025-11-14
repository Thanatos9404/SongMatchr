"""Application configuration using Pydantic settings."""

from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
import secrets


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Application
    APP_NAME: str = "SongMatchr"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # Security
    SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    ENCRYPTION_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    ALGORITHM: str = "HS256"
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://songmatchr:songmatchr@localhost:5432/songmatchr"
    
    # CORS
    FRONTEND_URL: str = "http://localhost:5173"
    
    @property
    def CORS_ORIGINS(self) -> List[str]:
        """Get list of allowed CORS origins."""
        return [
            self.FRONTEND_URL,
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ]
    
    # Spotify OAuth
    SPOTIFY_CLIENT_ID: str = ""
    SPOTIFY_CLIENT_SECRET: str = ""
    SPOTIFY_REDIRECT_URI: str = "http://localhost:8000/api/auth/spotify/callback"
    SPOTIFY_SCOPES: str = "user-top-read user-read-recently-played playlist-read-private user-library-read"
    
    # Instagram OAuth
    INSTAGRAM_APP_ID: str = ""
    INSTAGRAM_APP_SECRET: str = ""
    INSTAGRAM_REDIRECT_URI: str = "http://localhost:8000/api/auth/instagram/callback"
    INSTAGRAM_SCOPES: str = "user_profile,user_media"
    
    # File Storage
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: List[str] = ["jpg", "jpeg", "png", "gif", "webp"]
    
    # ML Model
    MODEL_PATH: str = "./ml/models/ranker_v1.pkl"
    USE_ML_RANKING: bool = True
    FALLBACK_TO_HEURISTIC: bool = True
    CLIP_MODEL_NAME: str = "openai/clip-vit-base-patch32"
    
    # Recommendation Settings
    TOP_K_RECOMMENDATIONS: int = 5
    CANDIDATE_POOL_SIZE: int = 100
    MIN_TRACK_SCORE: float = 0.0
    
    # Trending Data
    SPOTIFY_CHARTS_URL: str = "https://charts.spotify.com/charts/view/regional-global-weekly/latest"
    TRENDS_CACHE_HOURS: int = 1
    FALLBACK_TRENDS_CSV: str = "./ml/data/fallback_trends.csv"
    
    # Caching
    REDIS_URL: Optional[str] = None
    CACHE_TTL_SECONDS: int = 3600
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    
    # Rate Limiting
    SPOTIFY_API_RATE_LIMIT: int = 180  # requests per minute
    RATE_LIMIT_WINDOW: int = 60  # seconds
    
    @field_validator("UPLOAD_DIR", mode="before")
    @classmethod
    def create_upload_dir(cls, v: str) -> str:
        """Ensure upload directory exists."""
        import os
        os.makedirs(v, exist_ok=True)
        return v


# Singleton settings instance
settings = Settings()
