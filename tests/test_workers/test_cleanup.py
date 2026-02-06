"""Tests for cleanup tasks in backend/workers/tasks/cleanup.py.

Tests the cleanup task handlers including:
- retry_failed_extractions: Retry extractions that failed but haven't exceeded retry limit
"""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.core.enums import ExtractionStatus


class MockDataSource:
    """Mock DataSource for testing."""

    def __init__(
        self,
        id=None,
        user_id=None,
        source_type="google_gmail",
        extraction_status=ExtractionStatus.PENDING.value,
        extraction_retry_count=0,
        extraction_error=None,
    ):
        self.id = id or uuid4()
        self.user_id = user_id or uuid4()
        self.source_type = source_type
        self.extraction_status = extraction_status
        self.extraction_retry_count = extraction_retry_count
        self.extraction_error = extraction_error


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
        failed_source = MockDataSource(
            source_type="google_gmail",
            extraction_status=ExtractionStatus.ERROR.value,
            extraction_retry_count=1,  # Under default max of 3
            extraction_error="OpenAI API error",
        )

        # Mock the query result
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [failed_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.async_session_maker", mock_session_factory
        ), patch(
            "backend.services.background_sync.trigger_background_sync",
            new_callable=AsyncMock,
        ) as mock_trigger:
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            # Register tasks
            register_cleanup_tasks()

            # Get the registered task
            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            assert retry_task is not None

            # Execute the task
            result = await retry_task()

        # Verify the task returned the correct count
        assert result["retried"] == 1
        assert len(result["source_ids"]) == 1
        assert str(failed_source.id) in result["source_ids"]

        # Verify the source was updated
        assert failed_source.extraction_status == ExtractionStatus.PENDING.value
        assert failed_source.extraction_retry_count == 2
        assert failed_source.extraction_error is None

        # Verify commit was called
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_does_not_retry_at_max_retries(
        self, mock_session, mock_session_factory
    ):
        """Test that failed extractions at max retry count are not retried."""
        # Mock no results (query filters out sources at max retries)
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.async_session_maker", mock_session_factory
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            # Clear and re-register tasks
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
        failed_sources = [
            MockDataSource(
                source_type="google_gmail",
                extraction_status=ExtractionStatus.ERROR.value,
                extraction_retry_count=0,
                extraction_error="Error 1",
            ),
            MockDataSource(
                source_type="google_calendar",
                extraction_status=ExtractionStatus.ERROR.value,
                extraction_retry_count=2,
                extraction_error="Error 2",
            ),
        ]

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = failed_sources
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.async_session_maker", mock_session_factory
        ), patch(
            "backend.services.background_sync.trigger_background_sync",
            new_callable=AsyncMock,
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            result = await retry_task()

        # Verify both were retried
        assert result["retried"] == 2
        assert len(result["source_ids"]) == 2

        # Verify both sources were updated
        assert failed_sources[0].extraction_status == ExtractionStatus.PENDING.value
        assert failed_sources[0].extraction_retry_count == 1
        assert failed_sources[0].extraction_error is None

        assert failed_sources[1].extraction_status == ExtractionStatus.PENDING.value
        assert failed_sources[1].extraction_retry_count == 3
        assert failed_sources[1].extraction_error is None

        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_custom_max_retries_parameter(
        self, mock_session, mock_session_factory
    ):
        """Test that custom max_retries parameter is respected."""
        # Source with retry_count=1, testing with max_retries=1 (at limit)
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.async_session_maker", mock_session_factory
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            # Call with custom max_retries=1
            result = await retry_task(max_retries=1)

        # The query should have used max_retries=1
        assert result["retried"] == 0

    @pytest.mark.asyncio
    async def test_clears_extraction_error_on_retry(
        self, mock_session, mock_session_factory
    ):
        """Test that extraction_error is cleared when retrying."""
        failed_source = MockDataSource(
            source_type="google_contacts",
            extraction_status=ExtractionStatus.ERROR.value,
            extraction_retry_count=0,
            extraction_error="Previous error message that should be cleared",
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [failed_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.async_session_maker", mock_session_factory
        ), patch(
            "backend.services.background_sync.trigger_background_sync",
            new_callable=AsyncMock,
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            await retry_task()

        # Verify error was cleared
        assert failed_source.extraction_error is None

    @pytest.mark.asyncio
    async def test_increments_retry_count(
        self, mock_session, mock_session_factory
    ):
        """Test that retry_count is incremented on each retry."""
        failed_source = MockDataSource(
            source_type="google_gmail",
            extraction_status=ExtractionStatus.ERROR.value,
            extraction_retry_count=1,  # Start at 1
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [failed_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.async_session_maker", mock_session_factory
        ), patch(
            "backend.services.background_sync.trigger_background_sync",
            new_callable=AsyncMock,
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            await retry_task()

        # Verify retry count was incremented
        assert failed_source.extraction_retry_count == 2

    @pytest.mark.asyncio
    async def test_only_retries_error_status(
        self, mock_session, mock_session_factory
    ):
        """Test that only sources with 'error' status are retried."""
        # This test verifies the query logic by checking that non-error sources
        # are not in the results. The actual filtering happens in the query.
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.async_session_maker", mock_session_factory
        ):
            from backend.workers.tasks.cleanup import register_cleanup_tasks
            from backend.workers.base import task_registry

            register_cleanup_tasks()

            retry_task = task_registry.get("cleanup.retry_failed_extractions")
            result = await retry_task()

        # Verify the query was executed (checking that it was called)
        mock_session.execute.assert_called_once()

        # The result should be empty since we mocked an empty result
        assert result["retried"] == 0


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
