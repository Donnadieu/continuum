"""Pytest configuration and fixtures."""

from datetime import datetime, timezone
from typing import AsyncGenerator
from uuid import uuid4

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings
from backend.db.models.base import Base
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.main import app
from backend.middleware.rate_limit import limiter
from backend.workers.base import task_registry


# Test database URL - use port 5433 for Docker test container
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5433/continuum_test"


# Disable rate limiting for all tests
@pytest.fixture(autouse=True)
def disable_rate_limiting():
    """Disable rate limiting for all tests."""
    # Enable the limiter in disabled mode
    limiter.enabled = False
    yield
    # Re-enable after test (optional, since tests are isolated)
    limiter.enabled = True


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


# Store engine/session per test for proper isolation
_current_engine = None
_current_session_factory = None


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session with proper table setup/teardown."""
    global _current_engine, _current_session_factory

    # Create fresh engine for each test
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    _current_engine = engine

    # Drop all tables first, then create fresh - ensures clean slate
    async with engine.begin() as conn:
        # Use CASCADE to handle foreign key dependencies
        from sqlalchemy import text
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
        await conn.run_sync(Base.metadata.create_all)

    # Create session factory
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    _current_session_factory = session_factory

    async with session_factory() as session:
        yield session
        await session.rollback()

    # Cleanup
    await engine.dispose()
    _current_engine = None
    _current_session_factory = None


@pytest_asyncio.fixture(scope="function")
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user in the database."""
    user = User(
        id=uuid4(),
        email="test@example.com",
        display_name="Test User",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def get_test_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependency override for get_db_session in tests."""
    global _current_session_factory
    if _current_session_factory is None:
        raise RuntimeError("Test database not initialized. Use authenticated_client fixture.")
    async with _current_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@pytest.fixture
def authenticated_client(test_user: User) -> TestClient:
    """
    Create a test client with authenticated user and test database.

    This fixture properly overrides both the user authentication
    and database session dependencies.
    """
    # Override dependencies
    app.dependency_overrides[get_current_user] = lambda: test_user
    app.dependency_overrides[get_db_session] = get_test_db_session

    client = TestClient(app)
    yield client

    # Clean up overrides
    app.dependency_overrides.clear()


# Basic test client (no overrides)
@pytest.fixture
def client() -> TestClient:
    """Create a test client for the FastAPI app."""
    return TestClient(app)


# Test user ID
@pytest.fixture
def test_user_id() -> str:
    """Generate a test user ID."""
    return str(uuid4())


@pytest.fixture
def reset_task_registry():
    """Save and restore task_registry state to prevent test pollution.

    Tests that call register_sync_tasks() modify the global task_registry.
    This fixture ensures each test starts with the same registry state
    and cleans up after, allowing tests to run in any order without
    affecting each other.

    Usage:
        def test_something(reset_task_registry):
            from backend.workers.tasks.sync import register_sync_tasks
            register_sync_tasks()
            # ... test code ...
    """
    # Save current handlers state
    original_handlers = task_registry._handlers.copy()

    yield task_registry

    # Restore original state after test
    task_registry._handlers = original_handlers
