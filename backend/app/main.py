"""Main FastAPI application entry point."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import structlog

from app.core.config import settings
from app.core.logging_config import configure_logging
from app.db.session import engine, init_db
from app.api import auth, users, images, recommendations, feedback, admin

# Configure structured logging
configure_logging()
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("starting_songmatchr", version="1.0.0")
    
    # Initialize database
    await init_db()
    logger.info("database_initialized")
    
    # Load ML model
    from app.ml.inference import ModelInference
    try:
        model_inference = ModelInference()
        app.state.model_inference = model_inference
        logger.info("ml_model_loaded", model_path=settings.MODEL_PATH)
    except Exception as e:
        logger.warning("ml_model_load_failed", error=str(e), fallback="heuristic_only")
        app.state.model_inference = None
    
    yield
    
    # Cleanup
    logger.info("shutting_down_songmatchr")
    await engine.dispose()


# Create FastAPI app
app = FastAPI(
    title="SongMatchr API",
    description="Photo-to-Song Suggestion Engine with ML-powered recommendations",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount uploads directory (if exists)
try:
    import os
    if os.path.exists(settings.UPLOAD_DIR):
        app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")
except Exception as e:
    logger.warning("failed_to_mount_uploads", error=str(e))

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(images.router, prefix="/api/images", tags=["Images"])
app.include_router(recommendations.router, prefix="/api/recommendations", tags=["Recommendations"])
app.include_router(feedback.router, prefix="/api/feedback", tags=["Feedback"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "SongMatchr API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    from app.db.session import async_session_maker
    
    db_status = "unknown"
    try:
        async with async_session_maker() as session:
            await session.execute("SELECT 1")
            db_status = "healthy"
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"
    
    ml_status = "loaded" if hasattr(app.state, "model_inference") and app.state.model_inference else "not_loaded"
    
    return {
        "status": "healthy" if db_status == "healthy" else "degraded",
        "database": db_status,
        "ml_model": ml_status,
        "version": "1.0.0",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_config=None,  # Use our custom logging
    )
