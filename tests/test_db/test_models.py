"""Tests for database models.

These tests require PostgreSQL running (docker-compose.test.yml).
Run: docker compose -f docker-compose.test.yml up -d

Note: Entity, EntityAlias, Relationship, Event, RawArtifact, and Embedding
models were removed as part of Technical Spec v3 migration. Entity and
relationship data is now stored in Supabase Storage as canonical JSON records.
"""

import asyncio
from datetime import datetime
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.db.models.base import Base, TimestampMixin, UUIDMixin
from backend.db.models.user import User
from backend.db.models.data_source import DataSource
from backend.db.models.conversation import Conversation, Message

# Test database URL - matches docker-compose.test.yml
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5433/continuum_test"


@pytest_asyncio.fixture
async def session():
    """Create a database session for each test with fresh tables."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    # Create session
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session
        await session.rollback()

    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


# Pure unit tests - no database required
class TestBase:
    """Test Base declarative class."""

    def test_base_has_metadata(self):
        """Test that Base has metadata attribute."""
        assert hasattr(Base, "metadata")

    def test_base_has_type_annotation_map(self):
        """Test that Base has type annotation map for UUID and datetime."""
        assert hasattr(Base, "type_annotation_map")
        assert UUID in Base.type_annotation_map
        assert datetime in Base.type_annotation_map


class TestModelSchema:
    """Test model schema definitions - no database required."""

    def test_user_has_required_columns(self):
        """Test User model has expected columns."""
        columns = [col.name for col in User.__table__.columns]
        assert "id" in columns
        assert "email" in columns
        assert "created_at" in columns
        assert "updated_at" in columns

    def test_data_source_has_required_columns(self):
        """Test DataSource model has expected columns."""
        columns = [col.name for col in DataSource.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "source_type" in columns
        assert "credentials_encrypted" in columns
        assert "sync_status" in columns

    def test_conversation_has_required_columns(self):
        """Test Conversation model has expected columns."""
        columns = [col.name for col in Conversation.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "title" in columns
        assert "created_at" in columns

    def test_message_has_required_columns(self):
        """Test Message model has expected columns."""
        columns = [col.name for col in Message.__table__.columns]
        assert "id" in columns
        assert "conversation_id" in columns
        assert "role" in columns
        assert "content" in columns

    def test_user_has_uuid_primary_key(self):
        """Test User model uses UUID as primary key."""
        pk_columns = [col.name for col in User.__mapper__.primary_key]
        assert "id" in pk_columns

    def test_data_source_has_user_foreign_key(self):
        """Test DataSource model has foreign key to User."""
        fk_columns = [
            fk.target_fullname
            for col in DataSource.__table__.columns
            for fk in col.foreign_keys
        ]
        assert "users.id" in fk_columns


# Database integration tests - require PostgreSQL
@pytest.mark.asyncio
class TestUserModel:
    """Test User model with database."""

    async def test_create_user(self, session: AsyncSession):
        """Test creating a user."""
        user = User(
            id=uuid4(),
            email="test@example.com",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        assert user.id is not None
        assert user.email == "test@example.com"
        assert user.created_at is not None
        assert user.updated_at is not None

    async def test_user_email_unique(self, session: AsyncSession):
        """Test that user email must be unique."""
        user1 = User(id=uuid4(), email="unique@example.com")
        session.add(user1)
        await session.commit()

        user2 = User(id=uuid4(), email="unique@example.com")
        session.add(user2)

        with pytest.raises(Exception):  # IntegrityError
            await session.commit()


# Database integration test
@pytest.mark.asyncio
class TestDataSourceModel:
    """Test DataSource model with database."""

    async def test_create_data_source(self, session: AsyncSession):
        """Test creating a data source."""
        # First create a user
        user = User(id=uuid4(), email="datasource_test@example.com")
        session.add(user)
        await session.commit()

        # Create data source (credentials_encrypted is optional bytes)
        data_source = DataSource(
            id=uuid4(),
            user_id=user.id,
            source_type="google_gmail",
        )
        session.add(data_source)
        await session.commit()
        await session.refresh(data_source)

        assert data_source.id is not None
        assert data_source.source_type == "google_gmail"
        assert data_source.sync_status == "pending"  # default status


# Database integration test
@pytest.mark.asyncio
class TestConversationModel:
    """Test Conversation model with database."""

    async def test_create_conversation(self, session: AsyncSession):
        """Test creating a conversation."""
        user = User(id=uuid4(), email="conv_test@example.com")
        session.add(user)
        await session.commit()

        conversation = Conversation(
            id=uuid4(),
            user_id=user.id,
            title="Test Conversation",
        )
        session.add(conversation)
        await session.commit()
        await session.refresh(conversation)

        assert conversation.id is not None
        assert conversation.title == "Test Conversation"

    async def test_create_message(self, session: AsyncSession):
        """Test creating a message in a conversation."""
        user = User(id=uuid4(), email="msg_test@example.com")
        session.add(user)
        await session.commit()

        conversation = Conversation(
            id=uuid4(),
            user_id=user.id,
            title="Message Test",
        )
        session.add(conversation)
        await session.commit()

        message = Message(
            id=uuid4(),
            conversation_id=conversation.id,
            role="user",
            content="Hello, world!",
        )
        session.add(message)
        await session.commit()
        await session.refresh(message)

        assert message.id is not None
        assert message.role == "user"
        assert message.content == "Hello, world!"


# Database integration test
@pytest.mark.asyncio
class TestTimestamps:
    """Test timestamp behavior."""

    async def test_created_at_auto_set(self, session: AsyncSession):
        """Test that created_at is automatically set."""
        user = User(id=uuid4(), email="timestamp_test@example.com")
        session.add(user)
        await session.commit()
        await session.refresh(user)

        assert user.created_at is not None
        assert isinstance(user.created_at, datetime)

    async def test_updated_at_auto_set(self, session: AsyncSession):
        """Test that updated_at is automatically set."""
        user = User(id=uuid4(), email="updated_test@example.com")
        session.add(user)
        await session.commit()
        await session.refresh(user)

        assert user.updated_at is not None
        assert isinstance(user.updated_at, datetime)
