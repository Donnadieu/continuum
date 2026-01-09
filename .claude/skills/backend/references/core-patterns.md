# Continuum Backend Architecture and Core Patterns

**Read this file when:** Understanding the overall architecture, getting started
with the codebase, or learning Continuum-specific conventions

This document provides an overview of the Continuum platform's backend
architecture, design patterns, and core domain models.

## System Overview

Continuum is an AI-powered personal context platform built with:

- **Framework**: FastAPI with async/await
- **Database**: Supabase PostgreSQL + pgvector
- **ORM**: SQLAlchemy 2.0 (async)
- **Auth**: Supabase JWT verification
- **AI**: OpenAI embeddings and chat completions
- **Memory**: JSON-LD canonical records
- **Graph**: Neo4j for knowledge relationships
- **Testing**: pytest + pytest-asyncio

## Project Structure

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
│       └── schemas/         # Pydantic request/response models
├── core/
│   ├── provenance.py        # Provenance tracking logic
│   ├── confidence.py        # Confidence scoring
│   └── exceptions.py        # Custom exceptions
├── db/
│   ├── session.py           # Async session management
│   ├── models/              # SQLAlchemy models
│   └── repositories/        # Data access layer
├── memory/
│   └── schemas/             # JSON-LD canonical records
├── graph/
│   ├── service.py           # Neo4j service
│   └── queries.py           # Cypher templates
├── storage/
│   ├── interface.py         # StorageService abstract
│   ├── supabase.py          # Supabase implementation
│   └── s3.py                # S3 implementation
├── extractors/
│   ├── person.py            # PersonExtractor
│   ├── event.py             # EventExtractor
│   └── fact.py              # FactExtractor
├── agents/
│   ├── base.py              # Base agent class
│   ├── ingest.py            # Data ingestion agent
│   └── retrieval.py         # RAG retrieval agent
├── query/
│   └── retriever.py         # Query retrieval for chat
├── services/
│   └── sync/                # Sync worker services
└── integrations/
    └── google/              # Gmail, Calendar APIs
```

## Architectural Patterns

### 1. Async Everything

All I/O operations use async/await. Never block the event loop.

```python
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

async def get_entities_by_user(session: AsyncSession, user_id: UUID) -> list[Entity]:
    result = await session.execute(
        select(Entity)
        .where(Entity.user_id == user_id)
        .order_by(Entity.created_at.desc())
    )
    return result.scalars().all()
```

### 2. Provenance-First Design

Every fact must have evidence linking it to source data.

```python
class Evidence(Base):
    fact_id: UUID          # What fact this proves
    source_id: UUID        # Where it came from
    excerpt: str           # Exact quote from source
    confidence: float      # 0-1 confidence score
```

### 3. User Isolation (RLS)

All data is scoped by user_id via Row Level Security:

```python
# Always filter by user_id
result = await session.execute(
    select(Entity).where(Entity.user_id == user_id)
)

# SQL RLS policy
# CREATE POLICY "Users can only see their own data"
# ON entities FOR ALL
# USING (user_id = auth.uid());
```

### 4. Dependency Injection

Use FastAPI's Depends() for session and auth:

```python
from fastapi import Depends, APIRouter
from backend.db.session import get_session
from backend.core.auth import get_current_user_id

router = APIRouter()

@router.get("/entities")
async def list_entities(
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    # Both session and user_id injected
    ...
```

### 5. Pydantic for Everything

Request/response schemas, settings, and memory records use Pydantic:

```python
from pydantic import BaseModel, Field

class EntityCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    entity_type: str
    metadata: dict | None = None

class EntityResponse(EntityCreate):
    id: UUID
    user_id: UUID
    created_at: datetime

    model_config = {"from_attributes": True}
```

## Core Domain Models

### User
Represents a person in the system (synced with Supabase Auth).

### Entity
People, places, projects, concepts extracted from user data.

### Relationship
Connections between entities (knows, works_at, etc.).

### Evidence
Proof linking facts to source data with excerpts.

### DataSource
Gmail, Calendar, Notes - origins of imported data.

### RawArtifact
Original source documents before processing.

### Embedding
Vector embeddings for semantic search.

## Memory Layer (JSON-LD)

Canonical records represent cognitive memory:

```python
from backend.memory.schemas import ClaimRecord

claim = ClaimRecord(
    user_id=str(user_id),
    claim_text="John works at Acme Corp",
    confidence=0.9,
    verification_status="verified",
)

# Serialize for storage
json_ld = claim.model_dump(by_alias=True)
# {"@context": "...", "@type": "ClaimRecord", "@id": "urn:..."}
```

**Key record types:**
- `EvidenceRecord` - Source evidence
- `ClaimRecord` - Factual claims
- `EpisodeRecord` - Events and experiences
- `PreferenceRecord` - User preferences
- `SemanticKnowledgeRecord` - Domain knowledge

**Detailed docs:** See `memory-schemas.md`

## Extractors

LLM-powered extraction from raw data to canonical records:

```python
from backend.extractors import PersonExtractor

extractor = PersonExtractor()
persons = await extractor.extract(user_id, contacts_data)
```

**Detailed docs:** See `extractors.md`

## Graph Service

Neo4j for relationship queries and vector search:

```python
from backend.graph import Neo4jService

graph = Neo4jService()
await graph.index_record(record, embedding)
results = await graph.vector_search(user_id, query_embedding, limit=10)
```

**Detailed docs:** See `graph-service.md`

## Storage Layer

Provider-agnostic storage for canonical JSON:

```python
from backend.storage import get_storage_service

storage = get_storage_service()
await storage.write_memory(user_id, "claim", record_id, data)
claim = await storage.read_memory(user_id, "claim", record_id, ClaimRecord)
```

**Detailed docs:** See `storage-layer.md`

## Testing Philosophy

Continuum uses pytest with async support:

```python
import pytest
from backend.db.models import Entity

@pytest.mark.asyncio
async def test_create_entity(db_session, test_user):
    entity = Entity(
        user_id=test_user.id,
        entity_type="person",
        canonical_name="Test Person",
    )
    db_session.add(entity)
    await db_session.commit()
    assert entity.id is not None
```

**Key fixtures:**
- `db_session` - Async database session with fresh tables
- `test_user` - Pre-created test user
- `authenticated_client` - TestClient with auth

**Detailed docs:** See `testing-patterns.md`

## Common Patterns

### API Error Handling

```python
from fastapi import HTTPException, status

@router.get("/entities/{entity_id}")
async def get_entity(
    entity_id: UUID,
    session: AsyncSession = Depends(get_session),
    user_id: UUID = Depends(get_current_user_id),
):
    entity = await session.get(Entity, entity_id)
    if not entity or entity.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Entity not found",
        )
    return entity
```

### Lazy Service Initialization

```python
class MyExtractor:
    def __init__(self, llm_provider=None, storage_service=None):
        self._llm = llm_provider
        self._storage = storage_service

    @property
    def llm(self):
        if self._llm is None:
            self._llm = get_llm_provider()
        return self._llm
```

### RAG with Citations

```python
async def chat(message: str, user_id: UUID):
    # Vector search for relevant facts
    context = await search_embeddings(message, user_id)
    # Generate response with citations
    response = await llm.chat(
        system=PROVENANCE_PROMPT,
        context=context,
    )
    return ChatResponse(message=response, citations=context.sources)
```

## File Naming Conventions

- Models: `backend/db/models/entity.py` → `Entity`
- Schemas: `backend/api/v1/schemas/entity.py` → `EntityCreate`, `EntityResponse`
- Extractors: `backend/extractors/person.py` → `PersonExtractor`
- Tests mirror source: `tests/test_api/test_entities.py`

## Further Reading

For specific patterns and implementations:

- Memory schemas → `memory-schemas.md`
- Extractors → `extractors.md`
- Graph service → `graph-service.md`
- Storage layer → `storage-layer.md`
- API development → `api-development.md`
- Database operations → `database-operations.md`
- Testing → `testing-patterns.md`
