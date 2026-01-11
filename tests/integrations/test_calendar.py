"""Tests for Google Calendar sync service."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.integrations.google.calendar import CalendarSyncService, get_calendar_sync_service
from backend.memory.schemas.base import SCHEMA_CONTEXT


@pytest.fixture
def mock_storage_service():
    """Create a mock storage service."""
    storage = MagicMock()
    storage._get_storage.return_value = MagicMock()
    storage.write_raw_data = AsyncMock(return_value="test/path.json")
    storage.write_event_log = AsyncMock(return_value="test/event.json")
    return storage


@pytest.fixture
def mock_memory_service():
    """Create a mock memory service."""
    memory = MagicMock()
    memory.save_episode = AsyncMock(return_value="test-episode-urn")
    return memory


@pytest.fixture
def mock_credentials():
    """Create mock Google OAuth credentials."""
    creds = MagicMock()
    creds.token = "test-token"
    creds.refresh_token = "test-refresh-token"
    creds.scopes = ["https://www.googleapis.com/auth/calendar.readonly"]
    return creds


@pytest.fixture
def sample_calendar_event():
    """Create a sample Google Calendar event."""
    return {
        "id": "test_event_123",
        "summary": "Team Meeting",
        "description": "Weekly sync with the team",
        "location": "Conference Room A",
        "start": {
            "dateTime": "2024-01-15T10:00:00-08:00",
            "timeZone": "America/Los_Angeles",
        },
        "end": {
            "dateTime": "2024-01-15T11:00:00-08:00",
            "timeZone": "America/Los_Angeles",
        },
        "attendees": [
            {"email": "user1@example.com", "responseStatus": "accepted"},
            {"email": "user2@example.com", "responseStatus": "tentative"},
        ],
        "organizer": {"email": "organizer@example.com"},
        "status": "confirmed",
        "htmlLink": "https://calendar.google.com/event?eid=test123",
        "hangoutLink": "https://meet.google.com/abc-defg-hij",
        "conferenceData": {
            "conferenceId": "abc-defg-hij",
            "conferenceSolution": {"name": "Google Meet"},
        },
    }


@pytest.fixture
def sample_calendar_list():
    """Create a sample calendar list response."""
    return {
        "items": [
            {
                "id": "primary",
                "summary": "Primary Calendar",
                "accessRole": "owner",
            },
            {
                "id": "work@example.com",
                "summary": "Work Calendar",
                "accessRole": "writer",
            },
            {
                "id": "holidays@group.calendar.google.com",
                "summary": "Holidays",
                "accessRole": "reader",
            },
        ]
    }


class TestCalendarSyncService:
    """Tests for CalendarSyncService."""

    def test_init_with_defaults(self):
        """Test service initialization with default dependencies."""
        with patch("backend.integrations.google.calendar.get_storage_service") as mock_get_storage:
            with patch("backend.integrations.google.calendar.get_settings") as mock_get_settings:
                with patch("backend.integrations.google.calendar.get_memory_service") as mock_get_mem:
                    mock_storage = MagicMock()
                    mock_settings = MagicMock()
                    mock_memory = MagicMock()
                    mock_get_storage.return_value = mock_storage
                    mock_get_settings.return_value = mock_settings
                    mock_get_mem.return_value = mock_memory

                    service = CalendarSyncService()

                    assert service._storage == mock_storage
                    assert service._settings == mock_settings
                    assert service._memory_service == mock_memory

    def test_init_with_custom_dependencies(
        self, mock_storage_service, mock_memory_service
    ):
        """Test service initialization with custom dependencies."""
        mock_settings = MagicMock()
        service = CalendarSyncService(
            storage_service=mock_storage_service,
            settings=mock_settings,
            memory_service=mock_memory_service,
        )

        assert service._storage == mock_storage_service
        assert service._settings == mock_settings
        assert service._memory_service == mock_memory_service

    def test_build_raw_path(self, mock_storage_service):
        """Test raw storage path generation."""
        service = CalendarSyncService(storage_service=mock_storage_service)
        user_id = uuid4()
        event_id = "test_event_123"

        path = service._build_raw_path(user_id, event_id)

        assert path == f"users/{user_id}/raw/calendar/test_event_123.json"

    def test_build_raw_path_sanitizes_special_chars(self, mock_storage_service):
        """Test that special characters in event IDs are sanitized."""
        service = CalendarSyncService(storage_service=mock_storage_service)
        user_id = uuid4()
        event_id = "event/with/slashes\\and\\backslashes"

        path = service._build_raw_path(user_id, event_id)

        assert "/" not in event_id.replace("/", "_")
        assert "\\" not in event_id.replace("\\", "_")
        assert path == f"users/{user_id}/raw/calendar/event_with_slashes_and_backslashes.json"

    def test_convert_to_jsonld(self, mock_storage_service, sample_calendar_event):
        """Test conversion of calendar event to JSON-LD format."""
        service = CalendarSyncService(storage_service=mock_storage_service)
        user_id = uuid4()
        calendar_id = "primary"

        jsonld = service._convert_to_jsonld(sample_calendar_event, user_id, calendar_id)

        # Check JSON-LD structure
        assert jsonld["@context"] == SCHEMA_CONTEXT
        assert jsonld["@type"] == "CalendarEvent"
        assert jsonld["@id"].startswith("urn:continuum:calendar_event:")
        assert str(user_id) in jsonld["@id"]

        # Check user and source info
        assert jsonld["user_id"] == str(user_id)
        assert jsonld["source"]["provider"] == "google_calendar"
        assert jsonld["source"]["calendar_id"] == calendar_id
        assert jsonld["source"]["event_id"] == sample_calendar_event["id"]

        # Check extracted fields
        assert jsonld["summary"] == "Team Meeting"
        assert jsonld["description"] == "Weekly sync with the team"
        assert jsonld["location"] == "Conference Room A"
        assert jsonld["status"] == "confirmed"
        assert len(jsonld["attendees"]) == 2

        # Check raw data is preserved
        assert jsonld["raw_data"] == sample_calendar_event

        # Check timestamps
        assert "created_at" in jsonld
        assert "updated_at" in jsonld


class TestSyncEvents:
    """Tests for sync_events method."""

    @pytest.mark.asyncio
    async def test_sync_events_success(
        self,
        mock_storage_service,
        mock_memory_service,
        mock_credentials,
        sample_calendar_event,
    ):
        """Test successful event sync from a calendar."""
        service = CalendarSyncService(
            storage_service=mock_storage_service,
            memory_service=mock_memory_service,
        )
        user_id = uuid4()

        # Mock the Google Calendar API
        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": [sample_calendar_event],
            "nextPageToken": None,
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch.object(service, "_build_calendar_service", return_value=mock_service):
            paths, raw_items = await service.sync_events(
                user_id=user_id,
                credentials=mock_credentials,
                calendar_id="primary",
            )

        assert len(paths) == 1
        assert len(raw_items) == 1

        # Verify raw_items structure
        raw_item = raw_items[0]
        assert raw_item["id"] == "test_event_123"
        assert raw_item["summary"] == "Team Meeting"
        assert raw_item["description"] == "Weekly sync with the team"
        assert raw_item["location"] == "Conference Room A"
        assert raw_item["source_type"] == "google_calendar"
        assert raw_item["source_integration"] == "calendar"
        assert len(raw_item["attendees"]) == 2

        # Verify storage was called with correct arguments
        mock_storage_service.write_raw_data.assert_called_once()
        call_kwargs = mock_storage_service.write_raw_data.call_args[1]
        assert call_kwargs["user_id"] == user_id
        assert call_kwargs["data_type"] == "calendar"
        assert call_kwargs["data_id"] == "test_event_123"

        # Verify EpisodeRecord was created via MemoryService
        mock_memory_service.save_episode.assert_called_once()
        save_call_args = mock_memory_service.save_episode.call_args
        assert save_call_args[0][0] == user_id  # user_id
        episode = save_call_args[0][1]
        assert episode.summary == "Team Meeting"
        assert episode.source_type == "calendar"
        assert episode.source_id == "test_event_123"

    @pytest.mark.asyncio
    async def test_sync_events_with_pagination(
        self,
        mock_storage_service,
        mock_memory_service,
        mock_credentials,
        sample_calendar_event,
    ):
        """Test event sync with pagination."""
        service = CalendarSyncService(
            storage_service=mock_storage_service,
            memory_service=mock_memory_service,
        )
        user_id = uuid4()

        # Create a second event
        second_event = sample_calendar_event.copy()
        second_event["id"] = "test_event_456"

        # Mock paginated responses
        page1_response = {
            "items": [sample_calendar_event],
            "nextPageToken": "page2_token",
        }
        page2_response = {
            "items": [second_event],
            "nextPageToken": None,
        }

        mock_events_list = MagicMock()
        mock_events_list.execute.side_effect = [page1_response, page2_response]

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch.object(service, "_build_calendar_service", return_value=mock_service):
            paths, raw_items = await service.sync_events(
                user_id=user_id,
                credentials=mock_credentials,
                calendar_id="primary",
            )

        assert len(paths) == 2
        assert len(raw_items) == 2

        # Verify storage and memory service were called twice
        assert mock_storage_service.write_raw_data.call_count == 2
        assert mock_memory_service.save_episode.call_count == 2

    @pytest.mark.asyncio
    async def test_sync_events_with_time_bounds(
        self,
        mock_storage_service,
        mock_memory_service,
        mock_credentials,
        sample_calendar_event,
    ):
        """Test event sync with time bounds."""
        service = CalendarSyncService(
            storage_service=mock_storage_service,
            memory_service=mock_memory_service,
        )
        user_id = uuid4()

        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": [sample_calendar_event],
            "nextPageToken": None,
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        time_min = datetime(2024, 1, 1, tzinfo=timezone.utc)
        time_max = datetime(2024, 12, 31, tzinfo=timezone.utc)

        with patch.object(service, "_build_calendar_service", return_value=mock_service):
            paths, raw_items = await service.sync_events(
                user_id=user_id,
                credentials=mock_credentials,
                calendar_id="primary",
                time_min=time_min,
                time_max=time_max,
            )

        # Verify time bounds were passed to the API
        call_args = mock_events.list.call_args
        assert "timeMin" in call_args.kwargs
        assert "timeMax" in call_args.kwargs

        # Verify returns
        assert len(paths) == 1
        assert len(raw_items) == 1

    @pytest.mark.asyncio
    async def test_sync_events_empty_calendar(
        self,
        mock_storage_service,
        mock_memory_service,
        mock_credentials,
    ):
        """Test sync with empty calendar."""
        service = CalendarSyncService(
            storage_service=mock_storage_service,
            memory_service=mock_memory_service,
        )
        user_id = uuid4()

        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": [],
            "nextPageToken": None,
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch.object(service, "_build_calendar_service", return_value=mock_service):
            paths, raw_items = await service.sync_events(
                user_id=user_id,
                credentials=mock_credentials,
                calendar_id="primary",
            )

        assert len(paths) == 0
        assert len(raw_items) == 0


class TestSyncAllCalendars:
    """Tests for sync_all_calendars method."""

    @pytest.mark.asyncio
    async def test_sync_all_calendars_success(
        self,
        mock_storage_service,
        mock_memory_service,
        mock_credentials,
        sample_calendar_event,
        sample_calendar_list,
    ):
        """Test syncing all calendars."""
        service = CalendarSyncService(
            storage_service=mock_storage_service,
            memory_service=mock_memory_service,
        )
        user_id = uuid4()

        # Mock calendar list response
        mock_calendar_list_result = MagicMock()
        mock_calendar_list_result.execute.return_value = sample_calendar_list

        mock_calendar_list_api = MagicMock()
        mock_calendar_list_api.list.return_value = mock_calendar_list_result

        # Mock events response
        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": [sample_calendar_event],
            "nextPageToken": None,
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.calendarList.return_value = mock_calendar_list_api
        mock_service.events.return_value = mock_events

        with patch.object(service, "_build_calendar_service", return_value=mock_service):
            results, raw_items = await service.sync_all_calendars(
                user_id=user_id,
                credentials=mock_credentials,
            )

        # Should sync from all 3 calendars
        assert len(results) == 3
        assert "primary" in results
        assert "work@example.com" in results
        assert "holidays@group.calendar.google.com" in results

        # Each calendar should have 1 event stored
        for calendar_id, paths in results.items():
            assert len(paths) == 1

        # Should have 3 raw items (one per calendar)
        assert len(raw_items) == 3

    @pytest.mark.asyncio
    async def test_sync_all_calendars_handles_errors(
        self,
        mock_storage_service,
        mock_memory_service,
        mock_credentials,
        sample_calendar_list,
    ):
        """Test that errors in one calendar don't stop others."""
        service = CalendarSyncService(
            storage_service=mock_storage_service,
            memory_service=mock_memory_service,
        )
        user_id = uuid4()

        # Mock calendar list response
        mock_calendar_list_result = MagicMock()
        mock_calendar_list_result.execute.return_value = sample_calendar_list

        mock_calendar_list_api = MagicMock()
        mock_calendar_list_api.list.return_value = mock_calendar_list_result

        # Mock events - fail for first calendar, succeed for others
        call_count = 0

        def mock_events_execute():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("API Error")
            return {
                "items": [{"id": f"event_{call_count}"}],
                "nextPageToken": None,
            }

        mock_events_list = MagicMock()
        mock_events_list.execute.side_effect = mock_events_execute

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.calendarList.return_value = mock_calendar_list_api
        mock_service.events.return_value = mock_events

        with patch.object(service, "_build_calendar_service", return_value=mock_service):
            results, raw_items = await service.sync_all_calendars(
                user_id=user_id,
                credentials=mock_credentials,
            )

        # First calendar failed, others succeeded
        assert len(results) == 3
        assert results["primary"] == []  # Failed
        assert len(results["work@example.com"]) == 1
        assert len(results["holidays@group.calendar.google.com"]) == 1

        # Only 2 raw items since first calendar failed
        assert len(raw_items) == 2

    @pytest.mark.asyncio
    async def test_sync_all_calendars_skips_no_access(
        self,
        mock_storage_service,
        mock_memory_service,
        mock_credentials,
    ):
        """Test that calendars without read access are skipped."""
        service = CalendarSyncService(
            storage_service=mock_storage_service,
            memory_service=mock_memory_service,
        )
        user_id = uuid4()

        # Calendar list with one inaccessible calendar
        calendar_list = {
            "items": [
                {"id": "primary", "summary": "Primary", "accessRole": "owner"},
                {"id": "shared", "summary": "Shared", "accessRole": "freeBusyReader"},
            ]
        }

        mock_calendar_list_result = MagicMock()
        mock_calendar_list_result.execute.return_value = calendar_list

        mock_calendar_list_api = MagicMock()
        mock_calendar_list_api.list.return_value = mock_calendar_list_result

        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": [],
            "nextPageToken": None,
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.calendarList.return_value = mock_calendar_list_api
        mock_service.events.return_value = mock_events

        with patch.object(service, "_build_calendar_service", return_value=mock_service):
            results, raw_items = await service.sync_all_calendars(
                user_id=user_id,
                credentials=mock_credentials,
            )

        # Only primary calendar should be synced
        assert len(results) == 1
        assert "primary" in results
        assert "shared" not in results

        # No raw items since calendar was empty
        assert len(raw_items) == 0


class TestFactoryFunction:
    """Tests for the factory function."""

    def test_get_calendar_sync_service_default(self):
        """Test factory function with defaults."""
        with patch("backend.integrations.google.calendar.get_storage_service") as mock_get_storage:
            with patch("backend.integrations.google.calendar.get_settings") as mock_get_settings:
                with patch("backend.integrations.google.calendar.get_memory_service") as mock_get_mem:
                    mock_storage = MagicMock()
                    mock_settings = MagicMock()
                    mock_memory = MagicMock()
                    mock_get_storage.return_value = mock_storage
                    mock_get_settings.return_value = mock_settings
                    mock_get_mem.return_value = mock_memory

                    service = get_calendar_sync_service()

                    assert isinstance(service, CalendarSyncService)
                    assert service._storage == mock_storage
                    assert service._settings == mock_settings
                    assert service._memory_service == mock_memory

    def test_get_calendar_sync_service_custom(
        self, mock_storage_service, mock_memory_service
    ):
        """Test factory function with custom dependencies."""
        mock_settings = MagicMock()

        service = get_calendar_sync_service(
            storage_service=mock_storage_service,
            settings=mock_settings,
            memory_service=mock_memory_service,
        )

        assert isinstance(service, CalendarSyncService)
        assert service._storage == mock_storage_service
        assert service._settings == mock_settings
        assert service._memory_service == mock_memory_service
