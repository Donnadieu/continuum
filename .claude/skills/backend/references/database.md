# Database Reference

Patterns for SQLAlchemy 2.0 async database operations in Continuum.

## SQLAlchemy Models

### Base Model

```python
from sqlalchemy import Column, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase
import uuid

class Base(DeclarativeBase):
    pass

class TimestampMixin:
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
```

### Model Definition

```python
from sqlalchemy import Column, String, Float, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

class Entity(Base, TimestampMixin):
    __tablename__ = "entities"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    name = Column(String(255), nullable=False)
    entity_type = Column(String(50), nullable=False)
    confidence = Column(Float, default=0.0)
    metadata = Column(JSONB, default=dict)

    # Relationships
    user = relationship("User", back_populates="entities")
    evidence = relationship("Evidence", back_populates="entity", cascade="all, delete-orphan")

    # Indexes
    __table_args__ = (
        Index("ix_entities_user_id", "user_id"),
        Index("ix_entities_user_type", "user_id", "entity_type"),
        Index("ix_entities_name_trgm", "name", postgresql_using="gin",
              postgresql_ops={"name": "gin_trgm_ops"}),
    )
```

### Relationships

```python
# One-to-Many
class User(Base):
    entities = relationship("Entity", back_populates="user")

class Entity(Base):
    user = relationship("User", back_populates="entities")

# Many-to-Many
entity_tags = Table(
    "entity_tags",
    Base.metadata,
    Column("entity_id", UUID, ForeignKey("entities.id")),
    Column("tag_id", UUID, ForeignKey("tags.id")),
)

class Entity(Base):
    tags = relationship("Tag", secondary=entity_tags, back_populates="entities")
```

## Async Session Management

### Session Factory

```python
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=5,
    max_overflow=10,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)
```

### Context Manager

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
```

### FastAPI Dependency

```python
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async with get_session() as session:
        yield session
```

## Repository Pattern

### Base Repository

```python
from typing import Generic, TypeVar
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar("T", bound=Base)

class BaseRepository(Generic[T]):
    def __init__(self, session: AsyncSession, model: type[T]):
        self.session = session
        self.model = model

    async def get_by_id(self, id: UUID) -> T | None:
        result = await self.session.execute(
            select(self.model).where(self.model.id == id)
        )
        return result.scalar_one_or_none()

    async def create(self, entity: T) -> T:
        self.session.add(entity)
        await self.session.commit()
        await self.session.refresh(entity)
        return entity

    async def update(self, entity: T) -> T:
        await self.session.commit()
        await self.session.refresh(entity)
        return entity

    async def delete(self, id: UUID) -> bool:
        result = await self.session.execute(
            delete(self.model).where(self.model.id == id)
        )
        await self.session.commit()
        return result.rowcount > 0
```

### Specialized Repository

```python
class EntityRepository(BaseRepository[Entity]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Entity)

    async def get_by_user(
        self,
        user_id: UUID,
        entity_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Entity]:
        query = select(Entity).where(Entity.user_id == user_id)

        if entity_type:
            query = query.where(Entity.entity_type == entity_type)

        query = query.order_by(Entity.created_at.desc()).limit(limit).offset(offset)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def search_by_name(self, user_id: UUID, name: str) -> list[Entity]:
        result = await self.session.execute(
            select(Entity)
            .where(Entity.user_id == user_id)
            .where(Entity.name.ilike(f"%{name}%"))
            .limit(20)
        )
        return list(result.scalars().all())
```

## Query Patterns

### Select with Joins

```python
from sqlalchemy.orm import selectinload, joinedload

# Eager load relationships
result = await session.execute(
    select(Entity)
    .where(Entity.user_id == user_id)
    .options(selectinload(Entity.evidence))
)

# Join for filtering
result = await session.execute(
    select(Entity)
    .join(Evidence)
    .where(Evidence.confidence > 0.8)
)
```

### Aggregations

```python
from sqlalchemy import func

# Count
result = await session.execute(
    select(func.count(Entity.id)).where(Entity.user_id == user_id)
)
count = result.scalar()

# Group by
result = await session.execute(
    select(Entity.entity_type, func.count(Entity.id))
    .where(Entity.user_id == user_id)
    .group_by(Entity.entity_type)
)
```

### Bulk Operations

```python
# Bulk insert
entities = [Entity(name=f"Entity {i}") for i in range(100)]
session.add_all(entities)
await session.commit()

# Bulk update
await session.execute(
    update(Entity)
    .where(Entity.user_id == user_id)
    .values(confidence=0.5)
)
await session.commit()
```

## Migrations (Alembic)

### Create Migration

```bash
uv run alembic revision --autogenerate -m "Add entities table"
```

### Migration File

```python
# migrations/versions/xxx_add_entities_table.py
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

def upgrade() -> None:
    op.create_table(
        "entities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_entities_user_id", "entities", ["user_id"])
    op.create_foreign_key(
        "fk_entities_user_id", "entities", "users", ["user_id"], ["id"]
    )

def downgrade() -> None:
    op.drop_table("entities")
```

### Run Migrations

```bash
uv run alembic upgrade head
uv run alembic downgrade -1
```

## Transaction Management

```python
async def transfer_entity(
    session: AsyncSession,
    entity_id: UUID,
    from_user: UUID,
    to_user: UUID,
) -> None:
    async with session.begin():
        entity = await session.get(Entity, entity_id)
        if entity.user_id != from_user:
            raise ValueError("Not owner")
        entity.user_id = to_user
        # Commits automatically on context exit
```
