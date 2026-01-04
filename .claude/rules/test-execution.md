# Test Execution Rule

Standard patterns for running tests in the Continuum project.

## Continuum Test Stack

### Backend Testing (Python)

- **Framework**: pytest + pytest-asyncio
- **Database**: PostgreSQL (test database or SQLite for unit tests)
- **Coverage**: pytest-cov
- **Linting**: ruff
- **Type checking**: mypy

### Frontend Testing

- **Framework**: Vitest (if configured)
- **Testing Library**: @testing-library/react
- **E2E**: Playwright (optional)

## Running Tests

### Backend Tests

From the project root:

```bash
# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v

# Run specific test file
uv run pytest tests/test_api/test_entities.py

# Run specific test function
uv run pytest tests/test_api/test_entities.py::test_create_entity

# Run tests matching pattern
uv run pytest -k "entity"

# Run with coverage report
uv run pytest --cov=backend --cov-report=html

# Run with coverage terminal output
uv run pytest --cov=backend --cov-report=term-missing
```

### Frontend Tests

From the `frontend/` directory:

```bash
# Run tests (if Vitest configured)
npm test

# Run tests in watch mode
npm run test:watch

# Run with coverage
npm run test:coverage
```

### Linting and Type Checking

```bash
# Python linting
uv run ruff check backend

# Python type checking
uv run mypy backend

# Fix linting issues
uv run ruff check backend --fix
```

## Test Isolation Requirements

### Backend Tests

- Each test should be independent and isolated
- Use fixtures for database session setup/teardown
- Roll back transactions after each test
- Mock external services (OpenAI, Google APIs)

### Test Fixtures (pytest)

Located in `tests/conftest.py`:

```python
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

@pytest.fixture
async def session(engine):
    """Create database session for each test."""
    async with async_session_maker() as session:
        yield session
        await session.rollback()

@pytest.fixture
async def test_user(session: AsyncSession):
    """Create a test user."""
    user = User(email="test@example.com")
    session.add(user)
    await session.commit()
    return user
```

## Coverage Requirements

Aim for reasonable coverage on:

- API endpoints (request/response handling)
- Core business logic (provenance, agents)
- Database operations (repositories)

## When to Run Tests

### During Development

- Run relevant test files while developing
- Use `-k` pattern matching for focused testing
- Run full suite before committing

### Before Committing

Always run the full test suite:

```bash
# Backend tests + linting + type checking
uv run pytest && uv run ruff check backend && uv run mypy backend
```

### In CI/CD Pipeline

Tests run automatically on:

- Pull request creation
- Push to feature branches
- Merge to main branch

## Test Execution Patterns

### For Agents Working on Code

When modifying code, agents should:

1. **Identify affected tests**: Determine which test files cover the modified code
2. **Run tests locally**: Execute relevant tests to verify changes
3. **Check for regressions**: Run related test files
4. **Fix failures**: Address any test failures before committing
5. **Add new tests**: Write tests for new functionality

### Test-First Development

For new features:

1. Write failing tests first
2. Implement feature to make tests pass
3. Refactor while keeping tests green
4. Run linting and type checking

### Debugging Failed Tests

```bash
# Run with full traceback
uv run pytest --tb=long

# Run with print statements visible
uv run pytest -s

# Run single test with debugging
uv run pytest tests/test_api.py::test_create -v -s

# Stop on first failure
uv run pytest -x
```

## Common Test Scenarios

### Backend Unit Tests

- Pydantic schema validation
- Utility functions
- Core business logic
- Agent logic (with mocked LLM)

### Backend Integration Tests

- API endpoint responses
- Database operations (CRUD)
- Authentication flows
- Vector similarity search

### Frontend Tests (if Vitest configured)

- Component rendering
- User interactions
- API call mocking
- Auth state management

## pytest Configuration

In `pyproject.toml`:

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = "test_*.py"
python_functions = "test_*"
addopts = "-v --tb=short"
```

## Important Notes

- **Never commit with failing tests**
- **Mock external services** (OpenAI, Google APIs) in tests
- **Use fixtures** for test data setup
- **Rollback transactions** after each test
- **Keep tests fast** by mocking I/O operations
- **Test error paths** not just happy paths

## Test Timeouts

- Unit tests: Default timeout (5 seconds)
- Integration tests: May need longer for async database operations
- API tests: 10 seconds for complex endpoints

Configure timeouts in pytest:

```python
@pytest.mark.timeout(30)
async def test_slow_operation():
    pass
```
