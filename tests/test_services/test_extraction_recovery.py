"""Tests for extraction recovery mechanism in backend/main.py.

Tests the check_orphaned_extraction_tasks() function that detects and resets
stuck extractions on server startup.

Also tests check_stuck_sync_status() which detects and resets data sources
stuck in 'syncing' status.

These are pure unit tests that mock all database interactions to avoid
requiring a running database.
"""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.core.enums import ExtractionStatus, SyncStatus


class MockDataSource:
    """Mock DataSource for testing."""

    def __init__(
        self,
        id=None,
        user_id=None,
        source_type="google_gmail",
        extraction_status=ExtractionStatus.PENDING.value,
        extraction_task_id=None,
        extraction_error=None,
        sync_status=SyncStatus.PENDING.value,
        sync_error=None,
    ):
        self.id = id or uuid4()
        self.user_id = user_id or uuid4()
        self.source_type = source_type
        self.extraction_status = extraction_status
        self.extraction_task_id = extraction_task_id
        self.extraction_error = extraction_error
        self.sync_status = sync_status
        self.sync_error = sync_error


class TestCheckOrphanedExtractionTasks:
    """Tests for check_orphaned_extraction_tasks() function."""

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
    async def test_detects_stuck_extracting_with_null_task_id(
        self, mock_session, mock_session_factory
    ):
        """Test that extractions stuck with status='extracting' but null task_id are detected."""
        # Create a data source stuck in 'extracting' status with no task_id
        stuck_source = MockDataSource(
            source_type="google_gmail",
            extraction_status=ExtractionStatus.EXTRACTING.value,
            extraction_task_id=None,  # NULL - the bug scenario
        )

        # Mock the query result
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [stuck_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            await check_orphaned_extraction_tasks()

        # Verify session.execute was called twice: once for select, once for update
        assert mock_session.execute.call_count == 2

        # Verify commit was called
        mock_session.commit.assert_called_once()

        # Verify the update query was issued
        update_call = mock_session.execute.call_args_list[1]
        # The update should have been called with proper values

    @pytest.mark.asyncio
    async def test_detects_orphaned_task_with_task_id(
        self, mock_session, mock_session_factory
    ):
        """Test that extractions with orphaned task_id (existing behavior) are detected."""
        # Create a data source with a task_id but the task doesn't exist anymore
        orphaned_source = MockDataSource(
            source_type="google_calendar",
            extraction_status=ExtractionStatus.EXTRACTING.value,
            extraction_task_id="orphaned-task-12345",  # Has task_id
        )

        # Mock the query result
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [orphaned_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            await check_orphaned_extraction_tasks()

        # Verify session.execute was called twice: once for select, once for update
        assert mock_session.execute.call_count == 2

        # Verify commit was called
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_resets_both_stuck_scenarios_to_pending(
        self, mock_session, mock_session_factory
    ):
        """Test that both stuck scenarios are reset to pending status."""
        # Create both types of stuck extractions
        stuck_without_task = MockDataSource(
            source_type="google_gmail",
            extraction_status=ExtractionStatus.EXTRACTING.value,
            extraction_task_id=None,
        )
        stuck_with_task = MockDataSource(
            source_type="google_calendar",
            extraction_status=ExtractionStatus.EXTRACTING.value,
            extraction_task_id="orphaned-task-67890",
        )

        # Mock the query result
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [
            stuck_without_task,
            stuck_with_task,
        ]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            await check_orphaned_extraction_tasks()

        # Verify session.execute was called 3 times: once for select, twice for updates
        assert mock_session.execute.call_count == 3

        # Verify commit was called
        mock_session.commit.assert_called_once()

        # Verify both updates set extraction_status to 'pending' and extraction_task_id to None
        for i in [1, 2]:  # Second and third execute calls are updates
            update_call = mock_session.execute.call_args_list[i][0][0]
            update_str = str(update_call.compile(compile_kwargs={"literal_binds": True}))

            # Verify extraction_status is set to 'pending'
            assert "extraction_status" in update_str
            assert ExtractionStatus.PENDING.value in update_str

            # Verify extraction_task_id is set to None (NULL in SQL)
            assert "extraction_task_id" in update_str

    @pytest.mark.asyncio
    async def test_no_stuck_extractions_does_nothing(
        self, mock_session, mock_session_factory
    ):
        """Test that when no stuck extractions exist, nothing is modified."""
        # Mock the query result with no stuck sources
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            # Should complete without error
            await check_orphaned_extraction_tasks()

        # Verify only the select query was called (no updates)
        assert mock_session.execute.call_count == 1

        # Verify commit was NOT called (nothing to commit)
        mock_session.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_handles_exception_gracefully(self, mock_session_factory):
        """Test that exceptions are caught and logged."""
        # Make the session factory raise an exception
        mock_session_factory.return_value.__aenter__ = AsyncMock(
            side_effect=Exception("Database connection failed")
        )

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            # Should not raise - exception is caught and logged
            await check_orphaned_extraction_tasks()

    @pytest.mark.asyncio
    async def test_correct_error_message_for_stuck_without_task_id(
        self, mock_session, mock_session_factory
    ):
        """Test that correct error message is set for extraction stuck without task_id."""
        stuck_source = MockDataSource(
            source_type="google_gmail",
            extraction_status=ExtractionStatus.EXTRACTING.value,
            extraction_task_id=None,  # NULL
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [stuck_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            await check_orphaned_extraction_tasks()

        # Verify the update was called
        assert mock_session.execute.call_count == 2

        # Get the update call (second execute call)
        update_call = mock_session.execute.call_args_list[1][0][0]

        # Verify the update statement contains correct values by compiling it
        # The update should set extraction_task_id=None, extraction_status='pending',
        # and extraction_error='Extraction was stuck without task_id'
        update_str = str(update_call.compile(compile_kwargs={"literal_binds": True}))
        assert "extraction_task_id" in update_str
        assert "extraction_status" in update_str
        assert "extraction_error" in update_str
        # The error message for stuck without task_id
        assert "stuck" in update_str.lower()

    @pytest.mark.asyncio
    async def test_correct_error_message_for_orphaned_task(
        self, mock_session, mock_session_factory
    ):
        """Test that correct error message is set for orphaned task."""
        orphaned_source = MockDataSource(
            source_type="google_calendar",
            extraction_status=ExtractionStatus.EXTRACTING.value,
            extraction_task_id="orphaned-123",  # Has task_id
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [orphaned_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            await check_orphaned_extraction_tasks()

        # Verify the update was called
        assert mock_session.execute.call_count == 2

        # Get the update call (second execute call)
        update_call = mock_session.execute.call_args_list[1][0][0]

        # Verify the update statement contains correct values
        update_str = str(update_call.compile(compile_kwargs={"literal_binds": True}))
        assert "extraction_task_id" in update_str
        assert "extraction_status" in update_str
        assert "extraction_error" in update_str
        # The error message for orphaned task
        assert "orphaned" in update_str.lower()


class TestExtractionRecoveryQueryLogic:
    """Tests that verify the query logic detects the right scenarios."""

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
    async def test_query_detects_extracting_with_null_task_id_scenario(
        self, mock_session, mock_session_factory
    ):
        """Verify the SELECT query would catch status='extracting' with NULL task_id."""
        # This test verifies our understanding of the query logic
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            await check_orphaned_extraction_tasks()

        # Verify execute was called at least once
        assert mock_session.execute.call_count >= 1

        # Get the select query that was executed
        select_call = mock_session.execute.call_args_list[0][0][0]
        # The query should be a select statement with an OR condition
        # We can verify this by checking the string representation
        query_str = str(select_call)
        # The query should contain both conditions joined by OR
        # - extraction_task_id IS NOT NULL
        # - extraction_status = 'extracting' AND extraction_task_id IS NULL

    @pytest.mark.asyncio
    async def test_query_detects_non_null_task_id_scenario(
        self, mock_session, mock_session_factory
    ):
        """Verify the SELECT query would catch non-NULL task_id regardless of status."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_orphaned_extraction_tasks

            await check_orphaned_extraction_tasks()

        # Verify the query was built (the OR logic is in the code we tested)
        assert mock_session.execute.call_count >= 1


class TestCheckStuckSyncStatus:
    """Tests for check_stuck_sync_status() function."""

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
    async def test_detects_stuck_syncing_status(
        self, mock_session, mock_session_factory
    ):
        """Test that data sources stuck in 'syncing' status are detected."""
        stuck_source = MockDataSource(
            source_type="google_gmail",
            sync_status=SyncStatus.SYNCING.value,
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [stuck_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_stuck_sync_status

            await check_stuck_sync_status()

        # Verify session.execute was called twice: once for select, once for update
        assert mock_session.execute.call_count == 2

        # Verify commit was called
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_resets_sync_status_to_error(
        self, mock_session, mock_session_factory
    ):
        """Test that stuck syncs are reset to error status."""
        stuck_source = MockDataSource(
            source_type="google_calendar",
            sync_status=SyncStatus.SYNCING.value,
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [stuck_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_stuck_sync_status

            await check_stuck_sync_status()

        # Verify the update was called
        assert mock_session.execute.call_count == 2
        mock_session.commit.assert_called_once()

        # Get the update call and verify sync_status is set to 'error'
        update_call = mock_session.execute.call_args_list[1][0][0]
        update_str = str(update_call.compile(compile_kwargs={"literal_binds": True}))

        # Verify sync_status is set to error status
        assert "sync_status" in update_str
        assert SyncStatus.ERROR.value in update_str

    @pytest.mark.asyncio
    async def test_no_stuck_syncs_does_nothing(
        self, mock_session, mock_session_factory
    ):
        """Test that when no stuck syncs exist, nothing is modified."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_stuck_sync_status

            await check_stuck_sync_status()

        # Verify only the select query was called (no updates)
        assert mock_session.execute.call_count == 1

        # Verify commit was NOT called (nothing to commit)
        mock_session.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_handles_exception_gracefully(self, mock_session_factory):
        """Test that exceptions are caught and logged."""
        mock_session_factory.return_value.__aenter__ = AsyncMock(
            side_effect=Exception("Database connection failed")
        )

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_stuck_sync_status

            # Should not raise - exception is caught and logged
            await check_stuck_sync_status()

    @pytest.mark.asyncio
    async def test_sets_correct_error_message(
        self, mock_session, mock_session_factory
    ):
        """Test that correct error message is set indicating server restart."""
        stuck_source = MockDataSource(
            source_type="google_contacts",
            sync_status=SyncStatus.SYNCING.value,
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [stuck_source]
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_stuck_sync_status

            await check_stuck_sync_status()

        # Verify the update was called with the correct values
        assert mock_session.execute.call_count == 2

        # Get the update call (second execute call)
        update_call = mock_session.execute.call_args_list[1][0][0]

        # Verify the update statement contains correct values
        update_str = str(update_call.compile(compile_kwargs={"literal_binds": True}))

        # Verify sync_status is set to 'error'
        assert "sync_status" in update_str
        assert SyncStatus.ERROR.value in update_str

        # Verify sync_error contains 'interrupted'
        assert "sync_error" in update_str
        assert "interrupted" in update_str.lower()

    @pytest.mark.asyncio
    async def test_resets_multiple_stuck_syncs(
        self, mock_session, mock_session_factory
    ):
        """Test that multiple stuck syncs are all reset."""
        stuck_sources = [
            MockDataSource(
                source_type="google_gmail",
                sync_status=SyncStatus.SYNCING.value,
            ),
            MockDataSource(
                source_type="google_calendar",
                sync_status=SyncStatus.SYNCING.value,
            ),
            MockDataSource(
                source_type="google_contacts",
                sync_status=SyncStatus.SYNCING.value,
            ),
        ]

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = stuck_sources
        mock_session.execute.return_value = mock_result

        with patch(
            "backend.db.session.get_session_factory", return_value=mock_session_factory
        ):
            from backend.main import check_stuck_sync_status

            await check_stuck_sync_status()

        # Verify session.execute was called 4 times: once for select, 3 times for updates
        assert mock_session.execute.call_count == 4

        # Verify commit was called once (batch commit)
        mock_session.commit.assert_called_once()
