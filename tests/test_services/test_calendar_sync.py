"""Tests for calendar sync pagination and incremental sync.

These tests verify that the sync_calendar function correctly:
- Fetches all pages when multiple pages of events exist
- Saves sync token only after all pages are fetched
- Handles more than 100 events correctly
- Uses sync token for incremental sync
- Triggers full re-sync on 410 (token expired) error
"""

from typing import Any
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from googleapiclient.errors import HttpError
from httplib2 import Response

from backend.services.sync.calendar_sync import sync_calendar, MAX_RESULTS, _process_events


@pytest.fixture
def sample_event():
    """Create a sample calendar event."""
    return {
        "id": "event_1",
        "summary": "Test Event",
        "description": "Test description",
        "location": "Test Location",
        "start": {"dateTime": "2024-01-15T10:00:00-08:00"},
        "end": {"dateTime": "2024-01-15T11:00:00-08:00"},
        "attendees": [
            {"email": "user@example.com", "displayName": "User", "responseStatus": "accepted"}
        ],
        "status": "confirmed",
    }


def create_events(count: int, start_id: int = 1) -> list[dict[str, Any]]:
    """Create a list of sample events."""
    events = []
    for i in range(count):
        events.append({
            "id": f"event_{start_id + i}",
            "summary": f"Event {start_id + i}",
            "description": f"Description {start_id + i}",
            "location": f"Location {start_id + i}",
            "start": {"dateTime": f"2024-01-{15 + i % 15:02d}T10:00:00-08:00"},
            "end": {"dateTime": f"2024-01-{15 + i % 15:02d}T11:00:00-08:00"},
            "attendees": [],
            "status": "confirmed",
        })
    return events


class TestSyncCalendarPagination:
    """Tests for sync_calendar pagination behavior."""

    @pytest.mark.asyncio
    async def test_single_page_fetches_all_events(
        self, mock_storage, mock_credentials, sample_event
    ):
        """Test that a single page response is handled correctly."""
        user_id = uuid4()

        # Mock single page response with sync token
        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": [sample_event],
            "nextSyncToken": "sync_token_123",
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list
        mock_events.list_next.return_value = None  # No more pages

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_calendar(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        assert items_synced == 1
        assert cursor == "sync_token_123"
        assert len(raw_items) == 1
        assert raw_items[0]["id"] == "event_1"

    @pytest.mark.asyncio
    async def test_pagination_fetches_all_pages(
        self, mock_storage, mock_credentials
    ):
        """Test that pagination loop fetches all pages of events."""
        user_id = uuid4()

        # Create events for 3 pages
        page1_events = create_events(250, start_id=1)
        page2_events = create_events(250, start_id=251)
        page3_events = create_events(100, start_id=501)  # Last page with fewer events

        # Create separate request objects for each page, each with its own execute()
        mock_page1_request = MagicMock()
        mock_page1_request.execute.return_value = {"items": page1_events}

        mock_page2_request = MagicMock()
        mock_page2_request.execute.return_value = {"items": page2_events}

        mock_page3_request = MagicMock()
        mock_page3_request.execute.return_value = {"items": page3_events, "nextSyncToken": "final_sync_token"}

        # Mock list_next to return new request objects for pages 2 and 3, then None
        mock_events = MagicMock()
        mock_events.list.return_value = mock_page1_request
        mock_events.list_next.side_effect = [
            mock_page2_request,  # Return request for page 2
            mock_page3_request,  # Return request for page 3
            None,  # No more pages
        ]

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_calendar(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        # Should have fetched all 600 events across 3 pages
        assert items_synced == 600
        assert len(raw_items) == 600
        # Sync token should only come from the final page
        assert cursor == "final_sync_token"

        # Verify list_next was called 3 times (once per page, including final None)
        assert mock_events.list_next.call_count == 3

    @pytest.mark.asyncio
    async def test_sync_token_captured_only_after_all_pages(
        self, mock_storage, mock_credentials
    ):
        """Test that sync token is captured only from the final page."""
        user_id = uuid4()

        # Page 1 has no sync token (there's more pages)
        page1_events = create_events(10, start_id=1)
        # Page 2 has the sync token (final page)
        page2_events = create_events(5, start_id=11)

        # Create separate request objects for each page
        mock_page1_request = MagicMock()
        mock_page1_request.execute.return_value = {"items": page1_events}

        mock_page2_request = MagicMock()
        mock_page2_request.execute.return_value = {"items": page2_events, "nextSyncToken": "final_token"}

        mock_events = MagicMock()
        mock_events.list.return_value = mock_page1_request
        mock_events.list_next.side_effect = [mock_page2_request, None]

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_calendar(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        assert items_synced == 15
        # Must capture token from final page only
        assert cursor == "final_token"

    @pytest.mark.asyncio
    async def test_handles_more_than_100_events(
        self, mock_storage, mock_credentials
    ):
        """Test that sync correctly handles more than 100 events."""
        user_id = uuid4()

        # Create 350 events (more than 100, requires pagination)
        all_events = create_events(350)
        page1_events = all_events[:250]  # First 250
        page2_events = all_events[250:]  # Remaining 100

        # Create separate request objects for each page
        mock_page1_request = MagicMock()
        mock_page1_request.execute.return_value = {"items": page1_events}

        mock_page2_request = MagicMock()
        mock_page2_request.execute.return_value = {"items": page2_events, "nextSyncToken": "token_350"}

        mock_events = MagicMock()
        mock_events.list.return_value = mock_page1_request
        mock_events.list_next.side_effect = [mock_page2_request, None]

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_calendar(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        # All 350 events should be synced
        assert items_synced == 350
        assert len(raw_items) == 350
        assert cursor == "token_350"

        # Verify we collected events from both pages
        event_ids = [e["id"] for e in raw_items]
        assert "event_1" in event_ids
        assert "event_350" in event_ids


class TestSyncCalendarIncrementalSync:
    """Tests for incremental sync using sync tokens."""

    @pytest.mark.asyncio
    async def test_incremental_sync_uses_sync_token(
        self, mock_storage, mock_credentials, sample_event
    ):
        """Test that incremental sync uses the provided sync token."""
        user_id = uuid4()
        existing_sync_token = "previous_sync_token_abc"

        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": [sample_event],
            "nextSyncToken": "new_sync_token_xyz",
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list
        mock_events.list_next.return_value = None

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_calendar(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=existing_sync_token,  # Pass existing token
            )

        # Verify events.list was called with syncToken parameter
        mock_events.list.assert_called_once()
        call_kwargs = mock_events.list.call_args[1]
        assert call_kwargs["syncToken"] == existing_sync_token
        assert call_kwargs["calendarId"] == "primary"
        assert call_kwargs["maxResults"] == MAX_RESULTS
        # Should NOT have timeMin for incremental sync
        assert "timeMin" not in call_kwargs

        assert items_synced == 1
        assert cursor == "new_sync_token_xyz"

    @pytest.mark.asyncio
    async def test_full_sync_fetches_all_events(
        self, mock_storage, mock_credentials, sample_event
    ):
        """Test that full sync (no cursor) fetches all events without timeMin filter."""
        user_id = uuid4()

        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": [sample_event],
            "nextSyncToken": "sync_token_full",
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list
        mock_events.list_next.return_value = None

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_calendar(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,  # No cursor - full sync
            )

        # Verify events.list was called without timeMin or syncToken
        mock_events.list.assert_called_once()
        call_kwargs = mock_events.list.call_args[1]
        assert "timeMin" not in call_kwargs
        assert "syncToken" not in call_kwargs
        # singleEvents and orderBy must NOT be present (breaks nextSyncToken)
        assert "singleEvents" not in call_kwargs
        assert "orderBy" not in call_kwargs


class TestSyncCalendar410Error:
    """Tests for 410 error handling (sync token expired)."""

    @pytest.mark.asyncio
    async def test_410_error_triggers_full_resync(
        self, mock_storage, mock_credentials, sample_event
    ):
        """Test that 410 error triggers a full re-sync without the token."""
        user_id = uuid4()
        expired_token = "expired_sync_token"

        # First call with token raises 410
        # Second call without token succeeds
        call_count = 0

        def mock_list(**kwargs):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # First call with syncToken - should fail
                assert "syncToken" in kwargs
                http_response = Response({"status": 410})
                raise HttpError(http_response, b"Sync token expired")
            else:
                # Second call without syncToken - should succeed
                assert "syncToken" not in kwargs
                assert "timeMin" not in kwargs  # Full sync fetches all events
                result.execute.return_value = {
                    "items": [sample_event],
                    "nextSyncToken": "new_token_after_410",
                }
                return result

        mock_events = MagicMock()
        mock_events.list.side_effect = mock_list
        mock_events.list_next.return_value = None

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_calendar(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=expired_token,
            )

        # Should have recovered and synced successfully
        assert items_synced == 1
        assert cursor == "new_token_after_410"
        assert len(raw_items) == 1
        # events.list should have been called twice (failed + retry)
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_non_410_error_is_raised(
        self, mock_storage, mock_credentials
    ):
        """Test that non-410 HTTP errors are raised as exceptions."""
        user_id = uuid4()

        mock_events_list = MagicMock()
        http_response = Response({"status": 403})
        mock_events_list.execute.side_effect = HttpError(http_response, b"Access denied")

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            with pytest.raises(HttpError) as exc_info:
                await sync_calendar(
                    user_id=user_id,
                    credentials=mock_credentials,
                    storage=mock_storage,
                    cursor=None,
                )

        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_persistent_410_does_not_cause_infinite_loop(
        self, mock_storage, mock_credentials
    ):
        """Test that persistent 410 errors don't cause infinite recursion."""
        user_id = uuid4()

        # Always raise 410 to test recursion protection
        mock_events_list = MagicMock()
        http_response = Response({"status": 410})
        mock_events_list.execute.side_effect = HttpError(http_response, b"Sync token expired")

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            with pytest.raises(HttpError) as exc_info:
                await sync_calendar(
                    user_id=user_id,
                    credentials=mock_credentials,
                    storage=mock_storage,
                    cursor="expired_token",
                )

        # Should have raised after 2 attempts (original + 1 retry)
        assert exc_info.value.status_code == 410
        # events.list should have been called twice (not infinitely)
        assert mock_events.list.call_count == 2


class TestProcessEvents:
    """Tests for _process_events helper function."""

    @pytest.mark.asyncio
    async def test_process_events_extracts_correct_fields(
        self, mock_storage, sample_event
    ):
        """Test that event processing extracts the correct fields."""
        user_id = uuid4()

        items_synced, raw_items = await _process_events(
            [sample_event], user_id, mock_storage
        )

        assert items_synced == 1
        assert len(raw_items) == 1

        raw_item = raw_items[0]
        assert raw_item["id"] == "event_1"
        assert raw_item["summary"] == "Test Event"
        assert raw_item["description"] == "Test description"
        assert raw_item["location"] == "Test Location"
        assert raw_item["source_type"] == "google_calendar"
        assert raw_item["source_integration"] == "calendar"
        assert len(raw_item["attendees"]) == 1
        assert raw_item["attendees"][0]["email"] == "user@example.com"

    @pytest.mark.asyncio
    async def test_process_events_handles_all_day_events(
        self, mock_storage
    ):
        """Test that all-day events with date (not dateTime) are processed."""
        user_id = uuid4()

        all_day_event = {
            "id": "all_day_1",
            "summary": "All Day Event",
            "start": {"date": "2024-01-15"},
            "end": {"date": "2024-01-16"},
            "status": "confirmed",
        }

        items_synced, raw_items = await _process_events(
            [all_day_event], user_id, mock_storage
        )

        assert items_synced == 1
        assert raw_items[0]["start"] == "2024-01-15"
        assert raw_items[0]["end"] == "2024-01-16"

    @pytest.mark.asyncio
    async def test_process_events_skips_cancelled_events(self, mock_storage):
        """Test that cancelled events are skipped during processing."""
        user_id = uuid4()

        events = [
            {
                "id": "event_active",
                "summary": "Active Event",
                "start": {"dateTime": "2024-01-15T10:00:00-08:00"},
                "end": {"dateTime": "2024-01-15T11:00:00-08:00"},
                "status": "confirmed",
            },
            {
                "id": "event_cancelled",
                "summary": "Cancelled Event",
                "start": {"dateTime": "2024-01-15T12:00:00-08:00"},
                "end": {"dateTime": "2024-01-15T13:00:00-08:00"},
                "status": "cancelled",
            },
        ]

        items_synced, raw_items = await _process_events(events, user_id, mock_storage)

        assert items_synced == 1
        assert len(raw_items) == 1
        assert raw_items[0]["id"] == "event_active"

    @pytest.mark.asyncio
    async def test_process_events_handles_recurring_events(self, mock_storage):
        """Test that recurrence fields are passed through in event processing."""
        user_id = uuid4()

        events = [
            {
                "id": "recurring_master",
                "summary": "Weekly Standup",
                "start": {"dateTime": "2024-01-15T09:00:00-08:00"},
                "end": {"dateTime": "2024-01-15T09:30:00-08:00"},
                "status": "confirmed",
                "recurrence": ["RRULE:FREQ=WEEKLY;BYDAY=MO"],
            },
            {
                "id": "recurring_instance",
                "summary": "Weekly Standup",
                "start": {"dateTime": "2024-01-22T09:00:00-08:00"},
                "end": {"dateTime": "2024-01-22T09:30:00-08:00"},
                "status": "confirmed",
                "recurringEventId": "recurring_master",
            },
        ]

        items_synced, raw_items = await _process_events(events, user_id, mock_storage)

        assert items_synced == 2
        assert len(raw_items) == 2

        # Master event should have recurrence field
        master = raw_items[0]
        assert master["recurrence"] == ["RRULE:FREQ=WEEKLY;BYDAY=MO"]
        assert "recurringEventId" not in master

        # Instance should have recurringEventId field
        instance = raw_items[1]
        assert instance["recurringEventId"] == "recurring_master"
        assert "recurrence" not in instance

    @pytest.mark.asyncio
    async def test_process_events_empty_list(self, mock_storage):
        """Test that empty event list is handled."""
        user_id = uuid4()

        items_synced, raw_items = await _process_events([], user_id, mock_storage)

        assert items_synced == 0
        assert len(raw_items) == 0
        mock_storage.write_memory.assert_not_called()


class TestMaxResults:
    """Tests for MAX_RESULTS constant."""

    def test_max_results_is_250(self):
        """Test that MAX_RESULTS is set to API maximum."""
        assert MAX_RESULTS == 250


class TestIntegration:
    """Integration tests for calendar sync flow."""

    @pytest.mark.asyncio
    async def test_end_to_end_sync_with_fixtures(
        self, mock_storage, mock_credentials
    ):
        """Test end-to-end sync flow with realistic data."""
        user_id = uuid4()

        # Create realistic fixture data
        fixture_events = [
            {
                "id": "meeting_001",
                "summary": "Weekly Team Standup",
                "description": "Discuss project progress and blockers",
                "location": "Conference Room A",
                "start": {"dateTime": "2024-01-15T09:00:00-08:00"},
                "end": {"dateTime": "2024-01-15T09:30:00-08:00"},
                "attendees": [
                    {"email": "alice@example.com", "displayName": "Alice", "responseStatus": "accepted"},
                    {"email": "bob@example.com", "displayName": "Bob", "responseStatus": "tentative"},
                ],
                "status": "confirmed",
            },
            {
                "id": "meeting_002",
                "summary": "1:1 with Manager",
                "description": "Career discussion",
                "start": {"dateTime": "2024-01-15T14:00:00-08:00"},
                "end": {"dateTime": "2024-01-15T14:30:00-08:00"},
                "attendees": [
                    {"email": "manager@example.com", "displayName": "Manager", "responseStatus": "accepted"},
                ],
                "status": "confirmed",
            },
            {
                "id": "holiday_001",
                "summary": "Company Holiday",
                "start": {"date": "2024-01-16"},
                "end": {"date": "2024-01-17"},
                "status": "confirmed",
            },
        ]

        mock_events_list = MagicMock()
        mock_events_list.execute.return_value = {
            "items": fixture_events,
            "nextSyncToken": "integration_test_token",
        }

        mock_events = MagicMock()
        mock_events.list.return_value = mock_events_list
        mock_events.list_next.return_value = None

        mock_service = MagicMock()
        mock_service.events.return_value = mock_events

        with patch("backend.services.sync.calendar_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_calendar(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        # Verify all events synced
        assert items_synced == 3
        assert cursor == "integration_test_token"
        assert len(raw_items) == 3

        # Verify storage was called for each event
        assert mock_storage.write_memory.call_count == 3

        # Verify raw_items have correct structure
        for raw_item in raw_items:
            assert "id" in raw_item
            assert "summary" in raw_item
            assert "source_type" in raw_item
            assert raw_item["source_type"] == "google_calendar"
            assert raw_item["source_integration"] == "calendar"
