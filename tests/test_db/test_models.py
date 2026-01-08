"""Tests for database models.

These tests require PostgreSQL running (docker-compose.test.yml).
Run: docker compose -f docker-compose.test.yml up -d
"""

import asyncio
import socket
from datetime import datetime
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.db.models.base import Base, TimestampMixin, UUIDMixin
from backend.db.models.user import User
from backend.db.models.entity import Entity, EntityAlias
from backend.db.models.relationship import Relationship

# Test database URL - matches docker-compose.test.yml
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5433/continuum_test"


def is_database_available() -> bool:
    """Check if the test database is reachable."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        result = sock.connect_ex(('localhost', 5433))
        sock.close()
        return result == 0
    except Exception:
        return False


# Skip database tests if PostgreSQL is not available
requires_database = pytest.mark.skipif(
    not is_database_available(),
    reason="Test database not available. Run: docker compose -f docker-compose.test.yml up -d"
)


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

    def test_entity_has_required_columns(self):
        """Test Entity model has expected columns."""
        columns = [col.name for col in Entity.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "entity_type" in columns
        assert "canonical_name" in columns
        assert "confidence_score" in columns

    def test_entity_alias_has_required_columns(self):
        """Test EntityAlias model has expected columns."""
        columns = [col.name for col in EntityAlias.__table__.columns]
        assert "id" in columns
        assert "entity_id" in columns
        assert "alias_type" in columns
        assert "alias_value" in columns

    def test_relationship_has_required_columns(self):
        """Test Relationship model has expected columns."""
        columns = [col.name for col in Relationship.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "from_entity_id" in columns
        assert "to_entity_id" in columns
        assert "relationship_type" in columns
        assert "confidence_score" in columns

    def test_user_has_uuid_primary_key(self):
        """Test User model uses UUID as primary key."""
        pk_columns = [col.name for col in User.__mapper__.primary_key]
        assert "id" in pk_columns

    def test_entity_has_user_foreign_key(self):
        """Test Entity model has foreign key to User."""
        fk_columns = [
            fk.target_fullname
            for col in Entity.__table__.columns
            for fk in col.foreign_keys
        ]
        assert "users.id" in fk_columns


# Database integration tests - require PostgreSQL
@requires_database
@pytest.mark.asyncio
class TestUserModel:
    """Test User model with database."""

    async def test_create_user(self, session: AsyncSession):
        """Test creating a user."""
        user = User(
            id=uuid4(),
            email="test@example.com",
            display_name="Test User",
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


@requires_database
@pytest.mark.asyncio
class TestEntityModel:
    """Test Entity model with database."""

    async def test_create_entity(self, session: AsyncSession):
        """Test creating an entity."""
        # First create a user
        user = User(id=uuid4(), email="entity_test@example.com")
        session.add(user)
        await session.commit()

        # Create entity
        entity = Entity(
            id=uuid4(),
            user_id=user.id,
            entity_type="person",
            canonical_name="John Doe",
            confidence_score=0.9,
        )
        session.add(entity)
        await session.commit()
        await session.refresh(entity)

        assert entity.id is not None
        assert entity.entity_type == "person"
        assert entity.canonical_name == "John Doe"

    async def test_entity_with_alias(self, session: AsyncSession):
        """Test entity with alias."""
        user = User(id=uuid4(), email="alias_test@example.com")
        session.add(user)
        await session.commit()

        entity = Entity(
            id=uuid4(),
            user_id=user.id,
            entity_type="person",
            canonical_name="Jane Smith",
        )
        session.add(entity)
        await session.commit()

        alias = EntityAlias(
            id=uuid4(),
            entity_id=entity.id,
            alias_type="nickname",
            alias_value="Janie",
        )
        session.add(alias)
        await session.commit()
        await session.refresh(alias)

        assert alias.entity_id == entity.id


@requires_database
@pytest.mark.asyncio
class TestRelationshipModel:
    """Test Relationship model with database."""

    async def test_create_relationship(self, session: AsyncSession):
        """Test creating a relationship between entities."""
        user = User(id=uuid4(), email="rel_test@example.com")
        session.add(user)
        await session.commit()

        entity1 = Entity(
            id=uuid4(),
            user_id=user.id,
            entity_type="person",
            canonical_name="Person A",
        )
        entity2 = Entity(
            id=uuid4(),
            user_id=user.id,
            entity_type="person",
            canonical_name="Person B",
        )
        session.add_all([entity1, entity2])
        await session.commit()

        relationship = Relationship(
            id=uuid4(),
            user_id=user.id,
            from_entity_id=entity1.id,
            to_entity_id=entity2.id,
            relationship_type="knows",
            confidence_score=0.8,
        )
        session.add(relationship)
        await session.commit()
        await session.refresh(relationship)

        assert relationship.from_entity_id == entity1.id
        assert relationship.to_entity_id == entity2.id
        assert relationship.relationship_type == "knows"


@requires_database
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
