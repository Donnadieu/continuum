# API Schemas Module

Pydantic request/response models for API validation.

## Quick Reference

- **Primary files**: `chat.py`, `entities.py`, `sync.py`, `memory.py`, `common.py`
- **Depends on**: Pydantic, `db/models/` (for ORM mapping)
- **Used by**: `api/v1/` endpoints
- **Test location**: `tests/api/v1/`

## Key Patterns

- Use `model_config = ConfigDict(from_attributes=True)` for ORM compatibility
- Request schemas: validation with `Field(..., min_length=1)` etc.
- Response schemas: match database model fields
- Common schemas in `common.py` (pagination, error responses)
- UUID fields use Python's `UUID` type

## Entry Points

**Request Schemas:**
- `ChatRequest` - Chat message input
- `SyncRequest` - Sync trigger request
- `ExportRequest` - Data export request

**Response Schemas:**
- `ChatResponse` - Chat response with citations
- `EntityResponse` - Entity with aliases and relationships
- `ConversationResponse` - Chat conversation with messages
- `PaginationMetadata` - Pagination info for lists

## Common Tasks

### Create a request schema
```python
from pydantic import BaseModel, Field
from uuid import UUID

class MyRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    optional_id: UUID | None = None
```

### Create a response schema with ORM mapping
```python
from pydantic import BaseModel, ConfigDict

class MyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    created_at: datetime
```

### Add pagination
```python
from backend.api.v1.schemas.common import PaginationMetadata

class MyListResponse(BaseModel):
    items: list[MyResponse]
    pagination: PaginationMetadata
```

## Pitfalls

- Use `ConfigDict(from_attributes=True)` NOT `class Config:`
- Don't use `json_encoders` - use `@field_serializer` instead
- Response schemas should match what endpoints actually return
- Validation errors return 422 with detailed field errors

## Related

- `../AGENTS.md` - API endpoint definitions
- `../../../db/models/AGENTS.md` - ORM models these map to
- `../../../memory/schemas/AGENTS.md` - Canonical record schemas (different purpose)
