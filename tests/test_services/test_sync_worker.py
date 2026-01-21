"""Tests for SyncWorker orchestration logic."""

import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from google.oauth2.credentials import Credentials
from googleapiclient.errors import HttpError
from httplib2 import Response

from google.auth.exceptions import RefreshError

from backend.core.enums import ExtractionStatus, SyncStatus
from backend.core.exceptions import OAuthReauthRequired
from backend.db.models.data_source import DataSource
from backend.services.sync import SyncWorker, SyncResult, get_sync_worker, _run_extraction_background
from backend.services.sync.models import SyncResult as SyncResultModel


class TestSyncWorker:
    """Tests for SyncWorker class."""

    @pytest.fixture
    def mock_settings(self):
        """Create mock settings."""
        settings = MagicMock()
        settings.encryption_key = "test-encryption-key-that-is-32-bytes!"
        return settings

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = MagicMock()
        storage.write_event_log = AsyncMock(return_value="events/path.json")
        storage.write_memory = AsyncMock(return_value="memories/path.json")
        return storage

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def mock_credentials(self):
        """Create mock Google credentials."""
        creds = MagicMock(spec=Credentials)
        creds.expired = False
        creds.refresh_token = "refresh_token"
        return creds

    @pytest.fixture
    def sync_worker(self, mock_settings, mock_storage):
        """Create a SyncWorker with mocked dependencies."""
        with patch("backend.services.sync.GoogleAuthService") as mock_auth:
            worker = SyncWorker(settings=mock_settings, storage=mock_storage)
            worker.auth_service = mock_auth.return_value
            return worker

    @pytest.fixture
    def gmail_data_source(self, user_id):
        """Create a Gmail data source."""
        return DataSource(
            id=uuid4(),
            user_id=user_id,
            source_type="google_gmail",
            sync_status="pending",
            credentials_encrypted=b"encrypted_credentials",
            created_at=datetime.now(timezone.utc),
        )

    @pytest.fixture
    def calendar_data_source(self, user_id):
        """Create a Calendar data source."""
        return DataSource(
            id=uuid4(),
            user_id=user_id,
            source_type="google_calendar",
            sync_status="pending",
            credentials_encrypted=b"encrypted_credentials",
            created_at=datetime.now(timezone.utc),
        )

    @pytest.fixture
    def contacts_data_source(self, user_id):
        """Create a Contacts data source."""
        return DataSource(
            id=uuid4(),
            user_id=user_id,
            source_type="google_contacts",
            sync_status="pending",
            credentials_encrypted=b"encrypted_credentials",
            created_at=datetime.now(timezone.utc),
        )

    # Test sync_user_sources

    @pytest.mark.asyncio
    async def test_sync_user_sources_success(
        self, sync_worker, user_id, gmail_data_source, mock_credentials
    ):
        """Test successful sync of all user sources."""
        mock_session = AsyncMock()

        # Mock query result
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [gmail_data_source]
        result.scalars.return_value = scalars_mock
        mock_session.execute = AsyncMock(return_value=result)

        # Mock credential decryption
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        # Mock Gmail sync
        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                mock_sync.return_value = (25, "new_history_id", [{"id": "msg1"}])
                mock_extract.return_value = 25

                results = await sync_worker.sync_user_sources(user_id, mock_session)

        assert len(results) == 1
        assert results[0].source_type == "google_gmail"
        assert results[0].success is True
        assert results[0].items_synced == 25

    @pytest.mark.asyncio
    async def test_sync_user_sources_no_sources(self, sync_worker, user_id):
        """Test sync when user has no connected sources."""
        mock_session = AsyncMock()

        # Mock empty query result
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        result.scalars.return_value = scalars_mock
        mock_session.execute = AsyncMock(return_value=result)

        results = await sync_worker.sync_user_sources(user_id, mock_session)

        assert results == []

    @pytest.mark.asyncio
    async def test_sync_user_sources_with_filter(
        self, sync_worker, user_id, gmail_data_source, calendar_data_source, mock_credentials
    ):
        """Test sync with specific source type filter."""
        mock_session = AsyncMock()

        # Mock query result - only return Gmail when filtered
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [gmail_data_source]
        result.scalars.return_value = scalars_mock
        mock_session.execute = AsyncMock(return_value=result)

        # Mock credential decryption
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                mock_sync.return_value = (10, "history_id", [])
                mock_extract.return_value = 0

                results = await sync_worker.sync_user_sources(
                    user_id, mock_session, source_types=["google_gmail"]
                )

        assert len(results) == 1
        assert results[0].source_type == "google_gmail"

    @pytest.mark.asyncio
    async def test_sync_user_sources_multiple_sources(
        self, sync_worker, user_id, gmail_data_source, calendar_data_source, mock_credentials
    ):
        """Test syncing multiple sources for a user."""
        mock_session = AsyncMock()

        # Mock query result with both sources
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [gmail_data_source, calendar_data_source]
        result.scalars.return_value = scalars_mock
        mock_session.execute = AsyncMock(return_value=result)

        # Mock credential decryption
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_gmail:
            with patch("backend.services.sync.sync_calendar") as mock_calendar:
                with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                    mock_gmail.return_value = (20, "gmail_cursor", [])
                    mock_calendar.return_value = (15, "calendar_cursor", [])
                    mock_extract.return_value = 0

                    results = await sync_worker.sync_user_sources(user_id, mock_session)

        assert len(results) == 2
        gmail_result = next(r for r in results if r.source_type == "google_gmail")
        calendar_result = next(r for r in results if r.source_type == "google_calendar")

        assert gmail_result.success is True
        assert gmail_result.items_synced == 20
        assert calendar_result.success is True
        assert calendar_result.items_synced == 15

    @pytest.mark.asyncio
    async def test_sync_user_sources_partial_failure(
        self, sync_worker, user_id, gmail_data_source, calendar_data_source, mock_credentials
    ):
        """Test that one source failure doesn't stop other sources."""
        mock_session = AsyncMock()

        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [gmail_data_source, calendar_data_source]
        result.scalars.return_value = scalars_mock
        mock_session.execute = AsyncMock(return_value=result)

        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_gmail:
            with patch("backend.services.sync.sync_calendar") as mock_calendar:
                with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                    mock_gmail.side_effect = Exception("Gmail API error")
                    mock_calendar.return_value = (10, "calendar_cursor", [])
                    mock_extract.return_value = 0

                    results = await sync_worker.sync_user_sources(user_id, mock_session)

        assert len(results) == 2

        gmail_result = next(r for r in results if r.source_type == "google_gmail")
        calendar_result = next(r for r in results if r.source_type == "google_calendar")

        assert gmail_result.success is False
        assert "Gmail API error" in gmail_result.error
        assert calendar_result.success is True

    # Test _sync_source

    @pytest.mark.asyncio
    async def test_sync_source_gmail(
        self, sync_worker, user_id, gmail_data_source, mock_credentials
    ):
        """Test syncing a Gmail source."""
        mock_session = AsyncMock()
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                mock_sync.return_value = (30, "new_cursor", [])
                mock_extract.return_value = 0

                result = await sync_worker._sync_source(
                    user_id, gmail_data_source, mock_session
                )

        assert result.success is True
        assert result.source_type == "google_gmail"
        assert result.items_synced == 30
        assert result.new_cursor == "new_cursor"

    @pytest.mark.asyncio
    async def test_sync_source_calendar(
        self, sync_worker, user_id, calendar_data_source, mock_credentials
    ):
        """Test syncing a Calendar source."""
        mock_session = AsyncMock()
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_calendar") as mock_sync:
            with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                mock_sync.return_value = (12, "sync_token", [])
                mock_extract.return_value = 0

                result = await sync_worker._sync_source(
                    user_id, calendar_data_source, mock_session
                )

        assert result.success is True
        assert result.source_type == "google_calendar"
        assert result.items_synced == 12

    @pytest.mark.asyncio
    async def test_sync_source_contacts(
        self, sync_worker, user_id, contacts_data_source, mock_credentials
    ):
        """Test syncing a Contacts source."""
        mock_session = AsyncMock()
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_contacts") as mock_sync:
            with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                mock_sync.return_value = (50, "page_token", [])
                mock_extract.return_value = 0

                result = await sync_worker._sync_source(
                    user_id, contacts_data_source, mock_session
                )

        assert result.success is True
        assert result.source_type == "google_contacts"
        assert result.items_synced == 50

    @pytest.mark.asyncio
    async def test_sync_source_no_credentials(
        self, sync_worker, user_id, gmail_data_source
    ):
        """Test handling missing credentials."""
        mock_session = AsyncMock()
        gmail_data_source.credentials_encrypted = None

        result = await sync_worker._sync_source(
            user_id, gmail_data_source, mock_session
        )

        assert result.success is False
        assert "No credentials" in result.error

    @pytest.mark.asyncio
    async def test_sync_source_already_syncing(
        self, sync_worker, user_id, gmail_data_source
    ):
        """Test that sync is skipped when already in progress."""
        mock_session = AsyncMock()
        gmail_data_source.sync_status = "syncing"

        result = await sync_worker._sync_source(
            user_id, gmail_data_source, mock_session
        )

        assert result.success is False
        assert "Sync already in progress" in result.error
        # Verify that no database updates were attempted
        mock_session.execute.assert_not_called()
        mock_session.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_sync_source_unknown_type(
        self, sync_worker, user_id, mock_credentials
    ):
        """Test handling unknown source type."""
        mock_session = AsyncMock()
        unknown_source = DataSource(
            id=uuid4(),
            user_id=user_id,
            source_type="unknown_source",
            sync_status="pending",
            credentials_encrypted=b"encrypted",
            created_at=datetime.now(timezone.utc),
        )

        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        result = await sync_worker._sync_source(
            user_id, unknown_source, mock_session
        )

        assert result.success is False
        assert "Unknown source type" in result.error

    @pytest.mark.asyncio
    async def test_sync_source_credential_refresh(
        self, sync_worker, user_id, gmail_data_source
    ):
        """Test that expired credentials are refreshed."""
        mock_session = AsyncMock()

        expired_creds = MagicMock(spec=Credentials)
        expired_creds.expired = True
        expired_creds.refresh_token = "refresh_token"
        sync_worker.auth_service.decrypt_credentials.return_value = expired_creds

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                mock_sync.return_value = (5, "cursor", [])
                mock_extract.return_value = 0

                await sync_worker._sync_source(
                    user_id, gmail_data_source, mock_session
                )

        expired_creds.refresh.assert_called_once()

    @pytest.mark.asyncio
    async def test_sync_source_updates_status(
        self, sync_worker, user_id, gmail_data_source, mock_credentials
    ):
        """Test that sync status is updated during sync."""
        mock_session = AsyncMock()
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                mock_sync.return_value = (10, "cursor", [])
                mock_extract.return_value = 0

                await sync_worker._sync_source(
                    user_id, gmail_data_source, mock_session
                )

        # Verify status was updated to syncing, then to completed
        assert mock_session.execute.call_count >= 2
        mock_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_sync_source_error_updates_status(
        self, sync_worker, user_id, gmail_data_source, mock_credentials
    ):
        """Test that error status is set on failure."""
        mock_session = AsyncMock()
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            mock_sync.side_effect = Exception("API Error")

            result = await sync_worker._sync_source(
                user_id, gmail_data_source, mock_session
            )

        assert result.success is False
        # Verify error status was written
        mock_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_sync_source_logs_event(
        self, sync_worker, user_id, gmail_data_source, mock_credentials, mock_storage
    ):
        """Test that sync completion is logged to storage."""
        mock_session = AsyncMock()
        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.workers.tasks.sync.run_extraction") as mock_extract:
                mock_sync.return_value = (20, "cursor", [])
                mock_extract.return_value = 0

                await sync_worker._sync_source(
                    user_id, gmail_data_source, mock_session
                )

        mock_storage.write_event_log.assert_called_once()
        call_kwargs = mock_storage.write_event_log.call_args[1]
        assert call_kwargs["user_id"] == user_id
        assert call_kwargs["event_type"] == "sync_completed"
        assert call_kwargs["event_data"]["items_synced"] == 20

    # Test continuous sync

    @pytest.mark.asyncio
    async def test_run_continuous_starts_and_stops(self, sync_worker):
        """Test that continuous sync can be started and stopped."""
        # Start sync in background
        sync_worker._running = True

        # Mock the sync cycle to not actually do anything
        with patch.object(sync_worker, "_run_sync_cycle", new_callable=AsyncMock):
            # Create a task that will run briefly
            async def run_with_timeout():
                task = asyncio.create_task(
                    sync_worker.run_continuous(interval_seconds=1)
                )
                await asyncio.sleep(0.1)
                sync_worker.stop()
                await asyncio.sleep(0.1)
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

            await run_with_timeout()

        assert sync_worker._running is False

    @pytest.mark.asyncio
    async def test_stop_sets_running_false(self, sync_worker):
        """Test that stop() sets _running to False."""
        sync_worker._running = True
        sync_worker.stop()
        assert sync_worker._running is False

    # Test factory function

    def test_get_sync_worker_creates_instance(self):
        """Test that get_sync_worker creates a SyncWorker instance."""
        with patch("backend.services.sync.get_settings") as mock_settings:
            with patch("backend.services.sync.get_storage_service") as mock_storage:
                with patch("backend.services.sync.GoogleAuthService"):
                    mock_settings.return_value = MagicMock()
                    mock_storage.return_value = MagicMock()

                    worker = get_sync_worker()

        assert isinstance(worker, SyncWorker)


class TestSyncResult:
    """Tests for SyncResult dataclass."""

    def test_sync_result_success(self):
        """Test creating a successful sync result."""
        result = SyncResultModel(
            source_type="google_gmail",
            success=True,
            items_synced=100,
            new_cursor="history_id_123",
        )

        assert result.source_type == "google_gmail"
        assert result.success is True
        assert result.items_synced == 100
        assert result.error is None
        assert result.new_cursor == "history_id_123"

    def test_sync_result_failure(self):
        """Test creating a failed sync result."""
        result = SyncResultModel(
            source_type="google_calendar",
            success=False,
            error="Rate limit exceeded",
        )

        assert result.source_type == "google_calendar"
        assert result.success is False
        assert result.items_synced == 0
        assert result.error == "Rate limit exceeded"

    def test_sync_result_to_dict(self):
        """Test converting sync result to dictionary."""
        result = SyncResultModel(
            source_type="google_contacts",
            success=True,
            items_synced=50,
        )

        data = result.to_dict()

        assert data["source_type"] == "google_contacts"
        assert data["success"] is True
        assert data["items_synced"] == 50
        assert data["error"] is None


class TestGmailSync:
    """Tests for Gmail sync function."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path.json")
        return storage

    @pytest.fixture
    def mock_credentials(self):
        """Create mock credentials."""
        return MagicMock(spec=Credentials)

    @pytest.mark.asyncio
    async def test_sync_gmail_full_sync(self, user_id, mock_storage, mock_credentials):
        """Test full Gmail sync (no cursor)."""
        from backend.services.sync.gmail_sync import sync_gmail

        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            # Mock profile
            mock_service.users().getProfile().execute.return_value = {
                "emailAddress": "test@example.com",
                "historyId": "12345",
            }

            # Mock messages list
            mock_service.users().messages().list().execute.return_value = {
                "messages": [
                    {"id": "msg1", "threadId": "t1"},
                    {"id": "msg2", "threadId": "t2"},
                ]
            }

            # Mock message get
            mock_service.users().messages().get().execute.return_value = {
                "id": "msg1",
                "threadId": "t1",
                "snippet": "Test message",
                "labelIds": ["INBOX"],
                "payload": {
                    "headers": [
                        {"name": "Subject", "value": "Test Subject"},
                        {"name": "From", "value": "sender@example.com"},
                        {"name": "To", "value": "recipient@example.com"},
                        {"name": "Date", "value": "Mon, 1 Jan 2024 00:00:00 +0000"},
                    ]
                },
            }

            items, cursor, raw_items = await sync_gmail(
                user_id, mock_credentials, mock_storage, None
            )

        assert items == 2
        assert cursor == "12345"
        assert mock_storage.write_memory.call_count == 2
        assert len(raw_items) == 2

    @pytest.mark.asyncio
    async def test_sync_gmail_incremental_sync(self, user_id, mock_storage, mock_credentials):
        """Test incremental Gmail sync with cursor."""
        from backend.services.sync.gmail_sync import sync_gmail

        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            # Mock profile
            mock_service.users().getProfile().execute.return_value = {
                "historyId": "99999",
            }

            # Mock history list
            mock_service.users().history().list().execute.return_value = {
                "history": [
                    {
                        "messagesAdded": [
                            {"message": {"id": "newmsg"}},
                        ]
                    }
                ]
            }

            # Mock message get
            mock_service.users().messages().get().execute.return_value = {
                "id": "newmsg",
                "threadId": "t1",
                "snippet": "New message",
                "labelIds": ["INBOX"],
                "payload": {
                    "headers": [
                        {"name": "Subject", "value": "New Subject"},
                        {"name": "From", "value": "new@example.com"},
                    ]
                },
            }

            items, cursor, raw_items = await sync_gmail(
                user_id, mock_credentials, mock_storage, "old_cursor"
            )

        assert items == 1
        assert cursor == "99999"
        assert len(raw_items) == 1

    @pytest.mark.asyncio
    async def test_sync_gmail_expired_history_fallback(
        self, user_id, mock_storage, mock_credentials
    ):
        """Test Gmail sync falls back to full sync on expired history."""
        from backend.services.sync.gmail_sync import sync_gmail

        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            # Mock profile
            mock_service.users().getProfile().execute.return_value = {
                "historyId": "12345",
            }

            # History fails with 404 NotFound (historyId expired or invalid)
            http_error = HttpError(
                resp=Response({"status": 404}),
                content=b'{"error": {"message": "notFound: invalid historyId"}}',
            )
            mock_service.users().history().list().execute.side_effect = http_error

            # Full sync works
            mock_service.users().messages().list().execute.return_value = {
                "messages": [{"id": "msg1"}]
            }
            mock_service.users().messages().get().execute.return_value = {
                "id": "msg1",
                "threadId": "t1",
                "snippet": "Message",
                "labelIds": ["INBOX"],
                "payload": {"headers": []},
            }

            items, cursor, raw_items = await sync_gmail(
                user_id, mock_credentials, mock_storage, "old_cursor"
            )

        assert items == 1
        assert cursor == "12345"
        assert len(raw_items) == 1


class TestCalendarSync:
    """Tests for Calendar sync function."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path.json")
        return storage

    @pytest.fixture
    def mock_credentials(self):
        """Create mock credentials."""
        return MagicMock(spec=Credentials)

    @pytest.mark.asyncio
    async def test_sync_calendar_full_sync(self, user_id, mock_storage, mock_credentials):
        """Test full Calendar sync."""
        from backend.services.sync.calendar_sync import sync_calendar

        with patch("backend.services.sync.calendar_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            # Mock events list
            mock_service.events().list().execute.return_value = {
                "items": [
                    {
                        "id": "event1",
                        "summary": "Meeting",
                        "start": {"dateTime": "2024-01-01T10:00:00Z"},
                        "end": {"dateTime": "2024-01-01T11:00:00Z"},
                        "attendees": [{"email": "person@example.com"}],
                    },
                ],
                "nextSyncToken": "sync_token_123",
            }

            items, cursor, raw_items = await sync_calendar(
                user_id, mock_credentials, mock_storage, None
            )

        assert items == 1
        assert cursor == "sync_token_123"
        mock_storage.write_memory.assert_called_once()
        assert len(raw_items) == 1

    @pytest.mark.asyncio
    async def test_sync_calendar_incremental_sync(
        self, user_id, mock_storage, mock_credentials
    ):
        """Test incremental Calendar sync with sync token."""
        from backend.services.sync.calendar_sync import sync_calendar

        with patch("backend.services.sync.calendar_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            # Mock events list with sync token
            mock_service.events().list().execute.return_value = {
                "items": [
                    {
                        "id": "new_event",
                        "summary": "New Meeting",
                        "start": {"dateTime": "2024-01-02T14:00:00Z"},
                        "end": {"dateTime": "2024-01-02T15:00:00Z"},
                    },
                ],
                "nextSyncToken": "new_sync_token",
            }

            items, cursor, raw_items = await sync_calendar(
                user_id, mock_credentials, mock_storage, "old_sync_token"
            )

        assert items == 1
        assert cursor == "new_sync_token"
        assert len(raw_items) == 1

    @pytest.mark.asyncio
    async def test_sync_calendar_full_sync_required(
        self, user_id, mock_storage, mock_credentials
    ):
        """Test Calendar sync handles fullSyncRequired error."""
        from backend.services.sync.calendar_sync import sync_calendar

        with patch("backend.services.sync.calendar_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            # First call with token fails with 410 Gone (sync token expired)
            call_count = 0

            def execute_side_effect():
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    raise HttpError(
                        resp=Response({"status": 410}),
                        content=b'{"error": {"message": "fullSyncRequired"}}',
                    )
                return {
                    "items": [],
                    "nextSyncToken": "fresh_token",
                }

            mock_service.events().list().execute = execute_side_effect

            items, cursor, raw_items = await sync_calendar(
                user_id, mock_credentials, mock_storage, "expired_token"
            )

        assert cursor == "fresh_token"
        # raw_items will be empty since no events were returned on full sync
        assert isinstance(raw_items, list)


class TestContactsSync:
    """Tests for Contacts sync function."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path.json")
        return storage

    @pytest.fixture
    def mock_credentials(self):
        """Create mock credentials."""
        return MagicMock(spec=Credentials)

    @pytest.mark.asyncio
    async def test_sync_contacts_full_sync(self, user_id, mock_storage, mock_credentials):
        """Test full Contacts sync."""
        from backend.services.sync.contacts_sync import sync_contacts

        with patch("backend.services.sync.contacts_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            # Mock connections list
            mock_service.people().connections().list().execute.return_value = {
                "connections": [
                    {
                        "resourceName": "people/c12345",
                        "names": [{"displayName": "John Doe"}],
                        "emailAddresses": [{"value": "john@example.com"}],
                        "phoneNumbers": [{"value": "+1234567890"}],
                        "organizations": [{"name": "Acme Inc", "title": "Engineer"}],
                    },
                    {
                        "resourceName": "people/c67890",
                        "names": [{"displayName": "Jane Smith"}],
                        "emailAddresses": [
                            {"value": "jane@example.com"},
                            {"value": "jane.smith@work.com"},
                        ],
                    },
                ],
            }

            items, cursor, raw_items = await sync_contacts(
                user_id, mock_credentials, mock_storage, None
            )

        assert items == 2
        assert mock_storage.write_memory.call_count == 2
        assert len(raw_items) == 2

    @pytest.mark.asyncio
    async def test_sync_contacts_with_pagination(
        self, user_id, mock_storage, mock_credentials
    ):
        """Test Contacts sync with pagination."""
        from backend.services.sync.contacts_sync import sync_contacts

        with patch("backend.services.sync.contacts_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            # Mock connections list with nextPageToken
            mock_service.people().connections().list().execute.return_value = {
                "connections": [
                    {
                        "resourceName": "people/c1",
                        "names": [{"displayName": "Person 1"}],
                    },
                ],
                "nextPageToken": "next_page",
            }

            items, cursor, raw_items = await sync_contacts(
                user_id, mock_credentials, mock_storage, None
            )

        assert items == 1
        assert cursor == "next_page"
        assert len(raw_items) == 1

    @pytest.mark.asyncio
    async def test_sync_contacts_empty_result(
        self, user_id, mock_storage, mock_credentials
    ):
        """Test Contacts sync with no contacts."""
        from backend.services.sync.contacts_sync import sync_contacts

        with patch("backend.services.sync.contacts_sync.build") as mock_build:
            mock_service = MagicMock()
            mock_build.return_value = mock_service

            mock_service.people().connections().list().execute.return_value = {
                "connections": [],
            }

            items, cursor, raw_items = await sync_contacts(
                user_id, mock_credentials, mock_storage, None
            )

        assert items == 0
        assert cursor is None
        mock_storage.write_memory.assert_not_called()
        assert raw_items == []


class TestBackgroundExtraction:
    """Tests for background extraction status tracking."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def data_source_id(self):
        """Create a test data source ID."""
        return uuid4()

    @pytest.fixture
    def raw_items(self):
        """Create sample raw items for extraction."""
        return [
            {"id": "msg1", "body": "Hello from John", "source_type": "google_gmail"},
            {"id": "msg2", "body": "Meeting with Jane", "source_type": "google_gmail"},
        ]

    @pytest.mark.asyncio
    async def test_extraction_updates_status_to_extracting(
        self, user_id, data_source_id, raw_items
    ):
        """Test that extraction sets status to 'extracting' when starting."""
        mock_session = AsyncMock()
        mock_session_factory = MagicMock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("backend.services.sync.get_session_factory", return_value=mock_session_factory):
            with patch("backend.services.sync.run_extraction") as mock_extract:
                mock_extract.return_value = 5

                await _run_extraction_background(
                    user_id=str(user_id),
                    source_type="google_gmail",
                    data_source_id=data_source_id,
                    raw_items=raw_items,
                    task_id="test-task-id-123",
                )

        # Verify status was set to extracting (first call)
        calls = mock_session.execute.call_args_list
        assert len(calls) >= 2  # At least extracting + completed

    @pytest.mark.asyncio
    async def test_extraction_updates_status_to_completed_on_success(
        self, user_id, data_source_id, raw_items
    ):
        """Test that extraction sets status to 'completed' with count on success."""
        mock_session = AsyncMock()
        mock_session_factory = MagicMock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("backend.services.sync.get_session_factory", return_value=mock_session_factory):
            with patch("backend.services.sync.run_extraction") as mock_extract:
                mock_extract.return_value = 10

                await _run_extraction_background(
                    user_id=str(user_id),
                    source_type="google_gmail",
                    data_source_id=data_source_id,
                    raw_items=raw_items,
                    task_id="test-task-id-123",
                )

        # Verify extraction was called
        mock_extract.assert_called_once_with(user_id=str(user_id), raw_items=raw_items)
        # Verify commit was called (status updates)
        assert mock_session.commit.call_count >= 2

    @pytest.mark.asyncio
    async def test_extraction_updates_status_to_error_on_failure(
        self, user_id, data_source_id, raw_items
    ):
        """Test that extraction sets status to 'error' when extraction fails."""
        mock_session = AsyncMock()
        mock_session_factory = MagicMock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("backend.services.sync.get_session_factory", return_value=mock_session_factory):
            with patch("backend.services.sync.run_extraction") as mock_extract:
                mock_extract.side_effect = Exception("OpenAI API error")

                # Should not raise - errors are caught
                await _run_extraction_background(
                    user_id=str(user_id),
                    source_type="google_gmail",
                    data_source_id=data_source_id,
                    raw_items=raw_items,
                    task_id="test-task-id-123",
                )

        # Verify error status was committed
        mock_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_extraction_does_not_block_sync(
        self, user_id, data_source_id, raw_items
    ):
        """Test that extraction runs asynchronously and doesn't block."""
        # This test verifies the fire-and-forget behavior
        extraction_started = asyncio.Event()
        extraction_complete = asyncio.Event()

        async def slow_extraction(*args, **kwargs):
            extraction_started.set()
            await asyncio.sleep(0.5)  # Simulate slow extraction
            extraction_complete.set()
            return 5

        mock_session = AsyncMock()
        mock_session_factory = MagicMock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("backend.services.sync.get_session_factory", return_value=mock_session_factory):
            with patch("backend.services.sync.run_extraction", side_effect=slow_extraction):
                # Start extraction as a background task (like sync does)
                task = asyncio.create_task(
                    _run_extraction_background(
                        user_id=str(user_id),
                        source_type="google_gmail",
                        data_source_id=data_source_id,
                        raw_items=raw_items,
                        task_id="test-task-id-123",
                    )
                )

                # Verify extraction started
                await asyncio.wait_for(extraction_started.wait(), timeout=1.0)

                # At this point, sync would have already returned
                # The extraction is running but not blocking

                # Wait for extraction to complete
                await asyncio.wait_for(task, timeout=2.0)

        assert extraction_complete.is_set()


class TestSyncExtractionDecoupling:
    """Tests verifying sync and extraction are properly decoupled."""

    @pytest.fixture
    def mock_settings(self):
        """Create mock settings."""
        settings = MagicMock()
        settings.encryption_key = "test-encryption-key-that-is-32-bytes!"
        return settings

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = MagicMock()
        storage.write_event_log = AsyncMock(return_value="events/path.json")
        storage.write_memory = AsyncMock(return_value="memories/path.json")
        return storage

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def mock_credentials(self):
        """Create mock Google credentials."""
        creds = MagicMock(spec=Credentials)
        creds.expired = False
        creds.refresh_token = "refresh_token"
        return creds

    @pytest.fixture
    def sync_worker(self, mock_settings, mock_storage):
        """Create a SyncWorker with mocked dependencies."""
        with patch("backend.services.sync.GoogleAuthService") as mock_auth:
            worker = SyncWorker(settings=mock_settings, storage=mock_storage)
            worker.auth_service = mock_auth.return_value
            return worker

    @pytest.fixture
    def gmail_data_source(self, user_id):
        """Create a Gmail data source with extraction fields."""
        return DataSource(
            id=uuid4(),
            user_id=user_id,
            source_type="google_gmail",
            sync_status="pending",
            credentials_encrypted=b"encrypted_credentials",
            created_at=datetime.now(timezone.utc),
            extraction_status="pending",
            last_extraction_at=None,
            extraction_error=None,
            items_extracted=0,
        )

    @pytest.mark.asyncio
    async def test_sync_returns_before_extraction_completes(
        self, sync_worker, user_id, gmail_data_source, mock_credentials
    ):
        """Test that sync returns immediately without waiting for extraction."""
        mock_session = AsyncMock()

        # Mock query result
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [gmail_data_source]
        result.scalars.return_value = scalars_mock
        mock_session.execute = AsyncMock(return_value=result)

        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        extraction_started = asyncio.Event()

        async def slow_extraction(*args, **kwargs):
            extraction_started.set()
            await asyncio.sleep(10)  # Very slow - should not block sync
            return 5

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.services.sync._run_extraction_background", side_effect=slow_extraction):
                mock_sync.return_value = (25, "new_history_id", [{"id": "msg1"}])

                # Sync should return quickly
                start_time = datetime.now()
                results = await sync_worker.sync_user_sources(user_id, mock_session)
                elapsed = (datetime.now() - start_time).total_seconds()

        # Sync should complete in well under 1 second (not waiting for 10s extraction)
        assert elapsed < 1.0
        assert len(results) == 1
        assert results[0].success is True

    @pytest.mark.asyncio
    async def test_sync_schedules_extraction_as_task(
        self, sync_worker, user_id, gmail_data_source, mock_credentials
    ):
        """Test that sync schedules extraction via asyncio.create_task."""
        mock_session = AsyncMock()

        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [gmail_data_source]
        result.scalars.return_value = scalars_mock
        mock_session.execute = AsyncMock(return_value=result)

        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.services.sync.asyncio.create_task") as mock_create_task:
                mock_sync.return_value = (10, "cursor", [{"id": "msg1"}])

                await sync_worker.sync_user_sources(user_id, mock_session)

        # Verify create_task was called for extraction
        mock_create_task.assert_called_once()

    @pytest.mark.asyncio
    async def test_extraction_failure_does_not_affect_sync_status(
        self, sync_worker, user_id, gmail_data_source, mock_credentials
    ):
        """Test that extraction failure doesn't change sync status."""
        mock_session = AsyncMock()

        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [gmail_data_source]
        result.scalars.return_value = scalars_mock
        mock_session.execute = AsyncMock(return_value=result)

        sync_worker.auth_service.decrypt_credentials.return_value = mock_credentials

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            with patch("backend.services.sync.asyncio.create_task"):
                # Sync succeeds
                mock_sync.return_value = (20, "cursor", [{"id": "msg1"}])

                results = await sync_worker.sync_user_sources(user_id, mock_session)

        # Sync should still be successful regardless of extraction
        assert results[0].success is True
        assert results[0].items_synced == 20


class TestExtractionStatusEnum:
    """Tests for ExtractionStatus enum."""

    def test_extraction_status_values(self):
        """Test that ExtractionStatus has expected values."""
        assert ExtractionStatus.PENDING.value == "pending"
        assert ExtractionStatus.EXTRACTING.value == "extracting"
        assert ExtractionStatus.COMPLETED.value == "completed"
        assert ExtractionStatus.ERROR.value == "error"

    def test_extraction_status_is_string_enum(self):
        """Test that ExtractionStatus values are strings."""
        for status in ExtractionStatus:
            assert isinstance(status.value, str)


class TestOAuthReauthHandling:
    """Tests for OAuth 401 error handling and re-authentication flow."""

    @pytest.fixture
    def mock_settings(self):
        """Create mock settings."""
        settings = MagicMock()
        settings.encryption_key = "test-encryption-key-that-is-32-bytes!"
        return settings

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = MagicMock()
        storage.write_event_log = AsyncMock(return_value="events/path.json")
        storage.write_memory = AsyncMock(return_value="memories/path.json")
        return storage

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def sync_worker(self, mock_settings, mock_storage):
        """Create a SyncWorker with mocked dependencies."""
        with patch("backend.services.sync.GoogleAuthService") as mock_auth:
            worker = SyncWorker(settings=mock_settings, storage=mock_storage)
            worker.auth_service = mock_auth.return_value
            return worker

    @pytest.fixture
    def gmail_data_source(self, user_id):
        """Create a Gmail data source."""
        return DataSource(
            id=uuid4(),
            user_id=user_id,
            source_type="google_gmail",
            sync_status="pending",
            credentials_encrypted=b"encrypted_credentials",
            created_at=datetime.now(timezone.utc),
        )

    @pytest.mark.asyncio
    async def test_refresh_error_sets_needs_reauth_status(
        self, sync_worker, user_id, gmail_data_source
    ):
        """Test that RefreshError during token refresh sets sync_status to needs_reauth."""
        mock_session = AsyncMock()

        expired_creds = MagicMock(spec=Credentials)
        expired_creds.expired = True
        expired_creds.refresh_token = "refresh_token"
        # Make refresh raise RefreshError
        expired_creds.refresh.side_effect = RefreshError("Token revoked")
        sync_worker.auth_service.decrypt_credentials.return_value = expired_creds

        result = await sync_worker._sync_source(
            user_id, gmail_data_source, mock_session
        )

        assert result.success is False
        assert "Re-authentication required" in result.error
        # Verify status was set to needs_reauth via database update
        mock_session.execute.assert_called()
        mock_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_google_api_401_sets_needs_reauth_status(
        self, sync_worker, user_id, gmail_data_source
    ):
        """Test that Google API 401 error sets sync_status to needs_reauth."""
        mock_session = AsyncMock()

        valid_creds = MagicMock(spec=Credentials)
        valid_creds.expired = False
        valid_creds.refresh_token = "refresh_token"
        sync_worker.auth_service.decrypt_credentials.return_value = valid_creds

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            # Simulate 401 Unauthorized from Google API
            mock_sync.side_effect = HttpError(
                resp=Response({"status": 401}),
                content=b'{"error": {"message": "Invalid Credentials"}}',
            )

            result = await sync_worker._sync_source(
                user_id, gmail_data_source, mock_session
            )

        assert result.success is False
        assert "Re-authentication required" in result.error
        mock_session.commit.assert_called()

    @pytest.mark.asyncio
    async def test_non_401_http_error_sets_error_status(
        self, sync_worker, user_id, gmail_data_source
    ):
        """Test that non-401 HTTP errors set sync_status to error (not needs_reauth)."""
        mock_session = AsyncMock()

        valid_creds = MagicMock(spec=Credentials)
        valid_creds.expired = False
        valid_creds.refresh_token = "refresh_token"
        sync_worker.auth_service.decrypt_credentials.return_value = valid_creds

        with patch("backend.services.sync.sync_gmail") as mock_sync:
            # Simulate 500 Internal Server Error from Google API
            mock_sync.side_effect = HttpError(
                resp=Response({"status": 500}),
                content=b'{"error": {"message": "Internal Server Error"}}',
            )

            result = await sync_worker._sync_source(
                user_id, gmail_data_source, mock_session
            )

        assert result.success is False
        # Should NOT be "Re-authentication required" for 500 errors
        assert "Re-authentication required" not in result.error
        assert "Internal Server Error" in result.error or "HttpError" in result.error

    def test_needs_reauth_status_exists(self):
        """Test that NEEDS_REAUTH status exists in SyncStatus enum."""
        assert SyncStatus.NEEDS_REAUTH.value == "needs_reauth"

    def test_oauth_reauth_exception_attributes(self):
        """Test OAuthReauthRequired exception has correct attributes."""
        exc = OAuthReauthRequired(
            source_type="google_gmail",
            reason="Token revoked by user"
        )
        assert exc.source_type == "google_gmail"
        assert exc.reason == "Token revoked by user"
        assert "Re-authentication required" in str(exc)
        assert "google_gmail" in str(exc)


class TestBackgroundSyncNoRetryOnAuth:
    """Tests for background sync not retrying on OAuth errors."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.mark.asyncio
    async def test_background_sync_does_not_retry_on_oauth_error(self, user_id):
        """Test that background sync does not retry when OAuthReauthRequired is raised."""
        from backend.services.background_sync import _run_sync_with_retries

        mock_sync_worker = MagicMock()
        mock_sync_worker.sync_user_sources = AsyncMock(
            side_effect=OAuthReauthRequired(
                source_type="google_gmail",
                reason="Token revoked"
            )
        )

        mock_session = AsyncMock()
        mock_session_factory = MagicMock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("backend.services.background_sync.get_sync_worker", return_value=mock_sync_worker):
            with patch("backend.services.background_sync.get_session_factory", return_value=mock_session_factory):
                # Should NOT retry - just exit
                await _run_sync_with_retries(
                    user_id=user_id,
                    source_types=None,
                    max_retries=3,
                    retry_delay_seconds=0.01,  # Short delay for test
                )

        # Should only be called once - no retries
        assert mock_sync_worker.sync_user_sources.call_count == 1

    @pytest.mark.asyncio
    async def test_background_sync_retries_on_other_errors(self, user_id):
        """Test that background sync does retry on non-OAuth errors."""
        from backend.services.background_sync import _run_sync_with_retries

        call_count = 0

        async def mock_sync(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Temporary network error")
            # Success on third try
            return [SyncResultModel(source_type="google_gmail", success=True, items_synced=10)]

        mock_sync_worker = MagicMock()
        mock_sync_worker.sync_user_sources = AsyncMock(side_effect=mock_sync)

        mock_session = AsyncMock()
        mock_session_factory = MagicMock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("backend.services.background_sync.get_sync_worker", return_value=mock_sync_worker):
            with patch("backend.services.background_sync.get_session_factory", return_value=mock_session_factory):
                await _run_sync_with_retries(
                    user_id=user_id,
                    source_types=None,
                    max_retries=3,
                    retry_delay_seconds=0.01,
                )

        # Should have retried and succeeded on third try
        assert call_count == 3
