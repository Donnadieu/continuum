"""Tests for cleanup tasks in backend/workers/tasks/cleanup.py.

Tests the cleanup task handlers including:
- retry_failed_extractions: Retry extractions that failed but haven't exceeded retry limit
"""

from unittest.mock import AsyncMock, MagicMock, patch, call
from uuid import uuid4

import pytest

from backend.core.enums import ExtractionStatus


class _Row:
    """Simulates a SQLAlchemy Row returned from UPDATE...RETURNING."""

    def __init__(self, id=None, user_id=None, source_type="google_gmail", extraction_retry_count=1):
        self.id = id or uuid4()
        self.user_id = user_id or uuid4()
        self.source_type = source_type
        self.extraction_retry_count = extraction_retry_count


class TestRetryFailedExtractions:
    """Tests for retry_failed_extractions() cleanup task."""

    @pytest.fixture
    def mock_session(self):
        """Create a mock async session."""
        session = MagicMock()
        session.execute = AsyncMock()
        session.commit = AsyncMock()
        return session

    @pytest.fixture
    def mock_session_factory(self, mock_session):
        """Create a mock session factory that returns the mock session."""
        factory = MagicMock()
        factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        factory.return_value.__aexit__ = AsyncMock(return_value=None)
        return factory

    @pytest.mark.asyncio
    async def test_retries_failed_extraction_under_limit(
        self, mock_session, mock_session_factory
    ):
        """Test that failed extractions with retry_count < max are retried."""
        user_id = uuid4()
        source_id = uuid4()
        returned_row = _Row(
            id=source_id,
            user_id=user_id,
            source_type="google_gmail",
            extraction_retry_count=2,  # Was 1, incremented to 2 by the UPDATE
        )

        # Mock the UPDATE...RETURNING result
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [returned_row]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ), patch(
            "backend.services.background_sync.trigger_background_sync",
            new_callable=AsyncMock,
        ) as mock_trigger, patch(
            "backend.services.background_sync.is_sync_running_for_user",
            return_value=False,
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            assert retry_task is not None

            result = await retry_task()

        # Verify the task returned the correct count
        assert result["retried"] == 1
        assert len(result["source_ids"]) == 1
        assert str(source_id) in result["source_ids"]

        # Verify commit was called
        mock_session.commit.assert_called_once()

        # Verify background sync was triggered
        mock_trigger.assert_called_once_with(user_id, source_types=["google_gmail"])

    @pytest.mark.asyncio
    async def test_does_not_retry_at_max_retries(
        self, mock_session, mock_session_factory
    ):
        """Test that failed extractions at max retry count are not retried."""
        # Mock no results (query filters out sources at max retries)
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            result = await retry_task()

        # Verify nothing was retried
        assert result["retried"] == 0
        assert result["source_ids"] == []

        # Verify commit was NOT called (nothing to commit)
        mock_session.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_retries_multiple_failed_extractions(
        self, mock_session, mock_session_factory
    ):
        """Test that multiple failed extractions are all retried."""
        user_id = uuid4()
        returned_rows = [
            _Row(
                user_id=user_id,
                source_type="google_gmail",
                extraction_retry_count=1,
            ),
            _Row(
                user_id=user_id,
                source_type="google_calendar",
                extraction_retry_count=3,
            ),
        ]

        mock_result = MagicMock()
        mock_result.fetchall.return_value = returned_rows
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ), patch(
            "backend.services.background_sync.trigger_background_sync",
            new_callable=AsyncMock,
        ) as mock_trigger, patch(
            "backend.services.background_sync.is_sync_running_for_user",
            return_value=False,
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            result = await retry_task()

        # Verify both were retried
        assert result["retried"] == 2
        assert len(result["source_ids"]) == 2

        mock_session.commit.assert_called_once()

        # Both sources belong to same user, so one trigger call with both types
        mock_trigger.assert_called_once_with(
            user_id, source_types=["google_gmail", "google_calendar"]
        )

    @pytest.mark.asyncio
    async def test_custom_max_retries_parameter(
        self, mock_session, mock_session_factory
    ):
        """Test that custom max_retries parameter is passed to the UPDATE query."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            result = await retry_task(max_retries=1)

        assert result["retried"] == 0
        # Verify execute was called (the SQL contains the max_retries filter)
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_skips_sync_trigger_when_already_running(
        self, mock_session, mock_session_factory
    ):
        """Test that sync is not triggered when already running for a user."""
        user_id = uuid4()
        returned_row = _Row(
            user_id=user_id,
            source_type="google_gmail",
            extraction_retry_count=1,
        )

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [returned_row]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ), patch(
            "backend.services.background_sync.trigger_background_sync",
            new_callable=AsyncMock,
        ) as mock_trigger, patch(
            "backend.services.background_sync.is_sync_running_for_user",
            return_value=True,  # Sync already running
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            result = await retry_task()

        # Row was reset but sync was not triggered
        assert result["retried"] == 1
        mock_trigger.assert_not_called()

    @pytest.mark.asyncio
    async def test_triggers_sync_per_user(
        self, mock_session, mock_session_factory
    ):
        """Test that sync is triggered once per user, grouping source types."""
        user_a = uuid4()
        user_b = uuid4()
        returned_rows = [
            _Row(user_id=user_a, source_type="google_gmail", extraction_retry_count=1),
            _Row(user_id=user_a, source_type="google_calendar", extraction_retry_count=1),
            _Row(user_id=user_b, source_type="google_contacts", extraction_retry_count=2),
        ]

        mock_result = MagicMock()
        mock_result.fetchall.return_value = returned_rows
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ), patch(
            "backend.services.background_sync.trigger_background_sync",
            new_callable=AsyncMock,
        ) as mock_trigger, patch(
            "backend.services.background_sync.is_sync_running_for_user",
            return_value=False,
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            result = await retry_task()

        assert result["retried"] == 3
        assert mock_trigger.call_count == 2

    @pytest.mark.asyncio
    async def test_no_sync_when_trigger_disabled(
        self, mock_session, mock_session_factory
    ):
        """Test that trigger_sync=False skips sync triggering."""
        returned_row = _Row(extraction_retry_count=1)

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [returned_row]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.workers.tasks.cleanup import reset_failed_extractions

            result = await reset_failed_extractions(trigger_sync=False)

        assert len(result) == 1
        mock_session.commit.assert_called_once()


class TestCleanupTaskRegistration:
    """Tests for cleanup task registration."""

    def test_tasks_are_registered(self):
        """Test that all cleanup tasks are registered properly."""
        from backend.workers.tasks.cleanup import register_cleanup_tasks
        from backend.workers.base import task_registry

        register_cleanup_tasks()

        # Verify all expected tasks are registered
        assert task_registry.get("cleanup.expire_prompts") is not None
        assert task_registry.get("cleanup.purge_old_events") is not None
        assert task_registry.get("cleanup.clean_stale_sessions") is not None
        assert task_registry.get("cleanup.vacuum_embeddings") is not None
        assert task_registry.get("cleanup.retry_failed_extractions") is not None
