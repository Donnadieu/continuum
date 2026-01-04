# Testing Patterns in Continuum

**Read this file when:** Writing pytest tests, testing API endpoints, testing
async code, mocking external services

This guide covers pytest patterns, async testing, fixtures, and
Continuum-specific testing conventions.

## Test Organization

Continuum uses pytest for all backend testing:

```
tests/
├── conftest.py              # Shared fixtures
├── test_api/                # API endpoint tests
│   ├── conftest.py          # API-specific fixtures
│   ├── test_auth.py
│   ├── test_chat.py
│   └── test_entities.py
├── test_agents/             # Agent tests
│   ├── test_ingest.py
│   └── test_retrieval.py
├── test_db/                 # Database tests
│   └── test_repositories.py
└── test_core/               # Core logic tests
    └── test_provenance.py
```

## Pytest Configuration

```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = "test_*.py"
python_functions = "test_*"
addopts = "-v --tb=short"
```

## Fixtures

### Database Fixtures

```python
# tests/conftest.py
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from backend.db.models.base import Base

TEST_DATABASE_URL = "postgresql+asyncpg://test:test@localhost:5432/continuum_test"


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    import asyncio
    loop = asyncio.new_event_loop()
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
async def session(engine):
    """Create database session for each test."""
    async_session = async_sessionmaker(engine, class_=AsyncSession)
    async with async_session() as session:
        yield session
        await session.rollback()
```

### Test Data Fixtures

```python
# tests/conftest.py
from uuid import uuid4
from backend.db.models import User, Entity


@pytest.fixture
async def test_user(session: AsyncSession) -> User:
    """Create a test user."""
    user = User(
        id=uuid4(),
        email="test@example.com",
        created_at=datetime.utcnow(),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@pytest.fixture
async def test_entity(session: AsyncSession, test_user: User) -> Entity:
    """Create a test entity."""
    entity = Entity(
        id=uuid4(),
        user_id=test_user.id,
        name="Test Entity",
        entity_type="person",
    )
    session.add(entity)
    await session.commit()
    await session.refresh(entity)
    return entity
```

### API Client Fixtures

```python
# tests/test_api/conftest.py
import pytest
from httpx import AsyncClient
from backend.main import app


@pytest.fixture
async def client():
    """Create async HTTP client."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def auth_headers(test_user: User) -> dict:
    """Create auth headers with JWT token."""
    token = create_test_token(test_user.id)
    return {"Authorization": f"Bearer {token}"}


def create_test_token(user_id: UUID) -> str:
    """Create a valid JWT for testing."""
    from jose import jwt
    from backend.config import settings

    return jwt.encode(
        {"sub": str(user_id), "aud": "authenticated"},
        settings.supabase_jwt_secret,
        algorithm="HS256",
    )
```

## Testing API Endpoints

### Basic Request Test

```python
# tests/test_api/test_entities.py
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_entities_empty(client: AsyncClient, auth_headers: dict):
    """Test listing entities when none exist."""
    response = await client.get("/api/v1/entities/", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_list_entities(
    client: AsyncClient,
    auth_headers: dict,
    test_entity: Entity,
):
    """Test listing entities returns created entities."""
    response = await client.get("/api/v1/entities/", headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Test Entity"
```

### Create Endpoint Test

```python
@pytest.mark.asyncio
async def test_create_entity(client: AsyncClient, auth_headers: dict):
    """Test creating a new entity."""
    response = await client.post(
        "/api/v1/entities/",
        json={
            "name": "New Person",
            "entity_type": "person",
            "metadata": {"role": "developer"},
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "New Person"
    assert data["entity_type"] == "person"
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_create_entity_validation_error(client: AsyncClient, auth_headers: dict):
    """Test validation error for invalid entity."""
    response = await client.post(
        "/api/v1/entities/",
        json={"name": ""},  # Empty name should fail
        headers=auth_headers,
    )

    assert response.status_code == 422
    assert "detail" in response.json()
```

### Authentication Tests

```python
@pytest.mark.asyncio
async def test_unauthorized_access(client: AsyncClient):
    """Test endpoints require authentication."""
    response = await client.get("/api/v1/entities/")

    assert response.status_code == 401
    assert "detail" in response.json()


@pytest.mark.asyncio
async def test_invalid_token(client: AsyncClient):
    """Test invalid token is rejected."""
    response = await client.get(
        "/api/v1/entities/",
        headers={"Authorization": "Bearer invalid_token"},
    )

    assert response.status_code == 401
```

### User Isolation Tests

```python
@pytest.mark.asyncio
async def test_user_isolation(
    client: AsyncClient,
    session: AsyncSession,
    auth_headers: dict,
):
    """Test users can only see their own data."""
    # Create entity for another user
    other_user = User(id=uuid4(), email="other@example.com")
    session.add(other_user)

    other_entity = Entity(
        user_id=other_user.id,
        name="Other Entity",
        entity_type="project",
    )
    session.add(other_entity)
    await session.commit()

    # Authenticated user should not see other user's entity
    response = await client.get("/api/v1/entities/", headers=auth_headers)

    assert response.status_code == 200
    entities = response.json()
    entity_ids = [e["id"] for e in entities]
    assert str(other_entity.id) not in entity_ids
```

## Testing Async Code

### Basic Async Test

```python
@pytest.mark.asyncio
async def test_async_function():
    """Test an async function."""
    result = await some_async_function()
    assert result == expected_value
```

### Testing with Async Context Manager

```python
@pytest.mark.asyncio
async def test_with_context_manager(session: AsyncSession):
    """Test code that uses context managers."""
    async with session.begin():
        # Create test data
        entity = Entity(name="Test", entity_type="person")
        session.add(entity)

    # Verify data was created
    result = await session.execute(select(Entity))
    assert len(result.scalars().all()) == 1
```

## Mocking External Services

### Mocking OpenAI

```python
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
async def test_create_embedding():
    """Test embedding creation with mocked OpenAI."""
    mock_response = AsyncMock()
    mock_response.data = [AsyncMock(embedding=[0.1] * 1536)]

    with patch("openai.AsyncOpenAI") as mock_client:
        mock_client.return_value.embeddings.create = AsyncMock(
            return_value=mock_response
        )

        from backend.agents.retrieval import create_embedding

        embedding = await create_embedding("test text")

        assert len(embedding) == 1536
        assert embedding[0] == 0.1
```

### Mocking Database Queries

```python
@pytest.mark.asyncio
async def test_with_mocked_session():
    """Test with mocked database session."""
    mock_session = AsyncMock()
    mock_result = AsyncMock()
    mock_result.scalars.return_value.all.return_value = [
        Entity(id=uuid4(), name="Mocked", entity_type="person")
    ]
    mock_session.execute.return_value = mock_result

    entities = await get_entities(mock_session, user_id=uuid4())

    assert len(entities) == 1
    assert entities[0].name == "Mocked"
```

### Mocking HTTP Requests

```python
from unittest.mock import patch


@pytest.mark.asyncio
async def test_external_api_call():
    """Test code that calls external APIs."""
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_get.return_value = AsyncMock(
            status_code=200,
            json=lambda: {"data": "mocked"},
        )

        result = await fetch_external_data()

        assert result["data"] == "mocked"
        mock_get.assert_called_once()
```

## Testing Database Operations

### Repository Tests

```python
# tests/test_db/test_repositories.py
@pytest.mark.asyncio
async def test_entity_repository_create(session: AsyncSession, test_user: User):
    """Test creating entity through repository."""
    from backend.db.repositories import EntityRepository

    repo = EntityRepository(session)
    entity = await repo.create(
        user_id=test_user.id,
        name="New Entity",
        entity_type="project",
    )

    assert entity.id is not None
    assert entity.name == "New Entity"


@pytest.mark.asyncio
async def test_entity_repository_search(
    session: AsyncSession,
    test_user: User,
    test_entity: Entity,
):
    """Test searching entities by name."""
    from backend.db.repositories import EntityRepository

    repo = EntityRepository(session)
    results = await repo.search_by_name(test_user.id, "Test")

    assert len(results) == 1
    assert results[0].id == test_entity.id
```

### Vector Search Tests

```python
@pytest.mark.asyncio
async def test_vector_similarity_search(
    session: AsyncSession,
    test_user: User,
):
    """Test vector similarity search."""
    # Create embeddings
    embedding1 = Embedding(
        user_id=test_user.id,
        content="Python programming",
        embedding=[0.1] * 1536,
    )
    embedding2 = Embedding(
        user_id=test_user.id,
        content="JavaScript development",
        embedding=[0.9] * 1536,
    )
    session.add_all([embedding1, embedding2])
    await session.commit()

    # Search for similar (closer to embedding1)
    query_embedding = [0.15] * 1536
    results = await search_similar(session, query_embedding, test_user.id, limit=1)

    assert len(results) == 1
    assert results[0].content == "Python programming"
```

## Testing Agents

### Retrieval Agent Test

```python
# tests/test_agents/test_retrieval.py
@pytest.mark.asyncio
async def test_retrieval_agent_query(
    session: AsyncSession,
    test_user: User,
):
    """Test RAG retrieval agent."""
    # Setup test data with embeddings
    # ...

    with patch("backend.agents.retrieval.create_embedding") as mock_embed:
        mock_embed.return_value = [0.1] * 1536

        with patch("backend.agents.retrieval.generate_response") as mock_llm:
            mock_llm.return_value = "The answer is 42."

            from backend.agents.retrieval import RetrievalAgent

            agent = RetrievalAgent(session, test_user.id)
            response, citations = await agent.query("What is the answer?")

            assert response == "The answer is 42."
            mock_embed.assert_called_once()
            mock_llm.assert_called_once()
```

## Fixtures Patterns

### Parametrized Fixtures

```python
@pytest.fixture(params=["person", "project", "place"])
def entity_type(request):
    """Parametrize tests with different entity types."""
    return request.param


@pytest.mark.asyncio
async def test_create_entity_types(
    client: AsyncClient,
    auth_headers: dict,
    entity_type: str,
):
    """Test creating different entity types."""
    response = await client.post(
        "/api/v1/entities/",
        json={"name": "Test", "entity_type": entity_type},
        headers=auth_headers,
    )

    assert response.status_code == 201
    assert response.json()["entity_type"] == entity_type
```

### Factory Fixtures

```python
@pytest.fixture
def entity_factory(session: AsyncSession, test_user: User):
    """Factory for creating test entities."""
    async def create(**kwargs):
        defaults = {
            "user_id": test_user.id,
            "name": f"Entity {uuid4().hex[:8]}",
            "entity_type": "person",
        }
        entity = Entity(**{**defaults, **kwargs})
        session.add(entity)
        await session.commit()
        await session.refresh(entity)
        return entity

    return create


@pytest.mark.asyncio
async def test_with_factory(entity_factory):
    """Test using entity factory."""
    entity1 = await entity_factory(name="Entity 1")
    entity2 = await entity_factory(name="Entity 2", entity_type="project")

    assert entity1.name == "Entity 1"
    assert entity2.entity_type == "project"
```

## Running Tests

### Command Line

```bash
# Run all tests
uv run pytest

# Run specific file
uv run pytest tests/test_api/test_entities.py

# Run specific test
uv run pytest tests/test_api/test_entities.py::test_create_entity

# Run with coverage
uv run pytest --cov=backend --cov-report=html

# Run with verbose output
uv run pytest -v

# Run only marked tests
uv run pytest -m "not slow"

# Run in parallel
uv run pytest -n auto
```

### Test Markers

```python
import pytest


@pytest.mark.slow
async def test_slow_operation():
    """Test that takes a long time."""
    pass


@pytest.mark.skip(reason="Not implemented yet")
async def test_future_feature():
    pass


@pytest.mark.parametrize("input,expected", [
    ("hello", "HELLO"),
    ("world", "WORLD"),
])
async def test_uppercase(input, expected):
    assert input.upper() == expected
```

## Best Practices

1. **One assertion per test** - Focus on testing one thing
2. **Descriptive test names** - `test_create_entity_returns_201_with_valid_data`
3. **Arrange-Act-Assert** - Clear structure in each test
4. **Use fixtures** - DRY test setup
5. **Mock external services** - Don't call real APIs in tests
6. **Test edge cases** - Empty inputs, invalid data, boundaries
7. **Test error paths** - Verify error handling works
8. **Keep tests fast** - Mock slow operations
9. **Isolate tests** - Each test should be independent
10. **Clean up** - Use fixtures with proper teardown

## Continuum-Specific Patterns

### Testing Provenance

```python
@pytest.mark.asyncio
async def test_fact_has_evidence(session: AsyncSession, test_user: User):
    """Test that facts are linked to evidence."""
    from backend.core.provenance import create_fact_with_evidence

    fact = await create_fact_with_evidence(
        session,
        user_id=test_user.id,
        claim="The sky is blue",
        source_excerpt="...the blue sky...",
        source_id=source.id,
    )

    assert fact.evidence is not None
    assert len(fact.evidence) > 0
    assert fact.evidence[0].excerpt == "...the blue sky..."
```

### Testing RAG Citations

```python
@pytest.mark.asyncio
async def test_chat_returns_citations(
    client: AsyncClient,
    auth_headers: dict,
    test_embedding: Embedding,
):
    """Test that chat responses include citations."""
    response = await client.post(
        "/api/v1/chat",
        json={"message": "Tell me about the project"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "citations" in data
    assert isinstance(data["citations"], list)
```
