"""Pytest configuration and fixtures."""

import pytest
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.db.session import Base
from app.db.models import User


# Event loop fixture
@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Test database fixture
@pytest.fixture(scope="function")
async def test_db():
    """Create test database."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    yield async_session
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# Test user fixture
@pytest.fixture
async def test_user(test_db):
    """Create test user."""
    async with test_db() as session:
        user = User(
            email="test@example.com",
            spotify_user_id="test_spotify_123",
            region="US",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user
