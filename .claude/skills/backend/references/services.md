# Services Reference

Patterns for service layer implementation in Continuum.

## Service Structure

Services contain business logic and orchestrate operations across repositories,
external services, and the memory layer.

```python
from backend.db.repositories.entity_repository import EntityRepository
from backend.memory.service import MemoryService

class EntityService:
    """Service for entity operations."""

    def __init__(
        self,
        repository: EntityRepository,
        memory_service: MemoryService,
    ):
        self.repository = repository
        self.memory_service = memory_service
```

## Dependency Injection

### Service Factory

```python
from backend.db.session import get_session
from backend.memory.service import get_memory_service

async def get_entity_service(
    session: AsyncSession = Depends(get_db_session),
    memory_service: MemoryService = Depends(get_memory_service),
) -> EntityService:
    return EntityService(
        repository=EntityRepository(session),
        memory_service=memory_service,
    )
```

### Usage in Routes

```python
@router.get("/{entity_id}")
async def get_entity(
    entity_id: UUID,
    user: User = Depends(get_current_user),
    service: EntityService = Depends(get_entity_service),
) -> EntityResponse:
    return await service.get_entity(entity_id, user.id)
```

## Common Patterns

### User Isolation

Always verify user ownership:

```python
async def get_entity(self, entity_id: UUID, user_id: UUID) -> Entity | None:
    entity = await self.repository.get_by_id(entity_id)
    if entity and entity.user_id != user_id:
        return None  # Don't leak existence
    return entity

async def update_entity(
    self, entity_id: UUID, user_id: UUID, data: EntityUpdate
) -> Entity:
    entity = await self.get_entity(entity_id, user_id)
    if not entity:
        raise EntityNotFoundError(entity_id)

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(entity, field, value)

    return await self.repository.update(entity)
```

### Error Handling

Define custom exceptions:

```python
class ServiceError(Exception):
    """Base service error."""
    pass

class EntityNotFoundError(ServiceError):
    def __init__(self, entity_id: UUID):
        self.entity_id = entity_id
        super().__init__(f"Entity {entity_id} not found")

class DuplicateEntityError(ServiceError):
    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Entity '{name}' already exists")
```

Use in services:

```python
async def create_entity(self, user_id: UUID, data: EntityCreate) -> Entity:
    # Check for duplicates
    existing = await self.repository.find_by_name(user_id, data.name)
    if existing:
        raise DuplicateEntityError(data.name)

    entity = Entity(
        user_id=user_id,
        name=data.name,
        entity_type=data.entity_type,
    )
    return await self.repository.create(entity)
```

### Orchestration

Coordinate multiple operations:

```python
async def merge_entities(
    self,
    user_id: UUID,
    source_id: UUID,
    target_id: UUID,
) -> Entity:
    """Merge source entity into target."""
    source = await self.get_entity(source_id, user_id)
    target = await self.get_entity(target_id, user_id)

    if not source or not target:
        raise EntityNotFoundError(source_id if not source else target_id)

    # Move evidence to target
    await self.repository.transfer_evidence(source_id, target_id)

    # Update confidence based on combined evidence
    target.confidence = await self._calculate_merged_confidence(source, target)

    # Update graph relationships
    await self.memory_service.merge_graph_nodes(source_id, target_id)

    # Delete source
    await self.repository.delete(source_id)

    return await self.repository.update(target)
```

### Async Operations

All I/O must be async:

```python
async def enrich_entity(self, entity_id: UUID, user_id: UUID) -> Entity:
    entity = await self.get_entity(entity_id, user_id)
    if not entity:
        raise EntityNotFoundError(entity_id)

    # Parallel async operations
    embedding, related = await asyncio.gather(
        self.ai_service.get_embedding(entity.name),
        self.memory_service.find_related(user_id, entity.name),
    )

    entity.embedding = embedding
    entity.related_ids = [r.id for r in related]

    return await self.repository.update(entity)
```

## Service Patterns

### CRUD Service

```python
class CRUDService(Generic[T, CreateSchema, UpdateSchema]):
    def __init__(self, repository: BaseRepository[T]):
        self.repository = repository

    async def get(self, id: UUID, user_id: UUID) -> T | None:
        item = await self.repository.get_by_id(id)
        if item and item.user_id != user_id:
            return None
        return item

    async def list(
        self, user_id: UUID, limit: int = 50, offset: int = 0
    ) -> list[T]:
        return await self.repository.get_by_user(user_id, limit, offset)

    async def create(self, user_id: UUID, data: CreateSchema) -> T:
        item = self.repository.model(user_id=user_id, **data.model_dump())
        return await self.repository.create(item)

    async def update(self, id: UUID, user_id: UUID, data: UpdateSchema) -> T:
        item = await self.get(id, user_id)
        if not item:
            raise NotFoundError(id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(item, field, value)
        return await self.repository.update(item)

    async def delete(self, id: UUID, user_id: UUID) -> bool:
        item = await self.get(id, user_id)
        if not item:
            return False
        return await self.repository.delete(id)
```

### Event-Driven Service

```python
class SyncService:
    def __init__(
        self,
        repository: DataSourceRepository,
        worker: BackgroundWorker,
    ):
        self.repository = repository
        self.worker = worker

    async def trigger_sync(self, user_id: UUID, source_type: str) -> str:
        """Trigger async sync and return task ID."""
        source = await self.repository.get_by_type(user_id, source_type)
        if not source:
            raise SourceNotFoundError(source_type)

        # Update status
        source.sync_status = "pending"
        await self.repository.update(source)

        # Queue background task
        task_id = await self.worker.submit(
            "sync.process",
            user_id=str(user_id),
            source_type=source_type,
        )

        return task_id

    async def get_sync_status(self, user_id: UUID, source_type: str) -> dict:
        source = await self.repository.get_by_type(user_id, source_type)
        return {
            "status": source.sync_status,
            "last_sync": source.last_sync_at,
            "error": source.sync_error,
        }
```

### Caching Service

```python
from functools import lru_cache
from datetime import timedelta

class CachedEntityService:
    def __init__(self, repository: EntityRepository, cache: CacheService):
        self.repository = repository
        self.cache = cache

    async def get_entity(self, entity_id: UUID, user_id: UUID) -> Entity | None:
        cache_key = f"entity:{entity_id}"

        # Try cache first
        cached = await self.cache.get(cache_key)
        if cached:
            entity = Entity.model_validate_json(cached)
            if entity.user_id == user_id:
                return entity

        # Fetch from database
        entity = await self.repository.get_by_id(entity_id)
        if entity and entity.user_id == user_id:
            await self.cache.set(
                cache_key,
                entity.model_dump_json(),
                ttl=timedelta(minutes=5),
            )
            return entity

        return None

    async def invalidate(self, entity_id: UUID) -> None:
        await self.cache.delete(f"entity:{entity_id}")
```

## Testing Services

```python
import pytest
from unittest.mock import AsyncMock

@pytest.fixture
def mock_repository():
    return AsyncMock(spec=EntityRepository)

@pytest.fixture
def mock_memory_service():
    return AsyncMock(spec=MemoryService)

@pytest.fixture
def entity_service(mock_repository, mock_memory_service):
    return EntityService(mock_repository, mock_memory_service)

@pytest.mark.asyncio
async def test_get_entity_returns_none_for_wrong_user(entity_service, mock_repository):
    entity = Entity(id=uuid4(), user_id=uuid4(), name="Test")
    mock_repository.get_by_id.return_value = entity

    result = await entity_service.get_entity(entity.id, uuid4())  # Different user

    assert result is None
    mock_repository.get_by_id.assert_called_once_with(entity.id)
```
