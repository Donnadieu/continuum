---
name: backend
description:
  Use this skill for all Python/FastAPI backend development in the Continuum
  platform. This skill provides patterns for FastAPI routes, Pydantic schemas,
  SQLAlchemy async models, Supabase integration, and pytest testing. Invoke when
  creating API endpoints, database models, AI agents, or writing backend tests.
---

# Backend Development for Continuum

This skill provides comprehensive guidance for Python backend development
in the Continuum platform.

## When to Use This Skill

Invoke this skill for any backend development task:

- Creating or updating FastAPI routes
- Writing Pydantic request/response schemas
- Creating SQLAlchemy models
- Implementing async database operations
- Building AI agents for ingestion/retrieval
- Writing pytest tests

## Core Principles

1. **Async/await for all I/O** - Never block the event loop
2. **Pydantic for validation** - All request/response schemas use Pydantic
3. **SQLAlchemy 2.0** - Use modern async query patterns
4. **Provenance tracking** - Every fact must have evidence
5. **User isolation** - All queries scoped by user_id

## Continuum Project Structure

```
backend/
├── __init__.py
├── main.py                  # FastAPI app entry point
├── config.py                # Settings via pydantic-settings
├── api/
│   └── v1/
│       ├── __init__.py
│       ├── auth.py          # Authentication routes
│       ├── chat.py          # Chat with RAG
│       ├── entities.py      # Entity CRUD
│       ├── sources.py       # Data source management
│       └── schemas/
│           ├── __init__.py
│           ├── auth.py      # Auth request/response models
│           ├── chat.py      # Chat models
│           └── entities.py  # Entity models
├── core/
│   ├── __init__.py
│   ├── provenance.py        # Provenance tracking logic
│   ├── confidence.py        # Confidence scoring
│   └── exceptions.py        # Custom exceptions
├── db/
│   ├── __init__.py
│   ├── session.py           # Async session management
│   ├── models/
│   │   ├── __init__.py
│   │   ├── base.py          # Base model class
│   │   ├── user.py
│   │   ├── entity.py
│   │   ├── relationship.py
│   │   ├── evidence.py
│   │   ├── data_source.py
│   │   └── embedding.py
│   └── repositories/
│       ├── __init__.py
│       └── base.py          # Base repository pattern
├── agents/
│   ├── __init__.py
│   ├── base.py              # Base agent class
│   ├── ingest.py            # Data ingestion agent
│   └── retrieval.py         # RAG retrieval agent
└── integrations/
    ├── __init__.py
    └── google/
        └── __init__.py      # Gmail, Calendar APIs
```

## Workflow: Choose Your Task

### For API Development

**When:** Creating REST endpoints, handling requests

**Read:** `references/api-development.md`

Common patterns:
- Use `APIRouter` for route organization
- Define Pydantic schemas for request/response
- Use dependency injection for auth and database
- Return proper HTTP status codes

### For Database Work

**When:** Creating models, writing queries, migrations

**Read:** `references/database-operations.md`

Common patterns:
- SQLAlchemy 2.0 declarative models
- Async session with context manager
- Use `select()` for queries
- Always filter by `user_id`

### For Memory Schemas

**When:** Working with JSON-LD canonical records, cognitive memory layer

**Read:** `references/memory-schemas.md`

Common patterns:
- Inherit from `CanonicalRecord`
- Use `Field(alias='@type')` for JSON-LD fields
- Serialize with `model_dump(by_alias=True)`
- Confidence scores 0.0-1.0

### For Extractors

**When:** Building LLM-powered extraction, processing raw data

**Read:** `references/extractors.md`

Common patterns:
- Lazy service initialization via `@property`
- Dependency injection for testing
- Wrap LLM JSON parsing in try/except
- Store records AND index in graph

### For Graph Service

**When:** Working with Neo4j, relationship queries, vector search

**Read:** `references/graph-service.md`

Common patterns:
- Always include `user_id` in queries
- Use parameterized Cypher queries
- Vector search requires indexed embeddings
- Pre-defined queries in `queries.py`

### For Storage Layer

**When:** Reading/writing canonical records, handling sync data

**Read:** `references/storage-layer.md`

Common patterns:
- Use `get_storage_service()` factory
- Path format: `users/{user_id}/memories/{type}/{id}.json`
- Use `model_dump(by_alias=True)` for JSON-LD
- Provider configured via env var

### For Testing Work

**When:** Writing pytest tests, mocking external services

**Read:** `references/testing-patterns.md`

Common patterns:
- `pytest-asyncio` for async tests
- `db_session`, `test_user` fixtures
- `authenticated_client` for API tests
- Mock OpenAI, storage, and graph services

## Quick Decision Tree

```
Is this about...
├─ API endpoints/routes? → Read api-development.md
├─ Database models/queries? → Read database-operations.md
├─ Memory records/JSON-LD? → Read memory-schemas.md
├─ LLM extraction? → Read extractors.md
├─ Neo4j/graph queries? → Read graph-service.md
├─ File storage? → Read storage-layer.md
├─ Architecture overview? → Read core-patterns.md
└─ Writing tests? → Read testing-patterns.md
```

## Common Continuum Patterns

### FastAPI Route Pattern

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.schemas.entities import EntityCreate, EntityResponse
from backend.db.session import get_session
from backend.db.models import Entity

router = APIRouter(prefix="/entities", tags=["entities"])

@router.post("/", response_model=EntityResponse, status_code=status.HTTP_201_CREATED)
async def create_entity(
    data: EntityCreate,
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    entity = Entity(user_id=user_id, **data.model_dump())
    session.add(entity)
    await session.commit()
    await session.refresh(entity)
    return entity
```

### Pydantic Schema Pattern

```python
from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime

class EntityBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    entity_type: str
    metadata: dict | None = None

class EntityCreate(EntityBase):
    pass

class EntityResponse(EntityBase):
    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
```

### SQLAlchemy Model Pattern

```python
from sqlalchemy import String, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid
from datetime import datetime

from backend.db.models.base import Base

class Entity(Base):
    __tablename__ = "entities"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user: Mapped["User"] = relationship(back_populates="entities")
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="entity")
```

### Async Database Query Pattern

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

async def get_entities_by_user(session: AsyncSession, user_id: UUID) -> list[Entity]:
    result = await session.execute(
        select(Entity)
        .where(Entity.user_id == user_id)
        .order_by(Entity.created_at.desc())
    )
    return result.scalars().all()

async def get_entity_with_evidence(session: AsyncSession, entity_id: UUID) -> Entity | None:
    result = await session.execute(
        select(Entity)
        .options(selectinload(Entity.evidence))
        .where(Entity.id == entity_id)
    )
    return result.scalar_one_or_none()
```

### Authentication Dependency Pattern

```python
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from backend.config import settings

security = HTTPBearer()

async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> UUID:
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
        return UUID(payload["sub"])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        )
```

### pytest Async Test Pattern

```python
import pytest
from httpx import AsyncClient
from backend.main import app

@pytest.fixture
async def client():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

@pytest.mark.asyncio
async def test_create_entity(client: AsyncClient, auth_headers: dict):
    response = await client.post(
        "/api/v1/entities/",
        json={"name": "Test Entity", "entity_type": "person"},
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Entity"
    assert "id" in data
```

## Multi-File Changes

When making changes that span multiple files:

1. **Read all affected files completely** before making changes
2. **Identify all references** using global search
3. **Update in dependency order**:
   - Database models first (`db/models/`)
   - Schemas next (`api/v1/schemas/`)
   - Routes last (`api/v1/`)
   - Tests throughout
4. **Test incrementally** after each major change
5. **Run full test suite** before committing

## Before You Start

1. Identify the task type using the decision tree above
2. Read the appropriate reference file(s) for your task
3. Review existing similar code for consistency
4. Check for existing models/schemas before creating new ones

## After Implementation

1. Ensure all tests pass: `uv run pytest`
2. Run type checking: `uv run mypy backend`
3. Run linting: `uv run ruff check backend`
4. Verify database migrations if models changed
5. Check API responses match schema definitions

## Getting Help

If uncertain about:

- **API patterns** → Look at existing routes in `api/v1/`
- **Model patterns** → Check `db/models/`
- **Schema patterns** → Browse `api/v1/schemas/`
- **Test patterns** → Check `tests/`

## Reference Files

All reference files are in `references/` directory:

- `core-patterns.md` - Continuum architecture and system overview
- `api-development.md` - FastAPI routes and schemas
- `database-operations.md` - SQLAlchemy async patterns
- `memory-schemas.md` - JSON-LD canonical records
- `extractors.md` - LLM-powered entity extraction
- `graph-service.md` - Neo4j knowledge graph
- `storage-layer.md` - File storage abstraction
- `testing-patterns.md` - pytest patterns
