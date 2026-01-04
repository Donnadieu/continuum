# Database Operations in Continuum

**Read this file when:** Writing SQLAlchemy models, creating migrations,
implementing async queries, working with pgvector

This guide covers database operations including migrations, SQLAlchemy async
patterns, query patterns, and Continuum's PostgreSQL setup with pgvector.

## Database Architecture

Continuum uses Supabase PostgreSQL with:

- **SQLAlchemy 2.0** - Async ORM with modern type annotations
- **pgvector** - Vector similarity search for embeddings
- **Alembic** - Database migrations
- **Row Level Security** - User data isolation

## SQLAlchemy Model Patterns

### Base Model

```python
# backend/db/models/base.py
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


class TimestampMixin:
    """Adds created_at and updated_at columns."""
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class UUIDMixin:
    """Adds UUID primary key."""
    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid4
    )
```

### Model Definition

```python
# backend/db/models/entity.py
from sqlalchemy import String, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin


class Entity(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "entities"

    user_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True, default=dict)

    # Relationships
    user: Mapped["User"] = relationship(back_populates="entities")
    evidence: Mapped[list["Evidence"]] = relationship(
        back_populates="entity", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Entity {self.name} ({self.entity_type})>"
```

### Model with Vector Embedding

```python
# backend/db/models/embedding.py
from pgvector.sqlalchemy import Vector
from sqlalchemy import String, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, UUIDMixin, TimestampMixin


class Embedding(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "embeddings"

    user_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(String, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(1536), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)

    # Relationships
    user: Mapped["User"] = relationship(back_populates="embeddings")
    source: Mapped["DataSource"] = relationship(back_populates="embeddings")
```

## Async Session Management

### Session Configuration

```python
# backend/db/session.py
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for FastAPI routes."""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

### Using Sessions in Routes

```python
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.session import get_session


@router.get("/entities/")
async def list_entities(
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    result = await session.execute(
        select(Entity).where(Entity.user_id == user_id)
    )
    return result.scalars().all()
```

## Query Patterns

### Basic Queries

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


# Select all
result = await session.execute(select(Entity))
entities = result.scalars().all()

# Select with filter
result = await session.execute(
    select(Entity).where(Entity.user_id == user_id)
)
entities = result.scalars().all()

# Select single
result = await session.execute(
    select(Entity).where(Entity.id == entity_id)
)
entity = result.scalar_one_or_none()

# Select with multiple conditions
result = await session.execute(
    select(Entity)
    .where(Entity.user_id == user_id)
    .where(Entity.entity_type == "person")
)

# OR conditions
from sqlalchemy import or_

result = await session.execute(
    select(Entity).where(
        or_(Entity.entity_type == "person", Entity.entity_type == "project")
    )
)
```

### Ordering and Pagination

```python
# Order by
result = await session.execute(
    select(Entity)
    .where(Entity.user_id == user_id)
    .order_by(Entity.created_at.desc())
)

# Pagination
result = await session.execute(
    select(Entity)
    .where(Entity.user_id == user_id)
    .order_by(Entity.created_at.desc())
    .offset(skip)
    .limit(limit)
)

# Count
from sqlalchemy import func

result = await session.execute(
    select(func.count()).select_from(Entity).where(Entity.user_id == user_id)
)
total = result.scalar()
```

### Joins and Eager Loading

```python
from sqlalchemy.orm import selectinload, joinedload


# Eager load relationships (prevents N+1)
result = await session.execute(
    select(Entity)
    .options(selectinload(Entity.evidence))
    .where(Entity.user_id == user_id)
)

# Multiple eager loads
result = await session.execute(
    select(Entity)
    .options(
        selectinload(Entity.evidence),
        selectinload(Entity.relationships),
    )
    .where(Entity.user_id == user_id)
)

# Nested eager load
result = await session.execute(
    select(Entity)
    .options(
        selectinload(Entity.evidence).selectinload(Evidence.source)
    )
    .where(Entity.user_id == user_id)
)

# Join for filtering
result = await session.execute(
    select(Entity)
    .join(Evidence)
    .where(Evidence.confidence > 0.8)
    .where(Entity.user_id == user_id)
)
```

### Vector Similarity Search

```python
from pgvector.sqlalchemy import Vector
from sqlalchemy import select


async def search_similar(
    session: AsyncSession,
    query_embedding: list[float],
    user_id: UUID,
    limit: int = 10,
) -> list[Embedding]:
    """Find similar embeddings using cosine distance."""
    result = await session.execute(
        select(Embedding)
        .where(Embedding.user_id == user_id)
        .order_by(Embedding.embedding.cosine_distance(query_embedding))
        .limit(limit)
    )
    return result.scalars().all()


# With score
from sqlalchemy import literal_column

async def search_with_score(
    session: AsyncSession,
    query_embedding: list[float],
    user_id: UUID,
    limit: int = 10,
):
    """Return embeddings with similarity score."""
    distance = Embedding.embedding.cosine_distance(query_embedding)
    result = await session.execute(
        select(Embedding, (1 - distance).label("similarity"))
        .where(Embedding.user_id == user_id)
        .order_by(distance)
        .limit(limit)
    )
    return result.all()
```

## CRUD Operations

### Create

```python
async def create_entity(
    session: AsyncSession,
    user_id: UUID,
    data: EntityCreate,
) -> Entity:
    entity = Entity(user_id=user_id, **data.model_dump())
    session.add(entity)
    await session.commit()
    await session.refresh(entity)
    return entity


# Bulk create
async def create_entities(
    session: AsyncSession,
    user_id: UUID,
    items: list[EntityCreate],
) -> list[Entity]:
    entities = [Entity(user_id=user_id, **item.model_dump()) for item in items]
    session.add_all(entities)
    await session.commit()
    return entities
```

### Update

```python
async def update_entity(
    session: AsyncSession,
    entity_id: UUID,
    user_id: UUID,
    data: EntityUpdate,
) -> Entity | None:
    result = await session.execute(
        select(Entity)
        .where(Entity.id == entity_id)
        .where(Entity.user_id == user_id)
    )
    entity = result.scalar_one_or_none()
    if not entity:
        return None

    # Update only provided fields
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(entity, key, value)

    await session.commit()
    await session.refresh(entity)
    return entity


# Bulk update
from sqlalchemy import update

async def mark_entities_processed(
    session: AsyncSession,
    entity_ids: list[UUID],
) -> int:
    result = await session.execute(
        update(Entity)
        .where(Entity.id.in_(entity_ids))
        .values(processed=True)
    )
    await session.commit()
    return result.rowcount
```

### Delete

```python
async def delete_entity(
    session: AsyncSession,
    entity_id: UUID,
    user_id: UUID,
) -> bool:
    result = await session.execute(
        select(Entity)
        .where(Entity.id == entity_id)
        .where(Entity.user_id == user_id)
    )
    entity = result.scalar_one_or_none()
    if not entity:
        return False

    await session.delete(entity)
    await session.commit()
    return True


# Bulk delete
from sqlalchemy import delete

async def delete_old_embeddings(
    session: AsyncSession,
    before_date: datetime,
) -> int:
    result = await session.execute(
        delete(Embedding).where(Embedding.created_at < before_date)
    )
    await session.commit()
    return result.rowcount
```

## Migrations with Alembic

### Creating Migrations

```bash
# Generate migration from model changes
uv run alembic revision --autogenerate -m "Add entity table"

# Create empty migration
uv run alembic revision -m "Add custom function"
```

### Migration Structure

```python
# migrations/versions/001_add_entity_table.py
"""Add entity table

Revision ID: 001
Revises:
Create Date: 2024-01-01 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB


revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "entities",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("metadata", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_entities_user_id", "entities", ["user_id"])
    op.create_index("ix_entities_entity_type", "entities", ["entity_type"])


def downgrade() -> None:
    op.drop_index("ix_entities_entity_type")
    op.drop_index("ix_entities_user_id")
    op.drop_table("entities")
```

### Running Migrations

```bash
# Apply all migrations
uv run alembic upgrade head

# Apply specific migration
uv run alembic upgrade 001

# Rollback one migration
uv run alembic downgrade -1

# Rollback to specific revision
uv run alembic downgrade 001

# Check current revision
uv run alembic current

# View migration history
uv run alembic history
```

### Adding pgvector Extension

```python
"""Enable pgvector extension

Revision ID: 000
"""
from alembic import op


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS vector")
```

### Vector Index Migration

```python
"""Add vector index for embeddings

Revision ID: 002
"""
from alembic import op


def upgrade() -> None:
    # Create IVFFlat index for approximate nearest neighbor search
    op.execute("""
        CREATE INDEX ix_embeddings_vector
        ON embeddings
        USING ivfflat (embedding vector_cosine_ops)
        WITH (lists = 100)
    """)


def downgrade() -> None:
    op.drop_index("ix_embeddings_vector")
```

## Transactions

### Basic Transaction

```python
async def transfer_entity(
    session: AsyncSession,
    entity_id: UUID,
    from_user: UUID,
    to_user: UUID,
) -> bool:
    async with session.begin():
        # All operations in this block are in a transaction
        result = await session.execute(
            select(Entity)
            .where(Entity.id == entity_id)
            .where(Entity.user_id == from_user)
        )
        entity = result.scalar_one_or_none()
        if not entity:
            return False

        entity.user_id = to_user
        # Transaction commits on successful exit
    return True
```

### Nested Transactions (Savepoints)

```python
async def process_with_savepoint(session: AsyncSession):
    async with session.begin():
        # Main transaction
        await create_record(session)

        try:
            async with session.begin_nested():
                # Savepoint - can rollback without affecting main transaction
                await create_optional_record(session)
        except Exception:
            # Savepoint rolled back, main transaction continues
            pass

        # Main transaction commits
```

## Repository Pattern

### Base Repository

```python
# backend/db/repositories/base.py
from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.base import Base

T = TypeVar("T", bound=Base)


class BaseRepository(Generic[T]):
    def __init__(self, session: AsyncSession, model: type[T]):
        self.session = session
        self.model = model

    async def get(self, id: UUID) -> T | None:
        result = await self.session.execute(
            select(self.model).where(self.model.id == id)
        )
        return result.scalar_one_or_none()

    async def get_by_user(self, user_id: UUID) -> list[T]:
        result = await self.session.execute(
            select(self.model).where(self.model.user_id == user_id)
        )
        return result.scalars().all()

    async def create(self, **kwargs) -> T:
        instance = self.model(**kwargs)
        self.session.add(instance)
        await self.session.commit()
        await self.session.refresh(instance)
        return instance

    async def delete(self, id: UUID) -> bool:
        instance = await self.get(id)
        if instance:
            await self.session.delete(instance)
            await self.session.commit()
            return True
        return False
```

### Specialized Repository

```python
# backend/db/repositories/entity.py
from backend.db.repositories.base import BaseRepository
from backend.db.models import Entity


class EntityRepository(BaseRepository[Entity]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Entity)

    async def search_by_name(
        self,
        user_id: UUID,
        query: str,
        limit: int = 10,
    ) -> list[Entity]:
        result = await self.session.execute(
            select(Entity)
            .where(Entity.user_id == user_id)
            .where(Entity.name.ilike(f"%{query}%"))
            .limit(limit)
        )
        return result.scalars().all()

    async def get_by_type(
        self,
        user_id: UUID,
        entity_type: str,
    ) -> list[Entity]:
        result = await self.session.execute(
            select(Entity)
            .where(Entity.user_id == user_id)
            .where(Entity.entity_type == entity_type)
        )
        return result.scalars().all()
```

## Best Practices

1. **Always filter by user_id** - Enforce data isolation at query level
2. **Use async/await** - Never block the event loop
3. **Eager load relationships** - Prevent N+1 queries with `selectinload`
4. **Use transactions** - Wrap related operations in transactions
5. **Add indexes** - Index foreign keys and frequently queried columns
6. **Use migrations** - Never modify database manually
7. **Test rollbacks** - Verify migrations can be reversed
8. **Use repository pattern** - Encapsulate query logic
9. **Handle errors** - Catch and rollback on exceptions
10. **Monitor queries** - Enable SQL logging in development
