# Memory Service

Unified interface for memory operations, wrapping Storage + Neo4j.

## Overview

The `MemoryService` is the primary entry point for all memory operations in Continuum. It provides a single interface for API endpoints and workers to interact with canonical memory records.

**Key principles:**

- **Storage is the source of truth**: All data is persisted to Supabase Storage as JSON files
- **Neo4j is optional**: Graph features degrade gracefully when Neo4j is unavailable
- **User isolation**: All operations are scoped by `user_id`

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      API / Workers                          │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                    MemoryService                            │
│  - save_person()     - semantic_search()                    │
│  - save_episode()    - query_persons_by_name()              │
│  - save_relationship()  - rebuild_index()                   │
│  - save_evidence()                                          │
└─────────────────────────┬───────────────────────────────────┘
                          │
          ┌───────────────┴───────────────┐
          ▼                               ▼
┌─────────────────────┐       ┌─────────────────────┐
│  Supabase Storage   │       │    Neo4j (optional) │
│  (Source of Truth)  │       │    (Search Index)   │
│                     │       │                     │
│  JSON files per     │       │  Nodes + vectors    │
│  memory type        │       │  for fast queries   │
└─────────────────────┘       └─────────────────────┘
```

## Quick Start

```python
from backend.memory.service import get_memory_service
from backend.memory.schemas.person import PersonRecord

# Get service instance (uses default storage, graph optional)
memory_service = get_memory_service()

# Save a person record
person = PersonRecord.create(
    user_id=user_id,
    canonical_name="John Smith",
    emails=["john@example.com"]
)
await memory_service.save_person(user_id, person)

# Query by name (uses Neo4j if available)
results = await memory_service.query_persons_by_name(user_id, "John")
```

## API Reference

### Person Operations

#### `save_person(user_id, person) -> str`

Save a person record to Storage and index in Neo4j.

```python
person = PersonRecord.create(
    user_id=user_id,
    canonical_name="Jane Doe",
    emails=["jane@company.com"],
    current_company="Acme Inc",
    current_title="Engineer"
)
urn = await memory_service.save_person(user_id, person)
# -> "urn:continuum:person:abc123:def456"
```

#### `get_person(user_id, person_id) -> PersonRecord | None`

Retrieve a person by URN or UUID.

```python
person = await memory_service.get_person(user_id, "urn:continuum:person:...")
# or
person = await memory_service.get_person(user_id, "def456")
```

#### `list_persons(user_id) -> list[PersonRecord]`

List all persons for a user.

```python
persons = await memory_service.list_persons(user_id)
```

#### `query_persons_by_name(user_id, name) -> list[PersonRecord]`

Search persons by name using Neo4j (case-insensitive partial match).

```python
# Searches canonical_name and aliases
results = await memory_service.query_persons_by_name(user_id, "john")
```

**Note:** Returns empty list if Neo4j unavailable (graceful degradation).

### Episode Operations

#### `save_episode(user_id, episode) -> str`

Save an episode record (event, meeting, interaction).

```python
episode = EpisodeRecord.create(
    user_id=user_id,
    summary="Team standup meeting",
    event_type=EventType.MEETING,
    occurred_at=datetime.now(UTC)
)
await memory_service.save_episode(user_id, episode)
```

#### `get_episode(user_id, episode_id) -> EpisodeRecord | None`

Retrieve an episode by URN or UUID.

#### `list_episodes(user_id) -> list[EpisodeRecord]`

List all episodes for a user.

### Relationship Operations

#### `save_relationship(user_id, relationship) -> str`

Save a relationship between the user and a person.

```python
rel = RelationshipRecord.create(
    user_id=user_id,
    person_id=person.id,  # URN of related person
    relationship_type=RelationshipType.COLLEAGUE,
    relationship_subtype=RelationshipSubtype.PEER
)
await memory_service.save_relationship(user_id, rel)
```

#### `get_relationships_for_person(user_id, person_id) -> list[RelationshipRecord]`

Get all relationships where `person_ref` matches the given person.

### Evidence Operations

#### `save_evidence(user_id, evidence) -> str`

Save an evidence record tracking provenance.

```python
evidence = EvidenceRecord.create(
    user_id=user_id,
    source_type="email",
    source_integration="gmail",
    source_id="msg_abc123",
    extracted_text="John mentioned the project deadline",
    confidence=0.85
)
await memory_service.save_evidence(user_id, evidence)
```

#### `get_evidence(user_id, evidence_id) -> EvidenceRecord | None`

Retrieve evidence by URN or UUID.

#### `list_evidence(user_id) -> list[EvidenceRecord]`

List all evidence for a user.

#### `get_evidence_for_artifact(user_id, artifact_id) -> list[EvidenceRecord]`

Get all evidence derived from a specific artifact (email, calendar event, etc.).

### Search Operations

#### `semantic_search(user_id, query_embedding, limit, score_threshold) -> list[dict]`

Vector similarity search using Neo4j.

```python
# First, get embedding for query
embedding = await get_embedding("project deadline")

# Search for similar records
results = await memory_service.semantic_search(
    user_id=user_id,
    query_embedding=embedding,
    limit=10,
    score_threshold=0.7
)
```

**Note:** Returns empty list if Neo4j unavailable.

### Index Operations

#### `rebuild_index(user_id) -> int`

Rebuild Neo4j index from Storage for a user.

```python
# Useful for recovery or initial index building
count = await memory_service.rebuild_index(user_id)
print(f"Indexed {count} records")
```

This reads all canonical records from Storage and reindexes them in Neo4j.

## Graceful Degradation

When Neo4j is unavailable:

| Method | Behavior |
|--------|----------|
| `save_*()` | Writes to Storage only (no indexing) |
| `get_*()` | Works normally (reads from Storage) |
| `list_*()` | Works normally (lists from Storage) |
| `query_persons_by_name()` | Returns empty list with warning |
| `semantic_search()` | Returns empty list with warning |
| `rebuild_index()` | Returns 0 with warning |

All degradation is logged at WARNING level.

## Storage Paths

Records are stored in Supabase Storage at:

```
users/{user_id}/memories/{type}/{record_id}.json
```

| Record Type | Path Pattern |
|-------------|--------------|
| PersonRecord | `users/{user_id}/memories/person/{id}.json` |
| EpisodeRecord | `users/{user_id}/memories/episode/{id}.json` |
| RelationshipRecord | `users/{user_id}/memories/relationship/{id}.json` |
| EvidenceRecord | `users/{user_id}/memories/evidence/{id}.json` |

## Dependency Injection

For FastAPI endpoints, use the `get_memory_service` dependency:

```python
from backend.dependencies import get_memory_service

@router.get("/entities")
async def list_entities(
    memory_service: MemoryService = Depends(get_memory_service)
):
    persons = await memory_service.list_persons(user_id)
    return persons
```

## Testing

Mock the MemoryService in tests:

```python
from unittest.mock import MagicMock, AsyncMock

@pytest.fixture
def mock_memory_service():
    service = MagicMock(spec=MemoryService)
    service.list_persons = AsyncMock(return_value=[])
    service.get_person = AsyncMock(return_value=None)
    service.semantic_search = AsyncMock(return_value=[])
    return service

def test_list_entities(mock_memory_service):
    app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
    try:
        response = client.get("/api/v1/entities")
        assert response.status_code == 200
    finally:
        app.dependency_overrides.clear()
```

## Related Documentation

- [`backend/storage/README.md`](../storage/README.md) - Storage abstraction layer
- [`backend/graph/README.md`](../graph/README.md) - Neo4j graph service
- [`backend/memory/schemas/README.md`](schemas/README.md) - Canonical record schemas
