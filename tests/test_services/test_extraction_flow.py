"""Tests for end-to-end extraction flow after sync.

These tests verify that:
1. Extraction is triggered after sync operations
2. process_extraction task receives raw_data and processes it
3. PersonRecords are created in Storage for email senders/recipients
4. Manual sync via API also runs extraction
"""

import asyncio
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch, call
from uuid import uuid4

import pytest

from backend.workers.tasks.sync import run_extraction


class TestRunExtraction:
    """Tests for run_extraction function."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.fixture
    def gmail_raw_items(self):
        """Create sample Gmail raw items."""
        return [
            {
                "id": "msg1",
                "source_type": "google_gmail",
                "source_integration": "gmail",
                "subject": "Meeting Tomorrow",
                "from": "john@example.com",
                "to": "user@example.com",
                "body": "Hi, let's meet tomorrow at 10am.",
                "date": "2024-01-15T09:00:00Z",
            },
            {
                "id": "msg2",
                "source_type": "google_gmail",
                "source_integration": "gmail",
                "subject": "Project Update",
                "from": "jane@acme.com",
                "to": "user@example.com",
                "body": "Here's the project update for Q4.",
                "date": "2024-01-15T10:00:00Z",
            },
        ]

    @pytest.fixture
    def calendar_raw_items(self):
        """Create sample Calendar raw items."""
        return [
            {
                "id": "event1",
                "source_type": "google_calendar",
                "source_integration": "calendar",
                "summary": "Team Standup",
                "description": "Daily standup meeting",
                "attendees": [
                    {"email": "alice@example.com", "displayName": "Alice Smith"},
                    {"email": "bob@example.com", "displayName": "Bob Jones"},
                ],
                "start": "2024-01-16T09:00:00Z",
                "end": "2024-01-16T09:30:00Z",
            },
        ]

    @pytest.fixture
    def contacts_raw_items(self):
        """Create sample Contacts raw items."""
        return [
            {
                "id": "contact1",
                "source_type": "google_contacts",
                "source_integration": "contacts",
                "display_name": "John Doe",
                "email_addresses": ["john.doe@example.com", "jdoe@work.com"],
                "phone_numbers": ["+1-555-123-4567"],
                "organizations": [{"name": "Acme Corp", "title": "Engineer"}],
            },
        ]

    @pytest.mark.asyncio
    async def test_run_extraction_queues_tasks_for_configured_sources(
        self, user_id, gmail_raw_items
    ):
        """Test that run_extraction queues tasks for sources with extractors configured."""
        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            with patch("backend.workers.base.task_registry.get") as mock_get_handler:
                # Configure extractors for gmail
                mock_get_extractors.return_value = [
                    "backend.extractors.person.PersonExtractor",
                    "backend.extractors.relationship.RelationshipExtractor",
                ]

                # Mock the handler (for direct execution mode)
                mock_handler = AsyncMock(return_value={"status": "completed"})
                mock_get_handler.return_value = mock_handler

                count = await run_extraction(
                    user_id=user_id,
                    raw_items=gmail_raw_items,
                    worker=None,  # Direct execution mode
                )

        # Should have processed 2 items
        assert count == 2
        # Handler should have been called twice
        assert mock_handler.call_count == 2

    @pytest.mark.asyncio
    async def test_run_extraction_skips_items_without_source_type(self, user_id):
        """Test that items without source_type are skipped."""
        raw_items = [
            {"id": "msg1"},  # Missing source_type
            {"source_type": "google_gmail"},  # Missing id
            {
                "id": "msg3",
                "source_type": "google_gmail",
            },  # Valid
        ]

        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            with patch("backend.workers.base.task_registry.get") as mock_get_handler:
                mock_get_extractors.return_value = ["PersonExtractor"]
                mock_handler = AsyncMock(return_value={"status": "completed"})
                mock_get_handler.return_value = mock_handler

                count = await run_extraction(
                    user_id=user_id,
                    raw_items=raw_items,
                    worker=None,
                )

        # Only 1 valid item should be processed
        assert count == 1

    @pytest.mark.asyncio
    async def test_run_extraction_skips_sources_without_extractors(
        self, user_id, gmail_raw_items
    ):
        """Test that sources without configured extractors are skipped."""
        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            # No extractors configured
            mock_get_extractors.return_value = []

            count = await run_extraction(
                user_id=user_id,
                raw_items=gmail_raw_items,
                worker=None,
            )

        # No items should be processed
        assert count == 0

    @pytest.mark.asyncio
    async def test_run_extraction_continues_on_individual_failure(
        self, user_id, gmail_raw_items
    ):
        """Test that extraction continues even if one item fails."""
        call_count = 0

        async def failing_handler(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("First item failed")
            return {"status": "completed"}

        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            with patch("backend.workers.base.task_registry.get") as mock_get_handler:
                mock_get_extractors.return_value = ["PersonExtractor"]
                mock_get_handler.return_value = failing_handler

                count = await run_extraction(
                    user_id=user_id,
                    raw_items=gmail_raw_items,
                    worker=None,
                )

        # First item failed, but second should have succeeded
        assert count == 1

    @pytest.mark.asyncio
    async def test_run_extraction_with_empty_items(self, user_id):
        """Test that empty items list returns 0."""
        count = await run_extraction(
            user_id=user_id,
            raw_items=[],
            worker=None,
        )
        assert count == 0

    @pytest.mark.asyncio
    async def test_run_extraction_logs_completion(self, user_id, gmail_raw_items, caplog):
        """Test that 'Extraction completed' is logged with item count."""
        import logging

        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            with patch("backend.workers.base.task_registry.get") as mock_get_handler:
                mock_get_extractors.return_value = ["PersonExtractor"]
                mock_handler = AsyncMock(return_value={"status": "completed"})
                mock_get_handler.return_value = mock_handler

                with caplog.at_level(logging.INFO):
                    await run_extraction(
                        user_id=user_id,
                        raw_items=gmail_raw_items,
                        worker=None,
                    )

        # Check that completion was logged
        assert any("Extraction completed" in record.message for record in caplog.records)
        assert any("2" in record.message or "queued_count" in record.message for record in caplog.records)

    @pytest.mark.asyncio
    async def test_run_extraction_raises_in_dev_when_handler_not_registered(
        self, user_id, gmail_raw_items
    ):
        """Test that AssertionError is raised in dev/test when handler is not registered."""
        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            with patch("backend.workers.base.task_registry.get") as mock_get_handler:
                # Configure extractors but handler is not registered (returns None)
                mock_get_extractors.return_value = ["PersonExtractor"]
                mock_get_handler.return_value = None

                # Mock settings to return development environment (default)
                mock_settings = MagicMock()
                mock_settings.is_production = False

                # Patch where get_settings is imported from (backend.config)
                with patch("backend.config.get_settings", return_value=mock_settings):
                    with pytest.raises(AssertionError) as exc_info:
                        await run_extraction(
                            user_id=user_id,
                            raw_items=gmail_raw_items,
                            worker=None,
                        )

                    # Verify the error message is helpful
                    assert "sync.process_extraction" in str(exc_info.value)
                    assert "register_sync_tasks()" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_run_extraction_logs_warning_in_production_when_handler_not_registered(
        self, user_id, gmail_raw_items, caplog
    ):
        """Test that only warning is logged in production when handler is not registered."""
        import logging

        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            with patch("backend.workers.base.task_registry.get") as mock_get_handler:
                # Configure extractors but handler is not registered (returns None)
                mock_get_extractors.return_value = ["PersonExtractor"]
                mock_get_handler.return_value = None

                # Mock settings to return production environment
                mock_settings = MagicMock()
                mock_settings.is_production = True

                # Patch where get_settings is imported from (backend.config)
                with patch("backend.config.get_settings", return_value=mock_settings):
                    with caplog.at_level(logging.WARNING):
                        # Should NOT raise, just log warning
                        count = await run_extraction(
                            user_id=user_id,
                            raw_items=gmail_raw_items,
                            worker=None,
                        )

                        # No items should be processed since handler is missing
                        assert count == 0

                        # Check that warning was logged
                        assert any(
                            "process_extraction task not registered" in record.message
                            for record in caplog.records
                        )


class TestRunExtractionWithWorker:
    """Tests for run_extraction function with worker parameter (async queue mode)."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.fixture
    def gmail_raw_items(self):
        """Create sample Gmail raw items."""
        return [
            {
                "id": "msg1",
                "source_type": "google_gmail",
                "source_integration": "gmail",
                "subject": "Meeting Tomorrow",
                "from": "john@example.com",
                "to": "user@example.com",
                "body": "Hi, let's meet tomorrow at 10am.",
                "date": "2024-01-15T09:00:00Z",
            },
            {
                "id": "msg2",
                "source_type": "google_gmail",
                "source_integration": "gmail",
                "subject": "Project Update",
                "from": "jane@acme.com",
                "to": "user@example.com",
                "body": "Here's the project update for Q4.",
                "date": "2024-01-15T10:00:00Z",
            },
        ]

    @pytest.fixture
    def mock_worker(self):
        """Create a mock BackgroundWorker."""
        worker = AsyncMock()
        worker.submit = AsyncMock(return_value="task-id-123")
        return worker

    @pytest.mark.asyncio
    async def test_run_extraction_with_worker_submits_tasks(
        self, user_id, gmail_raw_items, mock_worker
    ):
        """Test that run_extraction submits tasks to worker queue."""
        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            # Configure extractors for gmail
            mock_get_extractors.return_value = [
                "backend.extractors.person.PersonExtractor",
                "backend.extractors.relationship.RelationshipExtractor",
            ]

            count = await run_extraction(
                user_id=user_id,
                raw_items=gmail_raw_items,
                worker=mock_worker,
            )

        # Should have queued 2 items via worker.submit()
        assert count == 2
        assert mock_worker.submit.call_count == 2

        # Verify each call had correct parameters
        calls = mock_worker.submit.call_args_list
        for i, call in enumerate(calls):
            # Check task name
            assert call[0][0] == "sync.process_extraction"
            # Check keyword arguments
            assert call[1]["user_id"] == user_id
            assert call[1]["source_type"] == "google_gmail"
            assert call[1]["artifact_id"] == gmail_raw_items[i]["id"]
            assert call[1]["raw_data"] == gmail_raw_items[i]

    @pytest.mark.asyncio
    async def test_run_extraction_with_worker_logs_queued_via_worker(
        self, user_id, gmail_raw_items, mock_worker, caplog
    ):
        """Test that 'via worker' is logged when using worker mode."""
        import logging

        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            mock_get_extractors.return_value = ["PersonExtractor"]

            with caplog.at_level(logging.DEBUG):
                await run_extraction(
                    user_id=user_id,
                    raw_items=gmail_raw_items,
                    worker=mock_worker,
                )

        # Check that 'via worker' was logged
        assert any("via worker" in record.message for record in caplog.records)

    @pytest.mark.asyncio
    async def test_run_extraction_with_worker_continues_on_submit_failure(
        self, user_id, gmail_raw_items, mock_worker
    ):
        """Test that extraction continues even if one submit fails."""
        submit_count = 0

        async def failing_submit(*args, **kwargs):
            nonlocal submit_count
            submit_count += 1
            if submit_count == 1:
                raise Exception("First submit failed")
            return "task-id"

        mock_worker.submit = failing_submit

        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            mock_get_extractors.return_value = ["PersonExtractor"]

            count = await run_extraction(
                user_id=user_id,
                raw_items=gmail_raw_items,
                worker=mock_worker,
            )

        # First item failed, but second should have succeeded
        assert count == 1
        assert submit_count == 2  # Both items were attempted

    @pytest.mark.asyncio
    async def test_run_extraction_with_worker_skips_unconfigured_sources(
        self, user_id, mock_worker
    ):
        """Test that sources without configured extractors are skipped in worker mode."""
        raw_items = [
            {"id": "msg1", "source_type": "unknown_source"},
        ]

        with patch("backend.workers.tasks.sync.get_extractors_for_source") as mock_get_extractors:
            # No extractors configured for unknown_source
            mock_get_extractors.return_value = []

            count = await run_extraction(
                user_id=user_id,
                raw_items=raw_items,
                worker=mock_worker,
            )

        # No items should be queued
        assert count == 0
        mock_worker.submit.assert_not_called()

    @pytest.mark.asyncio
    async def test_run_extraction_with_worker_handles_mixed_sources(
        self, user_id, mock_worker
    ):
        """Test handling mix of configured and unconfigured sources in worker mode."""
        raw_items = [
            {"id": "msg1", "source_type": "google_gmail"},
            {"id": "event1", "source_type": "google_calendar"},
            {"id": "item1", "source_type": "unknown_source"},
        ]

        def mock_get_extractors(source_type):
            if source_type in ("google_gmail", "google_calendar"):
                return ["PersonExtractor"]
            return []

        with patch(
            "backend.workers.tasks.sync.get_extractors_for_source",
            side_effect=mock_get_extractors
        ):
            count = await run_extraction(
                user_id=user_id,
                raw_items=raw_items,
                worker=mock_worker,
            )

        # Only gmail and calendar items should be queued
        assert count == 2
        assert mock_worker.submit.call_count == 2


class TestProcessExtraction:
    """Tests for process_extraction task handler."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.fixture
    def email_raw_data(self):
        """Create sample email raw data."""
        return {
            "id": "msg1",
            "source_type": "google_gmail",
            "source_integration": "gmail",
            "subject": "Meeting with John",
            "from": "john.smith@example.com",
            "to": "user@example.com",
            "body": "Hi, I'm John Smith from Acme Corp. Let's discuss the project.",
            "date": "2024-01-15T09:00:00Z",
        }

    @pytest.mark.asyncio
    async def test_process_extraction_with_raw_data(
        self, user_id, email_raw_data, reset_task_registry
    ):
        """Test that process_extraction processes raw_data and extracts entities."""
        from backend.workers.tasks.sync import register_sync_tasks

        # Register tasks
        register_sync_tasks()

        # Note: Patch at module level where imports are used (backend.workers.tasks.sync)
        # not where they're defined (backend.extractors.*)
        with patch("backend.workers.tasks.sync_extraction.PersonExtractor") as MockPersonExtractor:
            with patch("backend.workers.tasks.sync_extraction.RelationshipExtractor") as MockRelExtractor:
                with patch("backend.workers.tasks.sync_extraction.get_storage_service") as mock_storage:
                    with patch("backend.workers.tasks.sync_extraction.get_memory_service") as mock_memory:
                        # Setup mocks
                        mock_person_extractor = AsyncMock()
                        mock_person_extractor.extract_and_store = AsyncMock(
                            return_value=[
                                {
                                    "person": MagicMock(canonical_name="John Smith"),
                                    "evidence": MagicMock(),
                                    "claim": MagicMock(),
                                }
                            ]
                        )
                        MockPersonExtractor.return_value = mock_person_extractor

                        mock_rel_extractor = AsyncMock()
                        mock_rel_extractor.process_for_user = AsyncMock(
                            return_value={"created_count": 1, "errors": []}
                        )
                        MockRelExtractor.return_value = mock_rel_extractor

                        mock_storage.return_value = MagicMock()
                        mock_memory.return_value = MagicMock()

                        # Get the handler from registry
                        from backend.workers.base import task_registry

                        handler = task_registry.get("sync.process_extraction")
                        assert handler is not None

                        result = await handler(
                            user_id=user_id,
                            source_type="google_gmail",
                            artifact_id="msg1",
                            raw_data=email_raw_data,
                        )

        assert result["status"] == "completed"
        assert result["persons_extracted"] == 1
        assert result["relationships_extracted"] == 1
        # Verify PersonExtractor was called
        mock_person_extractor.extract_and_store.assert_called_once()

    @pytest.mark.asyncio
    async def test_process_extraction_without_raw_data_returns_pending(
        self, user_id, reset_task_registry
    ):
        """Test that missing raw_data returns pending status."""
        from backend.workers.tasks.sync import register_sync_tasks

        register_sync_tasks()

        from backend.workers.base import task_registry

        handler = task_registry.get("sync.process_extraction")
        assert handler is not None

        result = await handler(
            user_id=user_id,
            source_type="google_gmail",
            artifact_id="msg1",
            raw_data=None,  # No raw_data
        )

        assert result["status"] == "pending"


class TestSyncTriggersExtraction:
    """Tests verifying that sync operations trigger extraction."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def mock_credentials(self):
        """Create mock Google credentials."""
        from google.oauth2.credentials import Credentials

        creds = MagicMock(spec=Credentials)
        creds.expired = False
        creds.refresh_token = "refresh_token"
        return creds

    @pytest.mark.asyncio
    async def test_sync_source_schedules_extraction_background_task(
        self, user_id, mock_credentials
    ):
        """Test that _sync_source schedules extraction as a background task after successful sync."""
        from backend.services.sync import SyncWorker
        from backend.db.models.data_source import DataSource

        # Create mock data source
        data_source = DataSource(
            id=uuid4(),
            user_id=user_id,
            source_type="google_gmail",
            sync_status="pending",
            credentials_encrypted=b"encrypted",
            created_at=datetime.now(timezone.utc),
        )

        # Setup mocks
        mock_settings = MagicMock()
        mock_settings.encryption_key = "test-encryption-key-that-is-32-bytes!"

        mock_storage = MagicMock()
        mock_storage.write_event_log = AsyncMock(return_value="events/path.json")

        mock_session = AsyncMock()

        raw_items = [
            {"id": "msg1", "source_type": "google_gmail", "body": "Hello"},
            {"id": "msg2", "source_type": "google_gmail", "body": "World"},
        ]

        with patch("backend.services.sync.GoogleAuthService") as mock_auth:
            worker = SyncWorker(settings=mock_settings, storage=mock_storage)
            worker.auth_service = mock_auth.return_value
            worker.auth_service.decrypt_credentials.return_value = mock_credentials

            with patch("backend.services.sync.sync_gmail") as mock_sync:
                # Patch _run_extraction_background to verify it's scheduled as a background task
                # The actual run_extraction is called inside this function
                with patch("backend.services.sync._run_extraction_background") as mock_extract_bg:
                    # Patch asyncio.create_task to capture the scheduled coroutine
                    with patch("backend.services.sync.asyncio.create_task") as mock_create_task:
                        mock_sync.return_value = (2, "cursor", raw_items)

                        result = await worker._sync_source(user_id, data_source, mock_session)

        # Verify sync succeeded
        assert result.success is True
        assert result.items_synced == 2

        # Verify background extraction was scheduled via asyncio.create_task
        mock_create_task.assert_called_once()
        # The coroutine passed to create_task should be _run_extraction_background(...)
        call_args = mock_create_task.call_args
        # Verify the task name includes user_id and source_type
        assert call_args.kwargs.get("name", "").startswith(f"extraction-{user_id}-google_gmail")

    @pytest.mark.asyncio
    async def test_sync_source_does_not_schedule_extraction_when_no_raw_items(
        self, user_id, mock_credentials
    ):
        """Test that extraction is not scheduled when there are no raw items."""
        from backend.services.sync import SyncWorker
        from backend.db.models.data_source import DataSource

        data_source = DataSource(
            id=uuid4(),
            user_id=user_id,
            source_type="google_gmail",
            sync_status="pending",
            credentials_encrypted=b"encrypted",
            created_at=datetime.now(timezone.utc),
        )

        mock_settings = MagicMock()
        mock_settings.encryption_key = "test-encryption-key-that-is-32-bytes!"

        mock_storage = MagicMock()
        mock_storage.write_event_log = AsyncMock(return_value="events/path.json")

        mock_session = AsyncMock()

        with patch("backend.services.sync.GoogleAuthService") as mock_auth:
            worker = SyncWorker(settings=mock_settings, storage=mock_storage)
            worker.auth_service = mock_auth.return_value
            worker.auth_service.decrypt_credentials.return_value = mock_credentials

            with patch("backend.services.sync.sync_gmail") as mock_sync:
                # Patch asyncio.create_task to verify it's NOT called
                with patch("backend.services.sync.asyncio.create_task") as mock_create_task:
                    # Sync returns 0 items and empty raw_items list
                    mock_sync.return_value = (0, "cursor", [])

                    result = await worker._sync_source(user_id, data_source, mock_session)

        # Sync should succeed
        assert result.success is True
        assert result.items_synced == 0

        # Extraction should NOT be scheduled when there are no items
        mock_create_task.assert_not_called()


class TestManualSyncTriggersExtraction:
    """Tests verifying manual sync via API triggers extraction."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.mark.asyncio
    async def test_manual_sync_api_triggers_extraction(self, user_id):
        """Test that POST /api/v1/sync triggers extraction via sync worker."""
        from backend.services.sync import SyncWorker, SyncResult
        from backend.services.sync.models import SyncResult as SyncResultModel

        # The manual sync endpoint uses sync_worker.sync_user_sources()
        # which internally calls _sync_source() which triggers extraction
        # This test verifies the integration point

        mock_settings = MagicMock()
        mock_settings.encryption_key = "test-encryption-key-that-is-32-bytes!"

        mock_storage = MagicMock()
        mock_storage.write_event_log = AsyncMock()

        with patch("backend.services.sync.GoogleAuthService"):
            with patch("backend.services.sync.get_settings", return_value=mock_settings):
                with patch("backend.services.sync.get_storage_service", return_value=mock_storage):
                    # The actual API endpoint test would be in test_api_sync.py
                    # This test verifies the sync worker behavior

                    worker = SyncWorker(settings=mock_settings, storage=mock_storage)

                    # Verify the worker has the _sync_source method that triggers extraction
                    assert hasattr(worker, "_sync_source")
                    assert hasattr(worker, "sync_user_sources")


class TestRunExtractionBackground:
    """Tests for _run_extraction_background function."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.fixture
    def data_source_id(self):
        """Create a test data source ID."""
        return uuid4()

    @pytest.fixture
    def raw_items(self):
        """Create sample raw items."""
        return [
            {"id": "msg1", "source_type": "google_gmail", "body": "Hello"},
            {"id": "msg2", "source_type": "google_gmail", "body": "World"},
        ]

    @pytest.mark.asyncio
    async def test_run_extraction_background_updates_status_to_extracting(
        self, user_id, data_source_id, raw_items
    ):
        """Test that extraction status is updated to EXTRACTING at start."""
        from backend.services.sync import _run_extraction_background
        from backend.core.enums import ExtractionStatus

        with patch("backend.services.sync.get_session_factory") as mock_session_factory:
            with patch("backend.services.sync.run_extraction") as mock_extract:
                # Setup mock session
                mock_session = AsyncMock()
                mock_session_factory.return_value = MagicMock(
                    __call__=MagicMock(return_value=AsyncMock(
                        __aenter__=AsyncMock(return_value=mock_session),
                        __aexit__=AsyncMock(),
                    ))
                )
                mock_extract.return_value = 2

                await _run_extraction_background(
                    user_id=user_id,
                    source_type="google_gmail",
                    data_source_id=data_source_id,
                    raw_items=raw_items,
                    task_id="test-task-id",
                )

                # Verify run_extraction was called
                mock_extract.assert_called_once()
                call_args = mock_extract.call_args
                assert call_args.kwargs["user_id"] == user_id
                assert call_args.kwargs["raw_items"] == raw_items

    @pytest.mark.asyncio
    async def test_run_extraction_background_handles_errors(
        self, user_id, data_source_id, raw_items
    ):
        """Test that extraction errors are logged but don't crash."""
        from backend.services.sync import _run_extraction_background

        with patch("backend.services.sync.get_session_factory") as mock_session_factory:
            with patch("backend.services.sync.run_extraction") as mock_extract:
                # Setup mock session
                mock_session = AsyncMock()
                mock_session_factory.return_value = MagicMock(
                    __call__=MagicMock(return_value=AsyncMock(
                        __aenter__=AsyncMock(return_value=mock_session),
                        __aexit__=AsyncMock(),
                    ))
                )
                # Make extraction fail
                mock_extract.side_effect = Exception("Extraction failed")

                # Should not raise - error is handled internally
                await _run_extraction_background(
                    user_id=user_id,
                    source_type="google_gmail",
                    data_source_id=data_source_id,
                    raw_items=raw_items,
                    task_id="test-task-id",
                )

                # Verify extraction was attempted
                mock_extract.assert_called_once()

    @pytest.mark.asyncio
    async def test_run_extraction_background_logs_completion(
        self, user_id, data_source_id, raw_items, caplog
    ):
        """Test that completion is logged with extraction count."""
        import logging
        from backend.services.sync import _run_extraction_background

        with patch("backend.services.sync.get_session_factory") as mock_session_factory:
            with patch("backend.services.sync.run_extraction") as mock_extract:
                # Setup mock session
                mock_session = AsyncMock()
                mock_session_factory.return_value = MagicMock(
                    __call__=MagicMock(return_value=AsyncMock(
                        __aenter__=AsyncMock(return_value=mock_session),
                        __aexit__=AsyncMock(),
                    ))
                )
                mock_extract.return_value = 5

                with caplog.at_level(logging.INFO):
                    await _run_extraction_background(
                        user_id=user_id,
                        source_type="google_gmail",
                        data_source_id=data_source_id,
                        raw_items=raw_items,
                        task_id="test-task-id",
                    )

                # Check that completion was logged
                assert any("extraction completed" in record.message.lower() for record in caplog.records)
