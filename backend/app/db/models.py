"""SQLAlchemy database models."""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Float, Boolean, Text, JSON, ForeignKey, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


class User(Base):
    """User model storing account information and OAuth tokens."""
    
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Spotify OAuth
    spotify_user_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True, index=True)
    spotify_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Encrypted
    spotify_refresh_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Encrypted
    spotify_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    spotify_linked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Instagram OAuth
    instagram_user_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True, index=True)
    instagram_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Encrypted
    instagram_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    instagram_linked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # User preferences
    region: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, default="en")
    
    # Relationships
    images: Mapped[list["Image"]] = relationship("Image", back_populates="user", cascade="all, delete-orphan")
    recommendations: Mapped[list["Recommendation"]] = relationship("Recommendation", back_populates="user", cascade="all, delete-orphan")
    feedbacks: Mapped[list["Feedback"]] = relationship("Feedback", back_populates="user", cascade="all, delete-orphan")
    user_tracks: Mapped[list["UserTrack"]] = relationship("UserTrack", back_populates="user", cascade="all, delete-orphan")


class Image(Base):
    """Image model storing uploaded photos and analysis results."""
    
    __tablename__ = "images"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True)
    
    # File metadata
    filename: Mapped[str] = mapped_column(String(255))
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    file_path: Mapped[str] = mapped_column(String(500))
    file_size: Mapped[int] = mapped_column(Integer)
    mime_type: Mapped[str] = mapped_column(String(50))
    
    # Analysis results (from CLIP and image processing)
    mood: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    objects: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # List of detected objects
    colors: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Dominant colors
    energy_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0-1
    image_embeddings: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # CLIP embeddings
    analysis_metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Additional metadata
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="images")
    recommendations: Mapped[list["Recommendation"]] = relationship("Recommendation", back_populates="image", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_images_user_created", "user_id", "created_at"),
    )


class Recommendation(Base):
    """Recommendation model storing suggested tracks for images."""
    
    __tablename__ = "recommendations"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True)
    image_id: Mapped[int] = mapped_column(Integer, ForeignKey("images.id"), index=True)
    
    # Track information
    spotify_track_id: Mapped[str] = mapped_column(String(100), index=True)
    track_name: Mapped[str] = mapped_column(String(255))
    artist_name: Mapped[str] = mapped_column(String(255))
    album_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    preview_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    spotify_url: Mapped[str] = mapped_column(String(500))
    
    # Ranking information
    rank: Mapped[int] = mapped_column(Integer)  # 1-5
    score: Mapped[float] = mapped_column(Float)
    model_type: Mapped[str] = mapped_column(String(20))  # 'ml' or 'heuristic'
    
    # Explanation
    explanation: Mapped[str] = mapped_column(Text)  # Human-readable explanation
    source_signals: Mapped[dict] = mapped_column(JSON)  # Contributing signals
    feature_contributions: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Feature importance
    
    # Audio features
    audio_features: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="recommendations")
    image: Mapped["Image"] = relationship("Image", back_populates="recommendations")
    feedback: Mapped[Optional["Feedback"]] = relationship("Feedback", back_populates="recommendation", uselist=False)
    
    __table_args__ = (
        Index("idx_user_image", "user_id", "image_id"),
        Index("idx_track_created", "spotify_track_id", "created_at"),
    )


class Feedback(Base):
    """Feedback model storing user reactions to recommendations."""
    
    __tablename__ = "feedbacks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True)
    recommendation_id: Mapped[int] = mapped_column(Integer, ForeignKey("recommendations.id"), unique=True, index=True)
    
    # Feedback
    is_positive: Mapped[bool] = mapped_column(Boolean)  # True = thumbs up, False = thumbs down
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Context (for training)
    context_features: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="feedbacks")
    recommendation: Mapped["Recommendation"] = relationship("Recommendation", back_populates="feedback")
    
    __table_args__ = (
        Index("idx_feedbacks_user_created", "user_id", "created_at"),
    )


class UserTrack(Base):
    """UserTrack model storing user's listening history and preferences."""
    
    __tablename__ = "user_tracks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True)
    
    # Track information
    spotify_track_id: Mapped[str] = mapped_column(String(100), index=True)
    track_name: Mapped[str] = mapped_column(String(255))
    artist_name: Mapped[str] = mapped_column(String(255))
    album_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    # Source
    source: Mapped[str] = mapped_column(String(50))  # 'top_tracks', 'recent', 'playlist', 'liked'
    source_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # Playlist ID if applicable
    
    # Audio features
    audio_features: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    # Metrics
    play_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    affinity_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # User's affinity to this track
    
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_updated: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="user_tracks")
    
    __table_args__ = (
        Index("idx_user_track", "user_id", "spotify_track_id"),
        Index("idx_user_source", "user_id", "source"),
    )


class TrendingTrack(Base):
    """TrendingTrack model storing trending songs from various sources."""
    
    __tablename__ = "trending_tracks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    
    # Track information
    spotify_track_id: Mapped[str] = mapped_column(String(100), index=True)
    track_name: Mapped[str] = mapped_column(String(255))
    artist_name: Mapped[str] = mapped_column(String(255))
    album_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    # Trending metadata
    region: Mapped[str] = mapped_column(String(10), index=True)  # 'global', 'US', 'GB', etc.
    rank: Mapped[int] = mapped_column(Integer)
    trend_score: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(50))  # 'spotify_charts', 'manual', etc.
    
    # Audio features
    audio_features: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    valid_from: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    valid_until: Mapped[datetime] = mapped_column(DateTime, index=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index("idx_region_valid", "region", "valid_from", "valid_until"),
        Index("idx_track_region", "spotify_track_id", "region"),
    )


class TrainingData(Base):
    """TrainingData model storing labeled examples for ML model training."""
    
    __tablename__ = "training_data"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    
    # Image context
    image_features: Mapped[dict] = mapped_column(JSON)  # Image features (mood, embeddings, etc.)
    
    # Track context
    track_features: Mapped[dict] = mapped_column(JSON)  # Track audio features
    spotify_track_id: Mapped[str] = mapped_column(String(100), index=True)
    
    # User context (optional, can be null for synthetic data)
    user_features: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    # Label
    label: Mapped[float] = mapped_column(Float)  # Relevance score (0-1 or ranking label)
    label_source: Mapped[str] = mapped_column(String(50))  # 'heuristic', 'feedback', 'synthetic'
    
    # Metadata
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    split: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # 'train', 'val', 'test'
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    
    __table_args__ = (
        Index("idx_label_source", "label_source", "split"),
    )
