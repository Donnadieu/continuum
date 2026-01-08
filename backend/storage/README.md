# Storage Service

Provider-agnostic storage abstraction for canonical JSON files.

## Overview

This module provides a unified interface for storing canonical memory records, raw sync data, and event logs. It supports multiple storage backends with a consistent API.

## Supported Providers

- **Supabase Storage**: Default, uses Supabase's object storage
- **AWS S3**: For S3-compatible storage backends

Configure via environment variable:
```bash
STORAGE_PROVIDER=supabase  # or 's3'
STORAGE_BUCKET=canonical   # bucket name
```

## Storage Interface (`interface.py`)

### Core Methods

#### Write Memory
```python
path = await storage.write_memory(user_id, "claim", record_id, claim_record)
# -> "users/{user_id}/memories/claim/{record_id}.json"
```

#### Read Memory
```python
record = await storage.read_memory(user_id, "claim", record_id, ClaimRecord)
# Returns ClaimRecord or None if not found
```

#### List Memories
```python
ids = await storage.list_memories(user_id, "claim")
# Returns list of UUIDs
```

#### Delete Memory
```python
deleted = await storage.delete_memory(user_id, "claim", record_id)
# Returns True if deleted, False if not found
```

### Raw Data Storage

For storing unprocessed data from external sources:

```python
await storage.write_raw_data(user_id, "email", "msg_123abc", raw_email_dict)
# -> "users/{user_id}/raw/email/msg_123abc.json"
```

### Event Logging

Append-only event logs for audit trails:

```python
await storage.write_event_log(user_id, "sync_completed", event_data)
# -> "users/{user_id}/events/sync_completed/{timestamp}.json"
```

### GDPR Data Export

Export all user data for compliance:

```python
async for path, content in storage.export_user_data(user_id):
    # Write to zip file or send to user
    pass
```

## Path Patterns

| Data Type | Path Pattern |
|-----------|--------------|
| Memories | `users/{user_id}/memories/{type}/{id}.json` |
| Raw Data | `users/{user_id}/raw/{type}/{id}.json` |
| Events | `users/{user_id}/events/{type}/{timestamp}.json` |

## Factory Function

```python
from backend.storage.interface import get_storage_service

storage = get_storage_service()
# Returns configured SupabaseStorageService or S3StorageService
```

## Error Handling

```python
from backend.storage.interface import StorageError

try:
    await storage.write_memory(...)
except StorageError as e:
    print(f"Operation {e.operation} failed: {e.message}")
    print(f"Path: {e.path}")
```

## Usage Example

```python
from backend.storage.interface import get_storage_service
from backend.memory.schemas.claim import ClaimRecord
from uuid import uuid4

async def save_claim(user_id: UUID, claim: ClaimRecord):
    storage = get_storage_service()
    claim_id = uuid4()

    path = await storage.write_memory(
        user_id=user_id,
        memory_type="claim",
        memory_id=claim_id,
        data=claim
    )

    return claim_id, path
```
