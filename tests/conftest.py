"""Pytest configuration and fixtures."""

from typing import AsyncGenerator
from uuid import uuid4

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings
from backend.db.models.base import Base
from backend.main import app
from backend.middleware.rate_limit import limiter


# Disable rate limiting for all tests
@pytest.fixture(autouse=True)
def disable_rate_limiting():
    """Disable rate limiting for all tests."""
    # Enable the limiter in disabled mode
    limiter.enabled = False
    yield
    # Re-enable after test (optional, since tests are isolated)
    limiter.enabled = True

# Test database URL - use port 5433 for Docker test container
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5433/continuum_test"


# Test settings override
@pytest.fixture
def settings() -> Settings:
    """Override settings for testing."""
    return Settings(
        app_env="test",
        debug=True,
        database_url=TEST_DATABASE_URL,
        supabase_url="https://test.supabase.co",
        supabase_anon_key="test-anon-key",
        supabase_service_role_key="test-service-role-key",
        google_client_id="test-client-id",
        google_client_secret="test-client-secret",
        openai_api_key="test-openai-key",
        encryption_key="test-encryption-key-that-is-32-bytes!",
    )


# Test database session
@pytest_asyncio.fixture
async def db_session(settings: Settings) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    engine = create_async_engine(settings.database_url, echo=False)

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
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
