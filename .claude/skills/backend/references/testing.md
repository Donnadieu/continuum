# Testing Reference

Patterns for pytest testing in Continuum backend.

## Test Structure

```
tests/
├── conftest.py              # Shared fixtures
├── test_api/                # API route tests
│   ├── test_auth.py
│   ├── test_entities.py
│   └── test_chat.py
├── test_services/           # Service unit tests
│   ├── test_entity_service.py
│   └── test_sync_service.py
├── test_repositories/       # Repository tests
├── test_memory/             # Memory layer tests
└── test_integration/        # Integration tests
```

## Configuration

### pytest.ini / pyproject.toml

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = "test_*.py"
python_functions = "test_*"
addopts = "-v --tb=short"
filterwarnings = [
    "ignore::DeprecationWarning",
]
```

## Fixtures

### Database Session

```python
# tests/conftest.py
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from backend.db.base import Base
from backend.db.session import async_session_maker

TEST_DATABASE_URL = "postgresql+asyncpg://test:test@localhost:5432/test_db"

@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    import asyncio
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session")
async def engine():
    """Create test database engine."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

@pytest.fixture
async def db_session(engine):
    """Create database session with rollback."""
    async with async_session_maker(bind=engine) as session:
        yield session
        await session.rollback()
```

### Test User

```python
@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create test user."""
    user = User(
        id=uuid4(),
        email="test@example.com",
        created_at=datetime.utcnow(),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user
```

### Authenticated Client

```python
from httpx import AsyncClient
from backend.main import app

@pytest.fixture
async def client():
    """Create async HTTP client."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client

@pytest.fixture
async def auth_client(client: AsyncClient, test_user: User):
    """Create authenticated client."""
    # Mock JWT token
    token = create_test_token(test_user.id)
    client.headers["Authorization"] = f"Bearer {token}"
    return client
```

### Mock Services

```python
from unittest.mock import AsyncMock, MagicMock

@pytest.fixture
def mock_openai():
    """Mock OpenAI client."""
    mock = AsyncMock()
    mock.embeddings.create.return_value = MagicMock(
        data=[MagicMock(embedding=[0.1] * 1536)]
    )
    mock.chat.completions.create.return_value = MagicMock(
        choices=[MagicMock(message=MagicMock(content="Test response"))]
    )
    return mock

@pytest.fixture
def mock_memory_service():
    """Mock MemoryService."""
    mock = AsyncMock(spec=MemoryService)
    mock.semantic_search.return_value = []
    return mock
```

## Test Patterns

### API Route Tests

```python
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_get_entity_success(
    auth_client: AsyncClient,
    test_user: User,
    db_session: AsyncSession,
):
    # Arrange
    entity = Entity(user_id=test_user.id, name="Test Entity", entity_type="person")
    db_session.add(entity)
    await db_session.commit()

    # Act
    response = await auth_client.get(f"/api/v1/entities/{entity.id}")

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Entity"
    assert data["entity_type"] == "person"

@pytest.mark.asyncio
async def test_get_entity_not_found(auth_client: AsyncClient):
    response = await auth_client.get(f"/api/v1/entities/{uuid4()}")
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_get_entity_unauthorized(client: AsyncClient):
    response = await client.get(f"/api/v1/entities/{uuid4()}")
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_create_entity(auth_client: AsyncClient, test_user: User):
    response = await auth_client.post(
        "/api/v1/entities",
        json={"name": "New Entity", "entity_type": "person"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "New Entity"
    assert "id" in data
```

### Service Unit Tests

```python
import pytest
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_entity_service_get_entity(mock_repository, mock_memory_service):
    # Arrange
    user_id = uuid4()
    entity = Entity(id=uuid4(), user_id=user_id, name="Test")
    mock_repository.get_by_id.return_value = entity
    service = EntityService(mock_repository, mock_memory_service)

    # Act
    result = await service.get_entity(entity.id, user_id)

    # Assert
    assert result == entity
    mock_repository.get_by_id.assert_called_once_with(entity.id)

@pytest.mark.asyncio
async def test_entity_service_get_entity_wrong_user(mock_repository, mock_memory_service):
    # Arrange
    entity = Entity(id=uuid4(), user_id=uuid4(), name="Test")
    mock_repository.get_by_id.return_value = entity
    service = EntityService(mock_repository, mock_memory_service)

    # Act - different user
    result = await service.get_entity(entity.id, uuid4())

    # Assert - should return None for user isolation
    assert result is None

@pytest.mark.asyncio
async def test_entity_service_create_with_indexing(mock_repository, mock_memory_service):
    # Arrange
    user_id = uuid4()
    created_entity = Entity(id=uuid4(), user_id=user_id, name="Test")
    mock_repository.create.return_value = created_entity
    service = EntityService(mock_repository, mock_memory_service)

    # Act
    result = await service.create_entity(
        user_id,
        EntityCreate(name="Test", entity_type="person"),
    )

    # Assert
    assert result == created_entity
    mock_memory_service.index_entity.assert_called_once_with(created_entity)
```

### Repository Tests

```python
@pytest.mark.asyncio
async def test_repository_get_by_user(db_session: AsyncSession, test_user: User):
    # Arrange
    entities = [
        Entity(user_id=test_user.id, name=f"Entity {i}", entity_type="person")
        for i in range(3)
    ]
    db_session.add_all(entities)
    await db_session.commit()
    repo = EntityRepository(db_session)

    # Act
    result = await repo.get_by_user(test_user.id)

    # Assert
    assert len(result) == 3
    assert all(e.user_id == test_user.id for e in result)

@pytest.mark.asyncio
async def test_repository_search_by_name(db_session: AsyncSession, test_user: User):
    # Arrange
    entity = Entity(user_id=test_user.id, name="John Smith", entity_type="person")
    db_session.add(entity)
    await db_session.commit()
    repo = EntityRepository(db_session)

    # Act
    result = await repo.search_by_name(test_user.id, "john")

    # Assert
    assert len(result) == 1
    assert result[0].name == "John Smith"
```

### Mocking External Services

```python
@pytest.fixture
def mock_google_client(monkeypatch):
    """Mock Google API client."""
    mock = AsyncMock()
    mock.get_user_info.return_value = {
        "email": "test@gmail.com",
        "name": "Test User",
    }
    mock.list_messages.return_value = [
        {"id": "msg1", "snippet": "Test message"},
    ]
    monkeypatch.setattr("backend.integrations.google.client", mock)
    return mock

@pytest.mark.asyncio
async def test_sync_gmail(mock_google_client, sync_service, test_user):
    await sync_service.sync_gmail(test_user.id)
    mock_google_client.list_messages.assert_called_once()
```

### Testing Async Generators

```python
@pytest.mark.asyncio
async def test_stream_chat_response(chat_service, mock_openai):
    # Arrange
    async def mock_stream():
        for chunk in ["Hello", " ", "world"]:
            yield MagicMock(choices=[MagicMock(delta=MagicMock(content=chunk))])

    mock_openai.chat.completions.create.return_value = mock_stream()

    # Act
    chunks = []
    async for chunk in chat_service.stream_response("Test prompt"):
        chunks.append(chunk)

    # Assert
    assert "".join(chunks) == "Hello world"
```

## Running Tests

```bash
# Run all tests
uv run pytest

# Run specific file
uv run pytest tests/test_api/test_entities.py

# Run specific test
uv run pytest tests/test_api/test_entities.py::test_get_entity_success

# Run with coverage
uv run pytest --cov=backend --cov-report=html

# Run with verbose output
uv run pytest -v

# Stop on first failure
uv run pytest -x

# Run tests matching pattern
uv run pytest -k "entity"

# Show print statements
uv run pytest -s
```

## Best Practices

1. **Isolate tests** - Each test should be independent
2. **Use fixtures** - Share setup code through fixtures
3. **Mock external services** - Don't call real APIs in tests
4. **Test error paths** - Cover failure scenarios
5. **Use meaningful names** - `test_<action>_<condition>_<expected>`
6. **Rollback transactions** - Clean up after each test
7. **Avoid sleep** - Use async patterns instead of time.sleep
