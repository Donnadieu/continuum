# Service Tests

Tests for business logic services (sync workers, etc.).

## Quick Reference

- **Primary files**: `test_sync_worker.py`
- **Tests**: `backend/services/sync/`
- **Fixtures needed**: `db_session`, `test_user`, mocked external services

## Key Patterns

- Mock external APIs (Google, OpenAI) - never hit real services
- Use `AsyncMock` for async service methods
- Test orchestration logic, not individual API calls
- Verify correct status updates to database
- Test error handling and recovery

## Common Tasks

### Test with mocked Google API
```python
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_sync_gmail(db_session, test_user):
    mock_gmail = AsyncMock()
    mock_gmail.fetch_messages.return_value = [
        {"id": "msg1", "subject": "Test", "body": "Content"}
    ]

    with patch('backend.services.sync.get_gmail_sync_service', return_value=mock_gmail):
        worker = SyncWorker(db_session, test_user.id)
        await worker.sync_gmail(data_source_id)

        mock_gmail.fetch_messages.assert_called_once()
```

### Test status updates
```python
@pytest.mark.asyncio
async def test_sync_updates_status(db_session, test_user):
    # Setup data source
    data_source = DataSource(
        user_id=test_user.id,
        source_type=DataSourceType.GOOGLE_GMAIL,
        sync_status=SyncStatus.PENDING,
    )
    db_session.add(data_source)
    await db_session.commit()

    # Run sync with mocks
    with patch(...):
        worker = SyncWorker(db_session, test_user.id)
        await worker.sync_source(data_source.id)

    # Verify status update
    await db_session.refresh(data_source)
    assert data_source.sync_status == SyncStatus.COMPLETED
```

### Test error handling
```python
@pytest.mark.asyncio
async def test_sync_handles_api_error(db_session, test_user):
    mock_gmail = AsyncMock()
    mock_gmail.fetch_messages.side_effect = GmailSyncError("API failed")

    with patch('backend.services.sync.get_gmail_sync_service', return_value=mock_gmail):
        worker = SyncWorker(db_session, test_user.id)

        # Should not raise - should handle gracefully
        await worker.sync_gmail(data_source_id)

        # Status should be ERROR
        await db_session.refresh(data_source)
        assert data_source.sync_status == SyncStatus.ERROR
```

## Pitfalls

- NEVER call real external APIs in tests
- Mock at the service boundary, not deep internals
- Remember to `await` async operations
- Clean up any background tasks

## Related

- `../AGENTS.md` - Test fixtures overview
- `../../backend/services/sync/AGENTS.md` - Sync service implementation
- `../../backend/integrations/google/AGENTS.md` - Google API clients (to mock)
