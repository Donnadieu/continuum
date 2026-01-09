# Tests Module

pytest test suite with async support and shared fixtures.

## Quick Reference

- **Primary files**: `conftest.py` (fixtures), `test_*/` (test directories)
- **Depends on**: All backend modules (for testing)
- **Framework**: pytest + pytest-asyncio
- **Database**: PostgreSQL on port 5433 (docker-compose.test.yml)

## Key Patterns

- Use `@pytest.mark.asyncio` for async tests (auto mode enabled)
- Use `authenticated_client` fixture for API tests (includes auth + DB)
- Use `db_session` fixture for direct database tests
- Mock external services (OpenAI, Google APIs)
- Tests fail loudly when DB unavailable - no conditional skipping

## Entry Points

**Fixtures (conftest.py):**
- `db_session` - Async database session with fresh tables
- `test_user` - Pre-created test user in database
- `authenticated_client` - TestClient with auth + DB overrides
- `client` - Basic TestClient (no auth)
- `disable_rate_limiting` - Auto-disables rate limits
- `settings` - Test settings override

## Common Tasks

### Write an API test
```python
import pytest

@pytest.mark.asyncio
async def test_endpoint(authenticated_client, test_user):
    response = authenticated_client.get("/api/v1/entities")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
```

### Write a database test
```python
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

### Mock an external service
```python
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_with_mock_llm():
    mock_llm = AsyncMock()
    mock_llm.complete.return_value = '{"entities": []}'

    with patch('backend.agents.get_llm_provider', return_value=mock_llm):
        # Test code that uses LLM
```

## Running Tests

```bash
# All tests
uv run pytest

# Specific file
uv run pytest tests/test_api/test_endpoints.py

# With coverage
uv run pytest --cov=backend

# Verbose with print output
uv run pytest -v -s
```

## Pitfalls

- MUST use `authenticated_client` for protected endpoints (not `client`)
- Database is fresh for each test - no test interdependence
- Tests fail if PostgreSQL not running on port 5433
- Rate limiting is auto-disabled via fixture
- Don't import `app` directly - use fixtures

## Related

- `test_api/AGENTS.md` - API endpoint tests
- `test_db/AGENTS.md` - Database model tests
- `test_memory/AGENTS.md` - Memory schema tests
- `test_services/AGENTS.md` - Service tests
