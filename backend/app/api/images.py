"""Image upload and analysis API endpoints."""

import os
import hashlib
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel
from datetime import datetime
import structlog

from app.core.config import settings
from app.core.dependencies import get_db, get_current_user
from app.db.models import User, Image
from app.services.image_analysis import ImageAnalysisService

logger = structlog.get_logger()
router = APIRouter()


class ImageAnalysisResponse(BaseModel):
    """Image analysis response."""
    id: int
    filename: str
    content_hash: str
    file_size: int
    mood: Optional[str]
    objects: Optional[List[str]]
    colors: Optional[List[Dict[str, Any]]]
    energy_score: Optional[float]
    created_at: datetime


class ImageUploadResponse(BaseModel):
    """Image upload response."""
    image: ImageAnalysisResponse
    message: str


@router.post("/upload", response_model=ImageUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload and analyze an image.
    
    Args:
        file: Uploaded image file
        user: Current user
        db: Database session
        
    Returns:
        Image analysis results
    """
    # Validate file
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename provided"
        )
    
    file_ext = file.filename.split(".")[-1].lower()
    if file_ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type not allowed. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )
    
    # Read file content
    content = await file.read()
    
    if len(content) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Max size: {settings.MAX_UPLOAD_SIZE / (1024*1024)}MB"
        )
    
    # Calculate content hash
    content_hash = hashlib.sha256(content).hexdigest()
    
    # Check if image already exists for this user
    result = await db.execute(
        select(Image).where(
            Image.user_id == user.id,
            Image.content_hash == content_hash
        )
    )
    existing_image = result.scalar_one_or_none()
    
    if existing_image:
        logger.info("duplicate_image_uploaded", user_id=user.id, content_hash=content_hash)
        return ImageUploadResponse(
            image=ImageAnalysisResponse(
                id=existing_image.id,
                filename=existing_image.filename,
                content_hash=existing_image.content_hash,
                file_size=existing_image.file_size,
                mood=existing_image.mood,
                objects=existing_image.objects.get("objects", []) if existing_image.objects else None,
                colors=existing_image.colors.get("colors", []) if existing_image.colors else None,
                energy_score=existing_image.energy_score,
                created_at=existing_image.created_at,
            ),
            message="Image already exists (duplicate detected)"
        )
    
    # Save file
    user_upload_dir = os.path.join(settings.UPLOAD_DIR, str(user.id))
    os.makedirs(user_upload_dir, exist_ok=True)
    
    safe_filename = f"{content_hash}.{file_ext}"
    file_path = os.path.join(user_upload_dir, safe_filename)
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    logger.info("image_saved", user_id=user.id, file_path=file_path, size=len(content))
    
    # Analyze image
    try:
        analysis_service = ImageAnalysisService()
        analysis_result = await analysis_service.analyze_image(file_path)
    except Exception as e:
        logger.error("image_analysis_failed", user_id=user.id, error=str(e))
        # Clean up file
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to analyze image"
        )
    
    # Create database record
    image = Image(
        user_id=user.id,
        filename=file.filename,
        content_hash=content_hash,
        file_path=file_path,
        file_size=len(content),
        mime_type=file.content_type or f"image/{file_ext}",
        mood=analysis_result.get("mood"),
        objects={"objects": analysis_result.get("objects", [])},
        colors={"colors": analysis_result.get("colors", [])},
        energy_score=analysis_result.get("energy_score"),
        image_embeddings=analysis_result.get("embeddings"),
        analysis_metadata=analysis_result.get("metadata"),
    )
    
    db.add(image)
    await db.commit()
    await db.refresh(image)
    
    logger.info(
        "image_analyzed",
        user_id=user.id,
        image_id=image.id,
        mood=image.mood,
        energy=image.energy_score
    )
    
    return ImageUploadResponse(
        image=ImageAnalysisResponse(
            id=image.id,
            filename=image.filename,
            content_hash=image.content_hash,
            file_size=image.file_size,
            mood=image.mood,
            objects=image.objects.get("objects", []) if image.objects else None,
            colors=image.colors.get("colors", []) if image.colors else None,
            energy_score=image.energy_score,
            created_at=image.created_at,
        ),
        message="Image uploaded and analyzed successfully"
    )


@router.get("/{image_id}", response_model=ImageAnalysisResponse)
async def get_image(
    image_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get image analysis by ID.
    
    Args:
        image_id: Image ID
        user: Current user
        db: Database session
        
    Returns:
        Image analysis
    """
    result = await db.execute(
        select(Image).where(Image.id == image_id, Image.user_id == user.id)
    )
    image = result.scalar_one_or_none()
    
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found"
        )
    
    return ImageAnalysisResponse(
        id=image.id,
        filename=image.filename,
        content_hash=image.content_hash,
        file_size=image.file_size,
        mood=image.mood,
        objects=image.objects.get("objects", []) if image.objects else None,
        colors=image.colors.get("colors", []) if image.colors else None,
        energy_score=image.energy_score,
        created_at=image.created_at,
    )


@router.get("/", response_model=List[ImageAnalysisResponse])
async def list_images(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List user's uploaded images.
    
    Args:
        user: Current user
        db: Database session
        limit: Max results
        offset: Results offset
        
    Returns:
        List of images
    """
    result = await db.execute(
        select(Image)
        .where(Image.user_id == user.id)
        .order_by(desc(Image.created_at))
        .limit(limit)
        .offset(offset)
    )
    images = result.scalars().all()
    
    return [
        ImageAnalysisResponse(
            id=img.id,
            filename=img.filename,
            content_hash=img.content_hash,
            file_size=img.file_size,
            mood=img.mood,
            objects=img.objects.get("objects", []) if img.objects else None,
            colors=img.colors.get("colors", []) if img.colors else None,
            energy_score=img.energy_score,
            created_at=img.created_at,
        )
        for img in images
    ]


@router.delete("/{image_id}")
async def delete_image(
    image_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an image and associated recommendations.
    
    Args:
        image_id: Image ID
        user: Current user
        db: Database session
        
    Returns:
        Success message
    """
    result = await db.execute(
        select(Image).where(Image.id == image_id, Image.user_id == user.id)
    )
    image = result.scalar_one_or_none()
    
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found"
        )
    
    # Delete file
    if os.path.exists(image.file_path):
        os.remove(image.file_path)
    
    # Delete database record (cascade will delete recommendations)
    await db.delete(image)
    await db.commit()
    
    logger.info("image_deleted", user_id=user.id, image_id=image_id)
    
    return {"message": "Image deleted successfully"}
