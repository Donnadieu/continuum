# Sync Services Module

Data synchronization workers for Google integrations.

## Quick Reference

- **Primary files**: `__init__.py` (SyncWorker), `gmail_sync.py`, `calendar_sync.py`, `contacts_sync.py`
- **Depends on**: `integrations/google/`, `storage/`, `extractors/`, `db/repositories/`
- **Used by**: `api/v1/sync.py`, `api/v1/integrations.py`
- **Test location**: `tests/test_services/test_sync_worker.py`

## Key Patterns

- `SyncWorker` orchestrates full sync pipeline
- Individual sync services handle specific data types
- Raw data stored first, then extractors run
- Status tracked via `DataSourceRepository`
- All operations are async with proper error handling

## Entry Points

- `SyncWorker` - Main orchestrator for sync operations
- `GmailSyncService` - Gmail message synchronization
- `CalendarSyncService` - Calendar event synchronization
- `ContactsSyncService` - Contacts synchronization

## Common Tasks

### Trigger a full sync
```python
from backend.services.sync import SyncWorker

worker = SyncWorker(session, user_id)
await worker.sync_all()
```

### Sync specific source
```python
await worker.sync_source(data_source_id)
```

### Check sync status
```python
status = await worker.get_status(data_source_id)
# Returns: PENDING, SYNCING, COMPLETED, ERROR
```

## Pitfalls

- Sync operations can be long-running - consider background tasks
- Always update `DataSource.sync_status` on completion/error
- Rate limits apply to Google APIs - handle 429 errors
- Large mailboxes may need pagination and incremental sync

## Related

- `../AGENTS.md` - Services module overview
- `../../integrations/google/AGENTS.md` - Google API clients
- `../../extractors/AGENTS.md` - Entity extraction from raw data
- `../../storage/AGENTS.md` - Raw data storage
