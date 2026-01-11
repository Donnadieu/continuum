"""Tests for periodic sync task (sync.all_users)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.services.sync.models import SyncResult
from backend.workers.tasks.sync import PeriodicSyncStats


class TestPeriodicSyncStats:
    """Tests for PeriodicSyncStats dataclass."""

    def test_periodic_sync_stats_defaults(self):
        """Test default values for PeriodicSyncStats."""
        stats = PeriodicSyncStats()

        assert stats.users_checked == 0
        assert stats.users_synced == 0
        assert stats.users_with_errors == 0
        assert stats.total_sources_synced == 0
        assert stats.total_sources_failed == 0
        assert stats.errors == []

    def test_periodic_sync_stats_to_dict(self):
        """Test converting stats to dictionary."""
        stats = PeriodicSyncStats(
            users_checked=10,
            users_synced=8,
            users_with_errors=2,
            total_sources_synced=20,
            total_sources_failed=3,
            errors=["Error 1", "Error 2"],
        )

        data = stats.to_dict()

        assert data["users_checked"] == 10
        assert data["users_synced"] == 8
        assert data["users_with_errors"] == 2
        assert data["total_sources_synced"] == 20
        assert data["total_sources_failed"] == 3
        assert data["errors"] == ["Error 1", "Error 2"]

    def test_periodic_sync_stats_errors_initialized(self):
        """Test that errors list is properly initialized."""
        stats = PeriodicSyncStats(users_checked=5)
        assert stats.errors == []

        # Verify it's a new list, not shared
        stats.errors.append("test")
        stats2 = PeriodicSyncStats()
        assert stats2.errors == []


def create_mock_session_maker(mock_session):
    """Helper to create a mock async_session_maker that returns a context manager."""
    async_cm = AsyncMock()
    async_cm.__aenter__.return_value = mock_session
    async_cm.__aexit__.return_value = None

    # async_session_maker returns a factory that creates context managers
    def session_factory():
        return async_cm

    return session_factory


class TestSyncAllUsersTask:
    """Tests for sync.all_users task handler."""

    @pytest.fixture
    def user_ids(self):
        """Create multiple test user IDs."""
        return [uuid4() for _ in range(3)]

    @pytest.mark.asyncio
    async def test_sync_all_users_no_stale_users(self, reset_task_registry):
        """Test sync_all_users when no users need syncing."""
        from backend.workers.tasks.sync import register_sync_tasks
        from backend.workers.base import task_registry

        # Register tasks
        register_sync_tasks()

        # Create fresh mocks
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_session_maker = create_mock_session_maker(mock_session)

        with patch(
            "backend.db.session.async_session_maker", mock_session_maker
        ):
            task = task_registry.get("sync.all_users")
            result = await task(stale_hours=24)

        assert result["users_checked"] == 0
        assert result["users_synced"] == 0
        assert result["users_with_errors"] == 0

    @pytest.mark.asyncio
    async def test_sync_all_users_with_stale_users(self, user_ids, reset_task_registry):
        """Test sync_all_users with users that need syncing."""
        from backend.workers.tasks.sync import register_sync_tasks
        from backend.workers.base import task_registry

        register_sync_tasks()

        # Create fresh mocks
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(uid,) for uid in user_ids]
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_session_maker = create_mock_session_maker(mock_session)

        mock_sync_worker = MagicMock()
        mock_sync_worker.sync_user_sources = AsyncMock(
            return_value=[
                SyncResult(source_type="google_gmail", success=True, items_synced=10),
                SyncResult(source_type="google_calendar", success=True, items_synced=5),
            ]
        )

        with patch(
            "backend.db.session.async_session_maker", mock_session_maker
        ):
            with patch(
                "backend.services.sync.get_sync_worker", return_value=mock_sync_worker
            ):
                task = task_registry.get("sync.all_users")
                result = await task(stale_hours=24)

        assert result["users_checked"] == 3
        assert result["users_synced"] == 3
        assert result["users_with_errors"] == 0
        assert result["total_sources_synced"] == 6  # 3 users * 2 sources
        assert result["total_sources_failed"] == 0
        assert mock_sync_worker.sync_user_sources.call_count == 3

    @pytest.mark.asyncio
    async def test_sync_all_users_with_partial_failures(self, user_ids, reset_task_registry):
        """Test sync_all_users handles partial source failures."""
        from backend.workers.tasks.sync import register_sync_tasks
        from backend.workers.base import task_registry

        register_sync_tasks()

        # Create fresh mocks
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(user_ids[0],), (user_ids[1],)]
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_session_maker = create_mock_session_maker(mock_session)

        mock_sync_worker = MagicMock()
        # First user: one source fails, one succeeds
        # Second user: all succeed
        mock_sync_worker.sync_user_sources = AsyncMock(
            side_effect=[
                [
                    SyncResult(source_type="google_gmail", success=True, items_synced=10),
                    SyncResult(
                        source_type="google_calendar",
                        success=False,
                        error="API error",
                    ),
                ],
                [
                    SyncResult(source_type="google_gmail", success=True, items_synced=20),
                ],
            ]
        )

        with patch(
            "backend.db.session.async_session_maker", mock_session_maker
        ):
            with patch(
                "backend.services.sync.get_sync_worker", return_value=mock_sync_worker
            ):
                task = task_registry.get("sync.all_users")
                result = await task(stale_hours=24)

        assert result["users_checked"] == 2
        assert result["users_synced"] == 1  # Only second user fully succeeded
        assert result["users_with_errors"] == 1  # First user had error
        assert result["total_sources_synced"] == 2  # 2 successful sources
        assert result["total_sources_failed"] == 1
        assert len(result["errors"]) == 1
        assert "google_calendar" in result["errors"][0]

    @pytest.mark.asyncio
    async def test_sync_all_users_continues_on_user_exception(
        self, user_ids, reset_task_registry
    ):
        """Test that an exception for one user doesn't stop other users."""
        from backend.workers.tasks.sync import register_sync_tasks
        from backend.workers.base import task_registry

        register_sync_tasks()

        # Create fresh mocks
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(user_ids[0],), (user_ids[1],), (user_ids[2],)]
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_session_maker = create_mock_session_maker(mock_session)

        mock_sync_worker = MagicMock()
        # First user raises exception, second and third succeed
        mock_sync_worker.sync_user_sources = AsyncMock(
            side_effect=[
                Exception("Database connection lost"),
                [SyncResult(source_type="google_gmail", success=True, items_synced=10)],
                [SyncResult(source_type="google_gmail", success=True, items_synced=15)],
            ]
        )

        with patch(
            "backend.db.session.async_session_maker", mock_session_maker
        ):
            with patch(
                "backend.services.sync.get_sync_worker", return_value=mock_sync_worker
            ):
                task = task_registry.get("sync.all_users")
                result = await task(stale_hours=24)

        # All 3 users were checked
        assert result["users_checked"] == 3
        # 2 users synced successfully
        assert result["users_synced"] == 2
        # 1 user had error
        assert result["users_with_errors"] == 1
        assert result["total_sources_synced"] == 2
        # Error should be recorded
        assert len(result["errors"]) == 1
        assert "Database connection lost" in result["errors"][0]

    @pytest.mark.asyncio
    async def test_sync_all_users_error_truncation(self, reset_task_registry):
        """Test that error list is truncated to 100 entries."""
        from backend.workers.tasks.sync import register_sync_tasks
        from backend.workers.base import task_registry

        register_sync_tasks()

        # Create fresh mocks
        mock_session = AsyncMock()
        # Create 150 users
        many_user_ids = [uuid4() for _ in range(150)]
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(uid,) for uid in many_user_ids]
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_session_maker = create_mock_session_maker(mock_session)

        mock_sync_worker = MagicMock()
        # All users fail
        mock_sync_worker.sync_user_sources = AsyncMock(
            side_effect=Exception("Always fails")
        )

        with patch(
            "backend.db.session.async_session_maker", mock_session_maker
        ):
            with patch(
                "backend.services.sync.get_sync_worker", return_value=mock_sync_worker
            ):
                task = task_registry.get("sync.all_users")
                result = await task(stale_hours=24)

        assert result["users_checked"] == 150
        assert result["users_with_errors"] == 150
        # Errors should be truncated to 100
        assert len(result["errors"]) == 100

    @pytest.mark.asyncio
    async def test_sync_all_users_custom_stale_hours(self, reset_task_registry):
        """Test sync_all_users with custom stale_hours parameter."""
        from backend.workers.tasks.sync import register_sync_tasks
        from backend.workers.base import task_registry

        register_sync_tasks()

        # Create fresh mocks
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_session_maker = create_mock_session_maker(mock_session)

        with patch(
            "backend.db.session.async_session_maker", mock_session_maker
        ):
            task = task_registry.get("sync.all_users")
            # Use 12 hours instead of default 24
            result = await task(stale_hours=12)

        # Verify it ran (even with no users)
        assert result["users_checked"] == 0
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_sync_all_users_logs_statistics(self, user_ids, reset_task_registry):
        """Test that sync_all_users logs statistics."""
        from backend.workers.tasks.sync import register_sync_tasks
        from backend.workers.base import task_registry

        register_sync_tasks()

        # Create fresh mocks
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(user_ids[0],)]
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_session_maker = create_mock_session_maker(mock_session)

        mock_sync_worker = MagicMock()
        mock_sync_worker.sync_user_sources = AsyncMock(
            return_value=[
                SyncResult(source_type="google_gmail", success=True, items_synced=10),
            ]
        )

        with patch(
            "backend.db.session.async_session_maker", mock_session_maker
        ):
            with patch(
                "backend.services.sync.get_sync_worker", return_value=mock_sync_worker
            ):
                with patch("backend.workers.tasks.sync.logger") as mock_logger:
                    task = task_registry.get("sync.all_users")
                    await task(stale_hours=24)

                    # Check that statistics were logged
                    mock_logger.info.assert_called()
                    # Find the call that logs completion stats
                    completion_calls = [
                        call
                        for call in mock_logger.info.call_args_list
                        if "Periodic sync completed" in str(call)
                    ]
                    assert len(completion_calls) > 0


class TestSyncAllUsersIntegration:
    """Integration tests for sync.all_users with scheduler."""

    def test_task_is_registered(self, reset_task_registry):
        """Test that sync.all_users task is properly registered."""
        from backend.workers.tasks.sync import register_sync_tasks
        from backend.workers.base import task_registry

        register_sync_tasks()

        task = task_registry.get("sync.all_users")
        assert task is not None
        assert callable(task)

    def test_scheduled_in_main_app(self):
        """Test that sync.all_users is scheduled in main app."""
        # Read the main.py file to verify scheduling
        import inspect
        from backend import main

        source = inspect.getsource(main)

        # Check that sync.all_users is scheduled daily
        assert "sync.all_users" in source
        assert "schedule_daily" in source
        assert "stale_hours=24" in source
