"""Tests for EventExtractor integration in extraction pipeline.

Tests verify that:
1. EventExtractor is called for calendar source types
2. Episodes are extracted from calendar data
3. Episodes are saved via MemoryService with correct user_id (UUID)
4. episodes_extracted count is returned correctly
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch, call
from uuid import uuid4, UUID

import pytest

from backend.memory.schemas.episode import EpisodeRecord, EventType, Significance


class TestEventExtractionIntegration:
    """Tests for EventExtractor integration in process_extraction task."""

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.fixture
    def calendar_raw_data(self):
        """Create sample calendar event raw data."""
        return {
            "id": "event-123",
            "source_type": "google_calendar",
            "source_integration": "calendar",
            "summary": "Team Standup",
            "description": "Daily standup meeting",
            "location": "Conference Room A",
            "start": {"dateTime": "2024-01-16T09:00:00Z"},
            "end": {"dateTime": "2024-01-16T09:30:00Z"},
            "attendees": [
                {"email": "alice@example.com", "displayName": "Alice Smith"},
                {"email": "bob@example.com", "displayName": "Bob Jones"},
            ],
        }

    @pytest.fixture
    def mock_episode(self, user_id):
        """Create a mock EpisodeRecord."""
        return EpisodeRecord.create(
            user_id=user_id,
            summary="Team Standup",
            event_type=EventType.MEETING,
            occurred_at=datetime(2024, 1, 16, 9, 0, 0, tzinfo=timezone.utc),
            significance=Significance.MINOR,
            confidence=0.95,
            source_type="calendar",
            source_id="event-123",
        )

    @pytest.mark.asyncio
    async def test_process_extraction_calls_event_extractor_for_calendar(
        self, user_id, calendar_raw_data, mock_episode
    ):
        """Test that process_extraction calls EventExtractor for calendar data."""
        from backend.workers.tasks.sync_extraction import register_extraction_tasks
        from backend.workers.base import task_registry

        # Clear and re-register tasks
        task_registry._handlers.pop("sync.process_extraction", None)
        register_extraction_tasks()

        with patch(
            "backend.workers.tasks.sync_extraction.PersonExtractor"
        ) as MockPersonExtractor:
            with patch(
                "backend.workers.tasks.sync_extraction.RelationshipExtractor"
            ) as MockRelExtractor:
                with patch(
                    "backend.workers.tasks.sync_extraction.EventExtractor"
                ) as MockEventExtractor:
                    with patch(
                        "backend.workers.tasks.sync_extraction.get_storage_service"
                    ) as mock_storage:
                        with patch(
                            "backend.workers.tasks.sync_extraction.get_memory_service"
                        ) as mock_memory:
                            # Setup PersonExtractor mock
                            mock_person_extractor = AsyncMock()
                            mock_person_extractor.extract_and_store = AsyncMock(
                                return_value=[]
                            )
                            MockPersonExtractor.return_value = mock_person_extractor

                            # Setup RelationshipExtractor mock
                            mock_rel_extractor = AsyncMock()
                            mock_rel_extractor.process_for_user = AsyncMock(
                                return_value={"created_count": 0, "errors": []}
                            )
                            MockRelExtractor.return_value = mock_rel_extractor

                            # Setup EventExtractor mock
                            mock_event_extractor = AsyncMock()
                            mock_event_extractor.extract_from_raw = AsyncMock(
                                return_value=[mock_episode]
                            )
                            mock_event_extractor.create_participant_edges = AsyncMock()
                            MockEventExtractor.return_value = mock_event_extractor

                            # Setup storage/memory mocks
                            mock_storage.return_value = MagicMock()
                            mock_memory_service = AsyncMock()
                            mock_memory_service.save_episode = AsyncMock()
                            mock_memory.return_value = mock_memory_service

                            # Get and call the handler
                            handler = task_registry.get("sync.process_extraction")
                            assert handler is not None

                            result = await handler(
                                user_id=user_id,
                                source_type="google_calendar",
                                artifact_id="event-123",
                                raw_data=calendar_raw_data,
                            )

                            # Verify EventExtractor was called
                            mock_event_extractor.extract_from_raw.assert_called_once_with(
                                raw_data=calendar_raw_data,
                                source_type="calendar",
                                user_id=user_id,
                            )

                            # Verify episode was saved with UUID(user_id) as first arg
                            mock_memory_service.save_episode.assert_called_once_with(
                                UUID(user_id), mock_episode
                            )

                            # Verify result
                            assert result["status"] == "completed"
                            assert result["episodes_extracted"] == 1

    @pytest.mark.asyncio
    async def test_process_extraction_skips_event_extractor_for_email(
        self, user_id
    ):
        """Test that process_extraction does NOT call EventExtractor for email data."""
        from backend.workers.tasks.sync_extraction import register_extraction_tasks
        from backend.workers.base import task_registry

        email_raw_data = {
            "id": "msg-123",
            "source_type": "google_gmail",
            "source_integration": "gmail",
            "subject": "Hello",
            "from": "alice@example.com",
            "body": "Hi there!",
        }

        # Clear and re-register tasks
        task_registry._handlers.pop("sync.process_extraction", None)
        register_extraction_tasks()

        with patch(
            "backend.workers.tasks.sync_extraction.PersonExtractor"
        ) as MockPersonExtractor:
            with patch(
                "backend.workers.tasks.sync_extraction.RelationshipExtractor"
            ) as MockRelExtractor:
                with patch(
                    "backend.workers.tasks.sync_extraction.EventExtractor"
                ) as MockEventExtractor:
                    with patch(
                        "backend.workers.tasks.sync_extraction.get_storage_service"
                    ) as mock_storage:
                        with patch(
                            "backend.workers.tasks.sync_extraction.get_memory_service"
                        ) as mock_memory:
                            # Setup mocks
                            mock_person_extractor = AsyncMock()
                            mock_person_extractor.extract_and_store = AsyncMock(
                                return_value=[]
                            )
                            MockPersonExtractor.return_value = mock_person_extractor

                            mock_rel_extractor = AsyncMock()
                            MockRelExtractor.return_value = mock_rel_extractor

                            mock_event_extractor = AsyncMock()
                            MockEventExtractor.return_value = mock_event_extractor

                            mock_storage.return_value = MagicMock()
                            mock_memory.return_value = MagicMock()

                            # Get and call the handler
                            handler = task_registry.get("sync.process_extraction")
                            result = await handler(
                                user_id=user_id,
                                source_type="google_gmail",
                                artifact_id="msg-123",
                                raw_data=email_raw_data,
                            )

                            # Verify EventExtractor was NOT called
                            mock_event_extractor.extract_from_raw.assert_not_called()

                            # Verify episodes_extracted is 0
                            assert result["episodes_extracted"] == 0

    @pytest.mark.asyncio
    async def test_process_extraction_handles_multiple_calendar_events(
        self, user_id
    ):
        """Test that multiple episodes from a calendar sync are all saved."""
        from backend.workers.tasks.sync_extraction import register_extraction_tasks
        from backend.workers.base import task_registry

        calendar_raw_data = {
            "id": "batch-123",
            "source_type": "google_calendar",
            "items": [
                {"id": "event1", "summary": "Meeting 1"},
                {"id": "event2", "summary": "Meeting 2"},
                {"id": "event3", "summary": "Meeting 3"},
            ],
        }

        # Create mock episodes
        mock_episodes = [
            EpisodeRecord.create(
                user_id=user_id,
                summary=f"Meeting {i}",
                event_type=EventType.MEETING,
                significance=Significance.MINOR,
                confidence=0.95,
                source_type="calendar",
                source_id=f"event{i}",
            )
            for i in range(1, 4)
        ]

        # Clear and re-register tasks
        task_registry._handlers.pop("sync.process_extraction", None)
        register_extraction_tasks()

        with patch(
            "backend.workers.tasks.sync_extraction.PersonExtractor"
        ) as MockPersonExtractor:
            with patch(
                "backend.workers.tasks.sync_extraction.RelationshipExtractor"
            ) as MockRelExtractor:
                with patch(
                    "backend.workers.tasks.sync_extraction.EventExtractor"
                ) as MockEventExtractor:
                    with patch(
                        "backend.workers.tasks.sync_extraction.get_storage_service"
                    ) as mock_storage:
                        with patch(
                            "backend.workers.tasks.sync_extraction.get_memory_service"
                        ) as mock_memory:
                            # Setup mocks
                            mock_person_extractor = AsyncMock()
                            mock_person_extractor.extract_and_store = AsyncMock(
                                return_value=[]
                            )
                            MockPersonExtractor.return_value = mock_person_extractor

                            mock_rel_extractor = AsyncMock()
                            MockRelExtractor.return_value = mock_rel_extractor

                            mock_event_extractor = AsyncMock()
                            mock_event_extractor.extract_from_raw = AsyncMock(
                                return_value=mock_episodes
                            )
                            mock_event_extractor.create_participant_edges = AsyncMock()
                            MockEventExtractor.return_value = mock_event_extractor

                            mock_storage.return_value = MagicMock()
                            mock_memory_service = AsyncMock()
                            mock_memory_service.save_episode = AsyncMock()
                            mock_memory.return_value = mock_memory_service

                            # Get and call the handler
                            handler = task_registry.get("sync.process_extraction")
                            result = await handler(
                                user_id=user_id,
                                source_type="google_calendar",
                                artifact_id="batch-123",
                                raw_data=calendar_raw_data,
                            )

                            # Verify all episodes were saved with UUID(user_id)
                            assert mock_memory_service.save_episode.call_count == 3
                            # Verify each call includes UUID(user_id) as first arg
                            for call_args in mock_memory_service.save_episode.call_args_list:
                                assert call_args[0][0] == UUID(user_id)
                            assert result["episodes_extracted"] == 3

    @pytest.mark.asyncio
    async def test_process_extraction_handles_episode_save_error(
        self, user_id, calendar_raw_data, mock_episode
    ):
        """Test that errors saving individual episodes are captured but don't fail the task."""
        from backend.workers.tasks.sync_extraction import register_extraction_tasks
        from backend.workers.base import task_registry

        # Clear and re-register tasks
        task_registry._handlers.pop("sync.process_extraction", None)
        register_extraction_tasks()

        with patch(
            "backend.workers.tasks.sync_extraction.PersonExtractor"
        ) as MockPersonExtractor:
            with patch(
                "backend.workers.tasks.sync_extraction.RelationshipExtractor"
            ) as MockRelExtractor:
                with patch(
                    "backend.workers.tasks.sync_extraction.EventExtractor"
                ) as MockEventExtractor:
                    with patch(
                        "backend.workers.tasks.sync_extraction.get_storage_service"
                    ) as mock_storage:
                        with patch(
                            "backend.workers.tasks.sync_extraction.get_memory_service"
                        ) as mock_memory:
                            # Setup mocks
                            mock_person_extractor = AsyncMock()
                            mock_person_extractor.extract_and_store = AsyncMock(
                                return_value=[]
                            )
                            MockPersonExtractor.return_value = mock_person_extractor

                            mock_rel_extractor = AsyncMock()
                            MockRelExtractor.return_value = mock_rel_extractor

                            mock_event_extractor = AsyncMock()
                            mock_event_extractor.extract_from_raw = AsyncMock(
                                return_value=[mock_episode]
                            )
                            MockEventExtractor.return_value = mock_event_extractor

                            mock_storage.return_value = MagicMock()
                            mock_memory_service = AsyncMock()
                            # Simulate save error
                            mock_memory_service.save_episode = AsyncMock(
                                side_effect=Exception("Storage error")
                            )
                            mock_memory.return_value = mock_memory_service

                            # Get and call the handler
                            handler = task_registry.get("sync.process_extraction")
                            result = await handler(
                                user_id=user_id,
                                source_type="google_calendar",
                                artifact_id="event-123",
                                raw_data=calendar_raw_data,
                            )

                            # Task should complete but with errors logged
                            assert result["status"] == "completed"
                            assert "Episode save failed" in str(result["errors"])


class TestEventExtractorCalendarSource:
    """Tests for EventExtractor handling of calendar source type variations."""

    @pytest.fixture
    def user_id(self):
        return str(uuid4())

    @pytest.mark.asyncio
    @pytest.mark.parametrize("source_type", ["calendar", "google_calendar"])
    async def test_both_calendar_source_types_trigger_event_extraction(
        self, user_id, source_type
    ):
        """Test that both 'calendar' and 'google_calendar' source types trigger EventExtractor."""
        from backend.workers.tasks.sync_extraction import register_extraction_tasks
        from backend.workers.base import task_registry

        calendar_raw_data = {
            "id": "event-123",
            "source_type": source_type,
            "summary": "Test Event",
            "start": {"dateTime": "2024-01-16T09:00:00Z"},
            "end": {"dateTime": "2024-01-16T10:00:00Z"},
        }

        mock_episode = EpisodeRecord.create(
            user_id=user_id,
            summary="Test Event",
            event_type=EventType.MEETING,
            significance=Significance.MINOR,
            confidence=0.95,
            source_type="calendar",
            source_id="event-123",
        )

        # Clear and re-register tasks
        task_registry._handlers.pop("sync.process_extraction", None)
        register_extraction_tasks()

        with patch(
            "backend.workers.tasks.sync_extraction.PersonExtractor"
        ) as MockPersonExtractor:
            with patch(
                "backend.workers.tasks.sync_extraction.RelationshipExtractor"
            ) as MockRelExtractor:
                with patch(
                    "backend.workers.tasks.sync_extraction.EventExtractor"
                ) as MockEventExtractor:
                    with patch(
                        "backend.workers.tasks.sync_extraction.get_storage_service"
                    ) as mock_storage:
                        with patch(
                            "backend.workers.tasks.sync_extraction.get_memory_service"
                        ) as mock_memory:
                            # Setup mocks
                            mock_person_extractor = AsyncMock()
                            mock_person_extractor.extract_and_store = AsyncMock(
                                return_value=[]
                            )
                            MockPersonExtractor.return_value = mock_person_extractor

                            mock_rel_extractor = AsyncMock()
                            MockRelExtractor.return_value = mock_rel_extractor

                            mock_event_extractor = AsyncMock()
                            mock_event_extractor.extract_from_raw = AsyncMock(
                                return_value=[mock_episode]
                            )
                            mock_event_extractor.create_participant_edges = AsyncMock()
                            MockEventExtractor.return_value = mock_event_extractor

                            mock_storage.return_value = MagicMock()
                            mock_memory_service = AsyncMock()
                            mock_memory_service.save_episode = AsyncMock()
                            mock_memory.return_value = mock_memory_service

                            handler = task_registry.get("sync.process_extraction")
                            result = await handler(
                                user_id=user_id,
                                source_type=source_type,
                                artifact_id="event-123",
                                raw_data=calendar_raw_data,
                            )

                            # Verify EventExtractor was called for both source types
                            mock_event_extractor.extract_from_raw.assert_called_once()
                            assert result["episodes_extracted"] == 1


class TestSaveEpisodeUserIdConversion:
    """Tests for user_id UUID conversion when saving episodes.

    Regression tests for bug where save_episode was called without user_id,
    causing TypeError: save_episode() missing required positional argument.
    """

    @pytest.fixture
    def user_id(self):
        """Create a test user ID as string (as passed to process_extraction)."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_save_episode_receives_uuid_not_string(self, user_id):
        """Test that save_episode receives UUID type, not string."""
        from backend.workers.tasks.sync_extraction import register_extraction_tasks
        from backend.workers.base import task_registry

        calendar_raw_data = {
            "id": "event-uuid-test",
            "summary": "UUID Test Event",
            "start": "2024-01-16T09:00:00Z",  # String format from sync
            "end": "2024-01-16T10:00:00Z",
        }

        mock_episode = EpisodeRecord.create(
            user_id=user_id,
            summary="UUID Test Event",
            event_type=EventType.MEETING,
            significance=Significance.MINOR,
            confidence=0.95,
            source_type="calendar",
            source_id="event-uuid-test",
        )

        # Clear and re-register tasks
        task_registry._handlers.pop("sync.process_extraction", None)
        register_extraction_tasks()

        with patch(
            "backend.workers.tasks.sync_extraction.PersonExtractor"
        ) as MockPersonExtractor:
            with patch(
                "backend.workers.tasks.sync_extraction.RelationshipExtractor"
            ) as MockRelExtractor:
                with patch(
                    "backend.workers.tasks.sync_extraction.EventExtractor"
                ) as MockEventExtractor:
                    with patch(
                        "backend.workers.tasks.sync_extraction.get_storage_service"
                    ) as mock_storage:
                        with patch(
                            "backend.workers.tasks.sync_extraction.get_memory_service"
                        ) as mock_memory:
                            # Setup mocks
                            mock_person_extractor = AsyncMock()
                            mock_person_extractor.extract_and_store = AsyncMock(
                                return_value=[]
                            )
                            MockPersonExtractor.return_value = mock_person_extractor

                            mock_rel_extractor = AsyncMock()
                            MockRelExtractor.return_value = mock_rel_extractor

                            mock_event_extractor = AsyncMock()
                            mock_event_extractor.extract_from_raw = AsyncMock(
                                return_value=[mock_episode]
                            )
                            mock_event_extractor.create_participant_edges = AsyncMock()
                            MockEventExtractor.return_value = mock_event_extractor

                            mock_storage.return_value = MagicMock()
                            mock_memory_service = AsyncMock()
                            mock_memory_service.save_episode = AsyncMock()
                            mock_memory.return_value = mock_memory_service

                            handler = task_registry.get("sync.process_extraction")
                            await handler(
                                user_id=user_id,  # String user_id
                                source_type="google_calendar",
                                artifact_id="event-uuid-test",
                                raw_data=calendar_raw_data,
                            )

                            # Verify save_episode was called with UUID, not string
                            mock_memory_service.save_episode.assert_called_once()
                            call_args = mock_memory_service.save_episode.call_args
                            first_arg = call_args[0][0]

                            # Must be UUID type, not string
                            assert isinstance(first_arg, UUID), (
                                f"Expected UUID type, got {type(first_arg).__name__}. "
                                "save_episode must receive UUID(user_id), not string."
                            )
                            # Must match the original user_id
                            assert str(first_arg) == user_id
