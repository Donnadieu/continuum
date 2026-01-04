"""Pytest configuration and fixtures."""

import asyncio
from typing import AsyncGenerator, Generator
from uuid import uuid4

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from continuum.config import Settings
from continuum.db.models.base import Base
from continuum.main import app


# Test settings override
@pytest.fixture
def settings() -> Settings:
    """Override settings for testing."""
    return Settings(
        app_env="test",
        debug=True,
        database_url="postgresql+asyncpg://postgres:postgres@localhost:5432/continuum_test",
        supabase_url="https://test.supabase.co",
        supabase_anon_key="test-anon-key",
        supabase_service_role_key="test-service-role-key",
        google_client_id="test-client-id",
        google_client_secret="test-client-secret",
        openai_api_key="test-openai-key",
        encryption_key="test-encryption-key-that-is-32-bytes!",
    )


# Event loop for async tests
@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Create an event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Test database session
@pytest_asyncio.fixture
async def db_session(settings: Settings) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    engine = create_async_engine(settings.database_url, echo=True)

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Create session
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session

    # Drop all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


# Test client
@pytest.fixture
def client() -> TestClient:
    """Create a test client for the FastAPI app."""
    return TestClient(app)


# Test user ID
@pytest.fixture
def test_user_id() -> str:
    """Generate a test user ID."""
    return str(uuid4())
