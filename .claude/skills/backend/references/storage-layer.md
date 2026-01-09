# Storage Layer for Continuum

**Read this file when:** Working with file storage, reading/writing canonical
records, handling raw sync data, or implementing GDPR exports

This document covers the provider-agnostic storage abstraction for persisting
canonical JSON records in Continuum.

## Overview

The storage layer:
- Abstracts Supabase Storage and S3 backends
- Stores canonical memory records as JSON files
- Handles raw sync data (Gmail, Calendar)
- Supports append-only event logging
- Provides GDPR data export

## StorageService Interface

```python
from abc import ABC, abstractmethod
from typing import TypeVar, Type
from pydantic import BaseModel

T = TypeVar('T', bound=BaseModel)

class StorageService(ABC):
    @abstractmethod
    async def write_memory(
        self,
        user_id: str,
        memory_type: str,
        record_id: str,
        data: dict,
    ) -> None:
        """Write a canonical memory record."""
        pass

    @abstractmethod
    async def read_memory(
        self,
        user_id: str,
        memory_type: str,
        record_id: str,
        model_class: Type[T] | None = None,
    ) -> T | dict:
        """Read a memory record, optionally deserializing to Pydantic model."""
        pass

    @abstractmethod
    async def list_memories(
        self,
        user_id: str,
        memory_type: str,
    ) -> list[str]:
        """List record IDs for a memory type."""
        pass

    @abstractmethod
    async def delete_memory(
        self,
        user_id: str,
        memory_type: str,
        record_id: str,
    ) -> None:
        """Delete a memory record."""
        pass

    @abstractmethod
    async def write_raw_data(
        self,
        user_id: str,
        data_type: str,
        artifact_id: str,
        data: dict,
    ) -> None:
        """Store raw sync data (Gmail, Calendar, etc.)."""
        pass

    @abstractmethod
    async def write_event_log(
        self,
        user_id: str,
        event_type: str,
        event_data: dict,
    ) -> None:
        """Append to event log (immutable audit trail)."""
        pass

    @abstractmethod
    async def export_user_data(
        self,
        user_id: str,
    ) -> dict:
        """Export all user data (GDPR compliance)."""
        pass
```

## Factory Function

Get the configured storage service:

```python
from backend.storage import get_storage_service

storage = get_storage_service()
# Returns SupabaseStorageService or S3StorageService based on env
```

## Storage Paths

### Memory Records
```
users/{user_id}/memories/{type}/{id}.json
```

Examples:
- `users/user123/memories/claim/abc123.json`
- `users/user123/memories/evidence/def456.json`
- `users/user123/memories/episode/ghi789.json`

### Raw Sync Data
```
users/{user_id}/raw/{type}/{id}.json
```

Examples:
- `users/user123/raw/google_gmail/msg_abc.json`
- `users/user123/raw/google_calendar/evt_xyz.json`
- `users/user123/raw/linkedin/profile.json`

### Event Logs
```
users/{user_id}/events/{type}/{timestamp}.json
```

Examples:
- `users/user123/events/sync/2024-01-15T10:30:00Z.json`
- `users/user123/events/extraction/2024-01-15T10:35:00Z.json`

## Common Operations

### Write a Memory Record

```python
from backend.storage import get_storage_service
from backend.memory.schemas import ClaimRecord

storage = get_storage_service()

claim = ClaimRecord(
    user_id="user123",
    claim_text="John works at Acme",
    confidence=0.9,
)

await storage.write_memory(
    user_id="user123",
    memory_type="claim",
    record_id=claim.record_id,
    data=claim.model_dump(by_alias=True),  # JSON-LD format
)
```

### Read with Type Validation

```python
from backend.memory.schemas import ClaimRecord

claim = await storage.read_memory(
    user_id="user123",
    memory_type="claim",
    record_id="abc123",
    model_class=ClaimRecord,  # Validates and returns typed object
)

# claim is now a ClaimRecord instance
print(claim.claim_text)
```

### Read as Raw Dict

```python
data = await storage.read_memory(
    user_id="user123",
    memory_type="claim",
    record_id="abc123",
    # No model_class = returns raw dict
)
```

### List Records

```python
record_ids = await storage.list_memories(
    user_id="user123",
    memory_type="claim",
)

for record_id in record_ids:
    claim = await storage.read_memory(
        user_id="user123",
        memory_type="claim",
        record_id=record_id,
        model_class=ClaimRecord,
    )
```

### Delete a Record

```python
await storage.delete_memory(
    user_id="user123",
    memory_type="claim",
    record_id="abc123",
)
```

### Store Raw Sync Data

```python
# From Gmail sync
await storage.write_raw_data(
    user_id="user123",
    data_type="google_gmail",
    artifact_id="msg_abc123",
    data={
        "id": "msg_abc123",
        "subject": "Meeting tomorrow",
        "body": "...",
        "sender": "john@example.com",
        "date": "2024-01-15T10:00:00Z",
    },
)
```

### Append to Event Log

```python
await storage.write_event_log(
    user_id="user123",
    event_type="sync",
    event_data={
        "source": "google_gmail",
        "records_processed": 150,
        "duration_seconds": 45,
        "status": "completed",
    },
)
```

### Export User Data (GDPR)

```python
export_data = await storage.export_user_data(user_id="user123")

# Returns all user data organized by type:
# {
#   "memories": {
#     "claim": [...],
#     "evidence": [...],
#   },
#   "raw": {
#     "google_gmail": [...],
#   },
#   "events": [...],
# }
```

## Provider Configuration

Set via environment variable:

```bash
STORAGE_PROVIDER=supabase  # or s3
```

### Supabase Configuration
```bash
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_SERVICE_KEY=...
SUPABASE_STORAGE_BUCKET=continuum-data
```

### S3 Configuration
```bash
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1
S3_BUCKET=continuum-data
```

## Supabase Implementation

```python
class SupabaseStorageService(StorageService):
    def __init__(self):
        self.client = create_client(
            os.getenv("SUPABASE_URL"),
            os.getenv("SUPABASE_SERVICE_KEY"),
        )
        self.bucket = os.getenv("SUPABASE_STORAGE_BUCKET")

    async def write_memory(
        self,
        user_id: str,
        memory_type: str,
        record_id: str,
        data: dict,
    ) -> None:
        path = f"users/{user_id}/memories/{memory_type}/{record_id}.json"
        content = json.dumps(data, indent=2)

        await self.client.storage.from_(self.bucket).upload(
            path,
            content.encode(),
            {"content-type": "application/json"},
        )
```

## Testing with Mock Storage

```python
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_with_mock_storage():
    mock_storage = AsyncMock()
    mock_storage.read_memory.return_value = {
        "@type": "ClaimRecord",
        "claim_text": "Test claim",
    }

    # Use mock in extractor
    extractor = ClaimExtractor(storage_service=mock_storage)
    ...

    mock_storage.write_memory.assert_called()
```

## Error Handling

```python
from backend.storage.exceptions import StorageNotFoundError, StorageError

try:
    record = await storage.read_memory(user_id, "claim", "missing-id")
except StorageNotFoundError:
    # Record doesn't exist
    record = None
except StorageError as e:
    # Storage backend error
    logger.error(f"Storage error: {e}")
    raise
```

## Pitfalls

1. **Always use `model_dump(by_alias=True)`** for JSON-LD compliance
2. **Provider is configured via env var** - check `STORAGE_PROVIDER`
3. **Raw data uses different path** - `users/{user_id}/raw/`
4. **Event logs are append-only** - use timestamps in path
5. **Export can be large** - consider streaming for large datasets

## Related Files

- `backend/storage/interface.py` - StorageService abstract class
- `backend/storage/supabase.py` - Supabase implementation
- `backend/storage/s3.py` - S3 implementation
- `backend/memory/schemas/` - Record definitions
- `backend/extractors/` - Uses storage for persisting records
