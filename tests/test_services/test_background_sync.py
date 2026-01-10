"""Tests for background sync service."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.services.background_sync import (
    trigger_background_sync,
    _run_sync_with_retries,
    get_running_sync_for_user,
    is_sync_running_for_user,
    cancel_sync_for_user,
    _running_sync_tasks,
)
from backend.services.sync.models import SyncResult


class TestBackgroundSync:
    """Tests for background sync service functions."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture(autouse=True)
    def clear_running_tasks(self):
        """Clear running tasks before and after each test."""
        _running_sync_tasks.clear()
        yield
        _running_sync_tasks.clear()

    @pytest.fixture
    def mock_sync_worker(self):
        """Create a mock sync worker."""
        worker = MagicMock()
        worker.sync_user_sources = AsyncMock(
            return_value=[
                SyncResult(source_type="google_gmail", success=True, items_synced=10),
            ]
        )
        return worker

    @pytest.fixture
    def mock_session_factory(self):
        """Create a mock session factory."""
        mock_session = AsyncMock()
        mock_factory = MagicMock()

        # Create async context manager that yields mock_session
        async_cm = AsyncMock()
        async_cm.__aenter__.return_value = mock_session
        async_cm.__aexit__.return_value = None
        mock_factory.return_value = async_cm

        return mock_factory

    # Test trigger_background_sync

    @pytest.mark.asyncio
    async def test_trigger_background_sync_creates_task(
        self, user_id, mock_sync_worker, mock_session_factory
    ):
        """Test that trigger_background_sync creates and tracks a task."""
        with patch("backend.services.background_sync.get_sync_worker") as mock_get_worker:
            with patch("backend.services.background_sync.get_session_factory") as mock_get_factory:
                mock_get_worker.return_value = mock_sync_worker
                mock_get_factory.return_value = mock_session_factory

                await trigger_background_sync(user_id)

                # Give the task time to start
                await asyncio.sleep(0.1)

                # Task should be tracked (or already completed)
                # Check that sync was called
                mock_sync_worker.sync_user_sources.assert_called()

    @pytest.mark.asyncio
    async def test_trigger_background_sync_with_source_types(
        self, user_id, mock_sync_worker, mock_session_factory
    ):
        """Test triggering sync with specific source types."""
        with patch("backend.services.background_sync.get_sync_worker") as mock_get_worker:
            with patch("backend.services.background_sync.get_session_factory") as mock_get_factory:
                mock_get_worker.return_value = mock_sync_worker
                mock_get_factory.return_value = mock_session_factory

                await trigger_background_sync(
                    user_id,
                    source_types=["google_gmail", "google_calendar"],
                )

                await asyncio.sleep(0.1)

                call_kwargs = mock_sync_worker.sync_user_sources.call_args[1]
                assert call_kwargs["source_types"] == ["google_gmail", "google_calendar"]

    @pytest.mark.asyncio
    async def test_trigger_background_sync_does_not_block(self, user_id):
        """Test that trigger_background_sync returns immediately."""
        slow_sync = AsyncMock(side_effect=lambda **kwargs: asyncio.sleep(10))

        mock_worker = MagicMock()
        mock_worker.sync_user_sources = slow_sync

        mock_session = AsyncMock()
        mock_factory = MagicMock()
        async_cm = AsyncMock()
        async_cm.__aenter__.return_value = mock_session
        async_cm.__aexit__.return_value = None
        mock_factory.return_value = async_cm

        with patch("backend.services.background_sync.get_sync_worker") as mock_get_worker:
            with patch("backend.services.background_sync.get_session_factory") as mock_get_factory:
                mock_get_worker.return_value = mock_worker
                mock_get_factory.return_value = mock_factory

                # This should return immediately, not wait for the slow sync
                import time

                start = time.monotonic()
                await trigger_background_sync(user_id)
                elapsed = time.monotonic() - start

                # Should return in less than 1 second
                assert elapsed < 1.0

                # Cancel the slow task
                await cancel_sync_for_user(user_id)

    # Test _run_sync_with_retries

    @pytest.mark.asyncio
    async def test_run_sync_with_retries_success_on_first_attempt(
        self, user_id, mock_sync_worker, mock_session_factory
    ):
        """Test successful sync on first attempt."""
        with patch("backend.services.background_sync.get_sync_worker") as mock_get_worker:
            with patch("backend.services.background_sync.get_session_factory") as mock_get_factory:
                mock_get_worker.return_value = mock_sync_worker
                mock_get_factory.return_value = mock_session_factory

                await _run_sync_with_retries(
                    user_id=user_id,
                    source_types=None,
                    max_retries=2,
                    retry_delay_seconds=0.1,
                )

                # Should only be called once on success
                assert mock_sync_worker.sync_user_sources.call_count == 1

    @pytest.mark.asyncio
    async def test_run_sync_with_retries_retries_on_failure(
        self, user_id, mock_session_factory
    ):
        """Test that sync retries on failure."""
        mock_worker = MagicMock()
        mock_worker.sync_user_sources = AsyncMock(
            side_effect=[
                Exception("Network error"),
                Exception("Timeout"),
                [SyncResult(source_type="google_gmail", success=True, items_synced=5)],
            ]
        )

        with patch("backend.services.background_sync.get_sync_worker") as mock_get_worker:
            with patch("backend.services.background_sync.get_session_factory") as mock_get_factory:
                mock_get_worker.return_value = mock_worker
                mock_get_factory.return_value = mock_session_factory

                await _run_sync_with_retries(
                    user_id=user_id,
                    source_types=None,
                    max_retries=2,
                    retry_delay_seconds=0.01,  # Fast retries for tests
                )

                # Should be called 3 times (1 initial + 2 retries)
                assert mock_worker.sync_user_sources.call_count == 3

    @pytest.mark.asyncio
    async def test_run_sync_with_retries_exhausts_retries(
        self, user_id, mock_session_factory
    ):
        """Test that sync stops after max retries."""
        mock_worker = MagicMock()
        mock_worker.sync_user_sources = AsyncMock(
            side_effect=Exception("Persistent failure")
        )

        with patch("backend.services.background_sync.get_sync_worker") as mock_get_worker:
            with patch("backend.services.background_sync.get_session_factory") as mock_get_factory:
                mock_get_worker.return_value = mock_worker
                mock_get_factory.return_value = mock_session_factory

                # Should not raise, just log error
                await _run_sync_with_retries(
                    user_id=user_id,
                    source_types=None,
                    max_retries=2,
                    retry_delay_seconds=0.01,
                )

                # Should be called 3 times (1 initial + 2 retries)
                assert mock_worker.sync_user_sources.call_count == 3

    @pytest.mark.asyncio
    async def test_run_sync_with_retries_no_retry_on_partial_success(
        self, user_id, mock_session_factory
    ):
        """Test that partial success (some sources fail) doesn't retry."""
        mock_worker = MagicMock()
        mock_worker.sync_user_sources = AsyncMock(
            return_value=[
                SyncResult(source_type="google_gmail", success=True, items_synced=10),
                SyncResult(source_type="google_calendar", success=False, error="API error"),
            ]
        )

        with patch("backend.services.background_sync.get_sync_worker") as mock_get_worker:
            with patch("backend.services.background_sync.get_session_factory") as mock_get_factory:
                mock_get_worker.return_value = mock_worker
                mock_get_factory.return_value = mock_session_factory

                await _run_sync_with_retries(
                    user_id=user_id,
                    source_types=None,
                    max_retries=2,
                    retry_delay_seconds=0.01,
                )

                # Should only be called once - partial success is not retried
                assert mock_worker.sync_user_sources.call_count == 1

    # Test task tracking functions

    @pytest.mark.asyncio
    async def test_get_running_sync_for_user(self, user_id):
        """Test getting the running sync task for a user."""
        # Initially no task
        assert get_running_sync_for_user(user_id) is None

        # Create a slow task
        async def slow_task():
            await asyncio.sleep(10)

        task = asyncio.create_task(slow_task())
        _running_sync_tasks[user_id] = task

        # Now should return the task
        assert get_running_sync_for_user(user_id) is task

        # Cleanup
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_is_sync_running_for_user(self, user_id):
        """Test checking if sync is running for a user."""
        # Initially not running
        assert is_sync_running_for_user(user_id) is False

        # Create a running task
        async def slow_task():
            await asyncio.sleep(10)

        task = asyncio.create_task(slow_task())
        _running_sync_tasks[user_id] = task

        # Now should be running
        assert is_sync_running_for_user(user_id) is True

        # Cleanup
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

        # After cancellation, should not be running
        assert is_sync_running_for_user(user_id) is False

    @pytest.mark.asyncio
    async def test_cancel_sync_for_user(self, user_id):
        """Test cancelling a running sync for a user."""
        # No task to cancel
        result = await cancel_sync_for_user(user_id)
        assert result is False

        # Create a running task
        async def slow_task():
            await asyncio.sleep(10)

        task = asyncio.create_task(slow_task())
        _running_sync_tasks[user_id] = task

        # Cancel it
        result = await cancel_sync_for_user(user_id)
        assert result is True
        assert task.cancelled()

        # Task should be removed from tracking
        assert user_id not in _running_sync_tasks


class TestBackgroundSyncIntegration:
    """Integration tests for background sync with OAuth callback."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture(autouse=True)
    def clear_running_tasks(self):
        """Clear running tasks before and after each test."""
        _running_sync_tasks.clear()
        yield
        _running_sync_tasks.clear()

    @pytest.mark.asyncio
    async def test_sync_starts_within_expected_time(
        self, user_id
    ):
        """Test that sync starts within 5 seconds of being triggered."""
        sync_started = asyncio.Event()

        async def mock_sync_user_sources(**kwargs):
            sync_started.set()
            return [SyncResult(source_type="google_gmail", success=True, items_synced=1)]

        mock_worker = MagicMock()
        mock_worker.sync_user_sources = mock_sync_user_sources

        mock_session = AsyncMock()
        mock_factory = MagicMock()
        async_cm = AsyncMock()
        async_cm.__aenter__.return_value = mock_session
        async_cm.__aexit__.return_value = None
        mock_factory.return_value = async_cm

        with patch("backend.services.background_sync.get_sync_worker") as mock_get_worker:
            with patch("backend.services.background_sync.get_session_factory") as mock_get_factory:
                mock_get_worker.return_value = mock_worker
                mock_get_factory.return_value = mock_factory

                import time

                start = time.monotonic()
                await trigger_background_sync(user_id)

                # Wait for sync to start (with timeout)
                try:
                    await asyncio.wait_for(sync_started.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    pytest.fail("Sync did not start within 5 seconds")

                elapsed = time.monotonic() - start

                # Should start quickly (well under 5 seconds)
                assert elapsed < 5.0
