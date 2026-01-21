# API v1 Module

FastAPI REST endpoints for all Continuum functionality.

## Quick Reference

- **Primary files**: `chat.py`, `entities.py`, `integrations.py`, `sync.py`, `memory.py` (facade), `export.py`
- **Memory modules**: `memory_stats.py`, `memory_people.py`, `memory_people_verify.py`, `memory_episodes.py`, `memory_helpers.py`
- **Depends on**: `db/`, `services/`, `query/`, `core/`, `schemas/`
- **Used by**: Frontend, external clients
- **Test location**: `tests/test_api/`, `tests/api/v1/`

## Key Patterns

- All routes require authentication via `Depends(get_current_user)`
- Use Pydantic schemas from `schemas/` for request/response
- Async handlers with `AsyncSession` dependency injection
- HTTP exceptions use `HTTPException` with appropriate status codes
- Rate limiting via slowapi middleware (auto-disabled in tests)
- User isolation: always filter by `current_user.id`

## Entry Points

**Core Endpoints:**
- `POST /api/v1/chat` - Send chat message with RAG
- `GET /api/v1/entities` - List user entities
- `GET /api/v1/memory/{type}` - Get memory records

**Integration Endpoints:**
- `GET /api/v1/integrations` - List data sources
- `POST /api/v1/integrations/google/callback` - OAuth callback
- `POST /api/v1/sync` - Trigger manual sync

**Data Export:**
- `POST /api/v1/export` - GDPR data export

## Common Tasks

### Add a new endpoint
```python
from fastapi import APIRouter, Depends
from backend.dependencies import get_current_user, get_db_session

router = APIRouter()

@router.post("/new-endpoint", response_model=ResponseSchema)
async def new_endpoint(
    request: RequestSchema,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    # Always use current_user.id for user_id
    return ResponseSchema(...)
```

### Return paginated list
```python
from backend.api.v1.schemas.common import PaginatedResponse

@router.get("/items", response_model=PaginatedResponse[ItemSchema])
async def list_items(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    ...
):
```

## Pitfalls

- NEVER accept `user_id` from request body - always use `current_user.id`
- Test with `authenticated_client` fixture, not `client`
- Memory endpoints use canonical storage, not database
- Memory module is split into sub-modules - share dependencies via `memory_helpers.py` to ensure test mocking works
- Rate limiting is disabled in tests via `disable_rate_limiting` fixture

## Related

- `schemas/AGENTS.md` - Request/response schemas
- `../../db/repositories/AGENTS.md` - Data access layer
- `../../query/AGENTS.md` - RAG for chat endpoint
- `../../services/sync/AGENTS.md` - Sync operations
