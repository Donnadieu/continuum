# Storage Module

Provider-agnostic storage abstraction for canonical JSON records.

## Quick Reference

- **Primary files**: `interface.py`, `supabase.py`, `s3.py`
- **Depends on**: `memory/schemas/`
- **Used by**: `extractors/`, `graph/`, `api/v1/`
- **Test location**: `tests/test_storage/`

## Key Patterns

- Factory pattern: `get_storage_service()` returns configured provider
- All methods are async
- Path format: `users/{user_id}/memories/{type}/{id}.json`
- Supports Pydantic model deserialization on read
- Event logging is append-only

## Entry Points

- `get_storage_service()` - Factory returning configured StorageService
- `StorageService` - Abstract interface
- `SupabaseStorageService` - Supabase Storage implementation
- `S3StorageService` - AWS S3 implementation

## Common Tasks

### Write a memory record
```python
from backend.storage import get_storage_service

storage = get_storage_service()
await storage.write_memory(
    user_id=user_id,
    memory_type="claim",
    record_id=record_id,
    data=claim.model_dump(by_alias=True),
)
```

### Read with type validation
```python
from backend.memory import ClaimRecord

claim = await storage.read_memory(
    user_id=user_id,
    memory_type="claim",
    record_id=record_id,
    model_class=ClaimRecord,
)
```

### Export user data (GDPR)
```python
export_data = await storage.export_user_data(user_id)
```

## Pitfalls

- Always use `model_dump(by_alias=True)` for JSON-LD compliance
- Provider is configured via `STORAGE_PROVIDER` env var
- Raw data (Gmail, Calendar) uses different path: `users/{user_id}/raw/`
- Event logs go to `users/{user_id}/events/`

## Related

- `../memory/schemas/AGENTS.md` - Record definitions
- `../graph/AGENTS.md` - Indexes storage records
- `README.md` - Detailed API documentation
