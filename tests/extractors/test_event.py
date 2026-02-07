"""Tests for EventExtractor.

Tests the extraction of Episode records from calendar events,
emails, and other sources.
"""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from backend.extractors.event import EventExtractor, EVENT_EXTRACTION_PROMPT
from backend.memory.schemas.episode import (
    EpisodeRecord,
    EventType,
    LocationType,
    Significance,
    EmotionalValence,
)


class TestExtractFromCalendar:
    """Tests for _extract_from_calendar method."""

    @pytest.mark.asyncio
    async def test_extract_single_event(self):
        """Test extraction of a single calendar event."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "event123",
            "summary": "Team Standup",
            "start": {"dateTime": "2024-12-15T09:00:00-05:00"},
            "end": {"dateTime": "2024-12-15T09:30:00-05:00"},
            "location": "Conference Room B",
            "attendees": [
                {"email": "alice@example.com", "displayName": "Alice Smith"},
                {"email": "bob@example.com", "displayName": "Bob Jones"},
            ],
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        episode = episodes[0]
        assert episode.summary == "Team Standup"
        assert episode.event_type == EventType.MEETING
        assert episode.location == "Conference Room B"
        assert episode.location_type == LocationType.PHYSICAL
        assert episode.source_type == "calendar"
        assert episode.source_id == "event123"
        assert "Alice Smith" in episode.participant_names
        assert "Bob Jones" in episode.participant_names
        assert episode.confidence == 0.95

    @pytest.mark.asyncio
    async def test_extract_multiple_events(self):
        """Test extraction of multiple calendar events."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "items": [
                {
                    "id": "event1",
                    "summary": "Morning Meeting",
                    "start": {"dateTime": "2024-12-15T09:00:00Z"},
                    "end": {"dateTime": "2024-12-15T10:00:00Z"},
                },
                {
                    "id": "event2",
                    "summary": "Lunch with Client",
                    "start": {"dateTime": "2024-12-15T12:00:00Z"},
                    "end": {"dateTime": "2024-12-15T13:00:00Z"},
                    "location": "Restaurant XYZ",
                },
            ]
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 2
        assert episodes[0].summary == "Morning Meeting"
        assert episodes[1].summary == "Lunch with Client"
        assert episodes[1].location == "Restaurant XYZ"

    @pytest.mark.asyncio
    async def test_extract_virtual_meeting(self):
        """Test extraction of virtual meeting (with conference data)."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "virtual123",
            "summary": "Remote Team Sync",
            "start": {"dateTime": "2024-12-15T14:00:00Z"},
            "end": {"dateTime": "2024-12-15T15:00:00Z"},
            "conferenceData": {
                "entryPoints": [{"uri": "https://meet.google.com/abc-defg-hij"}]
            },
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        assert episodes[0].location_type == LocationType.VIRTUAL

    @pytest.mark.asyncio
    async def test_extract_zoom_meeting(self):
        """Test detection of Zoom meeting from location."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "zoom123",
            "summary": "Video Call",
            "start": {"dateTime": "2024-12-15T14:00:00Z"},
            "end": {"dateTime": "2024-12-15T15:00:00Z"},
            "location": "https://zoom.us/j/123456789",
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        assert episodes[0].location_type == LocationType.VIRTUAL

    @pytest.mark.asyncio
    async def test_extract_all_day_event(self):
        """Test extraction of all-day event (date instead of dateTime)."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "allday123",
            "summary": "Company Holiday",
            "start": {"date": "2024-12-25"},
            "end": {"date": "2024-12-26"},
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        episode = episodes[0]
        assert episode.summary == "Company Holiday"
        assert episode.occurred_at is not None
        assert episode.occurred_at.day == 25
        assert episode.occurred_at.month == 12

    @pytest.mark.asyncio
    async def test_skip_cancelled_events(self):
        """Test that cancelled events are skipped."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "items": [
                {
                    "id": "active1",
                    "summary": "Active Meeting",
                    "start": {"dateTime": "2024-12-15T09:00:00Z"},
                    "end": {"dateTime": "2024-12-15T10:00:00Z"},
                },
                {
                    "id": "cancelled1",
                    "summary": "Cancelled Meeting",
                    "status": "cancelled",
                    "start": {"dateTime": "2024-12-15T11:00:00Z"},
                    "end": {"dateTime": "2024-12-15T12:00:00Z"},
                },
            ]
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        assert episodes[0].summary == "Active Meeting"

    @pytest.mark.asyncio
    async def test_extract_significant_meeting(self):
        """Test significance detection for important meetings."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "kickoff123",
            "summary": "Project Kickoff Meeting",
            "start": {"dateTime": "2024-12-15T09:00:00Z"},
            "end": {"dateTime": "2024-12-15T11:00:00Z"},
            "attendees": [{"email": f"user{i}@example.com"} for i in range(15)],
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        # Should be major due to "kickoff" in title and many attendees
        assert episodes[0].significance == Significance.MAJOR

    @pytest.mark.asyncio
    async def test_exclude_self_from_participants(self):
        """Test that organizer marked as 'self' is excluded."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "event123",
            "summary": "My Meeting",
            "start": {"dateTime": "2024-12-15T09:00:00Z"},
            "end": {"dateTime": "2024-12-15T10:00:00Z"},
            "organizer": {
                "email": "me@example.com",
                "displayName": "Me",
                "self": True,
            },
            "attendees": [
                {"email": "me@example.com", "displayName": "Me", "self": True},
                {"email": "other@example.com", "displayName": "Other Person"},
            ],
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        assert "Me" not in episodes[0].participant_names
        assert "Other Person" in episodes[0].participant_names

    @pytest.mark.asyncio
    async def test_extract_with_string_time_format(self):
        """Test extraction when start/end are strings (from calendar_sync.py).

        Regression test for bug where _parse_calendar_time expected dict
        but calendar_sync.py returns string values for start/end.
        """
        extractor = EventExtractor()
        user_id = str(uuid4())

        # This is the format calendar_sync.py actually produces
        calendar_data = {
            "id": "sync-event-123",
            "summary": "Synced Meeting",
            "start": "2024-12-15T09:00:00Z",  # String, not dict!
            "end": "2024-12-15T10:00:00Z",    # String, not dict!
            "location": "Office",
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        episode = episodes[0]
        assert episode.summary == "Synced Meeting"
        assert episode.occurred_at is not None
        assert episode.occurred_at.hour == 9
        assert episode.ended_at is not None
        assert episode.ended_at.hour == 10

    @pytest.mark.asyncio
    async def test_extract_multiple_with_string_times(self):
        """Test extracting multiple events with string time format."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "items": [
                {
                    "id": "event1",
                    "summary": "Morning Sync",
                    "start": "2024-12-15T09:00:00Z",
                    "end": "2024-12-15T09:30:00Z",
                },
                {
                    "id": "event2",
                    "summary": "Afternoon Review",
                    "start": "2024-12-15T14:00:00Z",
                    "end": "2024-12-15T15:00:00Z",
                },
            ]
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 2
        assert episodes[0].summary == "Morning Sync"
        assert episodes[0].occurred_at.hour == 9
        assert episodes[1].summary == "Afternoon Review"
        assert episodes[1].occurred_at.hour == 14


class TestExtractWithLLM:
    """Tests for _extract_with_llm method."""

    @pytest.mark.asyncio
    async def test_extract_from_email_success(self):
        """Test successful extraction from email content."""
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = '''[
            {
                "event_type": "meeting",
                "summary": "Discussion about Q1 planning",
                "occurred_at": "2024-12-10T14:00:00Z",
                "location": "Office Building A",
                "location_type": "physical",
                "participants": ["John Doe", "Jane Smith"],
                "significance": "moderate",
                "emotional_valence": "positive",
                "confidence": 0.85
            }
        ]'''

        extractor = EventExtractor(llm_provider=mock_llm)
        user_id = str(uuid4())

        raw_data = {
            "id": "email123",
            "subject": "Re: Q1 Planning",
            "from": "john@example.com",
            "to": "jane@example.com",
            "date": "2024-12-10",
            "body": "Let's meet tomorrow at 2pm to discuss Q1 planning.",
        }

        episodes = await extractor._extract_with_llm(raw_data, "email", user_id)

        assert len(episodes) == 1
        episode = episodes[0]
        assert episode.summary == "Discussion about Q1 planning"
        assert episode.event_type == EventType.MEETING
        assert episode.location == "Office Building A"
        assert episode.location_type == LocationType.PHYSICAL
        assert "John Doe" in episode.participant_names
        assert "Jane Smith" in episode.participant_names
        assert episode.significance == Significance.MODERATE
        assert episode.emotional_valence == EmotionalValence.POSITIVE
        assert episode.confidence == 0.85
        assert episode.source_type == "email"

    @pytest.mark.asyncio
    async def test_extract_handles_json_in_code_block(self):
        """Test parsing JSON embedded in markdown code block."""
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = '''Here are the events I found:

```json
[
    {
        "event_type": "conversation",
        "summary": "Phone call with client",
        "participants": ["Client XYZ"],
        "significance": "minor",
        "emotional_valence": "neutral",
        "confidence": 0.7
    }
]
```
'''

        extractor = EventExtractor(llm_provider=mock_llm)
        user_id = str(uuid4())

        raw_data = {"id": "email456", "body": "Had a quick call with the client."}

        episodes = await extractor._extract_with_llm(raw_data, "email", user_id)

        assert len(episodes) == 1
        assert episodes[0].summary == "Phone call with client"
        assert episodes[0].event_type == EventType.CONVERSATION

    @pytest.mark.asyncio
    async def test_extract_handles_llm_error(self):
        """Test graceful handling of LLM errors."""
        mock_llm = AsyncMock()
        mock_llm.generate.side_effect = Exception("LLM service unavailable")

        extractor = EventExtractor(llm_provider=mock_llm)
        user_id = str(uuid4())

        raw_data = {"id": "email789", "body": "Some content"}

        episodes = await extractor._extract_with_llm(raw_data, "email", user_id)

        assert episodes == []

    @pytest.mark.asyncio
    async def test_extract_handles_invalid_json(self):
        """Test handling of invalid JSON response from LLM."""
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = "I couldn't find any events in this content."

        extractor = EventExtractor(llm_provider=mock_llm)
        user_id = str(uuid4())

        raw_data = {"id": "email000", "body": "Just a regular message."}

        episodes = await extractor._extract_with_llm(raw_data, "email", user_id)

        assert episodes == []

    @pytest.mark.asyncio
    async def test_extract_empty_content(self):
        """Test extraction from empty content."""
        mock_llm = AsyncMock()
        extractor = EventExtractor(llm_provider=mock_llm)
        user_id = str(uuid4())

        raw_data = {}

        episodes = await extractor._extract_with_llm(raw_data, "email", user_id)

        assert episodes == []
        mock_llm.generate.assert_not_called()


class TestSignificanceToScore:
    """Tests for _significance_to_score method."""

    def test_major_significance(self):
        """Test major significance conversion."""
        extractor = EventExtractor()
        assert extractor._significance_to_score("major") == 0.9

    def test_moderate_significance(self):
        """Test moderate significance conversion."""
        extractor = EventExtractor()
        assert extractor._significance_to_score("moderate") == 0.5

    def test_minor_significance(self):
        """Test minor significance conversion."""
        extractor = EventExtractor()
        assert extractor._significance_to_score("minor") == 0.2

    def test_unknown_significance(self):
        """Test unknown significance defaults to minor."""
        extractor = EventExtractor()
        assert extractor._significance_to_score("unknown") == 0.2

    def test_case_insensitive(self):
        """Test case-insensitive significance parsing."""
        extractor = EventExtractor()
        assert extractor._significance_to_score("MAJOR") == 0.9
        assert extractor._significance_to_score("Moderate") == 0.5


class TestParseCalendarTime:
    """Tests for _parse_calendar_time method."""

    def test_parse_datetime(self):
        """Test parsing dateTime format."""
        extractor = EventExtractor()
        time_obj = {"dateTime": "2024-12-15T14:30:00-05:00"}

        result = extractor._parse_calendar_time(time_obj)

        assert result is not None
        assert result.hour == 14
        assert result.minute == 30

    def test_parse_date(self):
        """Test parsing date format (all-day events)."""
        extractor = EventExtractor()
        time_obj = {"date": "2024-12-25"}

        result = extractor._parse_calendar_time(time_obj)

        assert result is not None
        assert result.year == 2024
        assert result.month == 12
        assert result.day == 25

    def test_parse_datetime_utc(self):
        """Test parsing UTC datetime with Z suffix."""
        extractor = EventExtractor()
        time_obj = {"dateTime": "2024-12-15T14:30:00Z"}

        result = extractor._parse_calendar_time(time_obj)

        assert result is not None
        assert result.hour == 14

    def test_parse_empty_object(self):
        """Test parsing empty time object."""
        extractor = EventExtractor()
        result = extractor._parse_calendar_time({})
        assert result is None

    def test_parse_none(self):
        """Test parsing None."""
        extractor = EventExtractor()
        result = extractor._parse_calendar_time(None)
        assert result is None

    def test_parse_string_datetime_utc(self):
        """Test parsing string datetime with Z suffix (from calendar sync)."""
        extractor = EventExtractor()
        # This is the format returned by calendar_sync.py
        time_str = "2024-12-15T14:30:00Z"

        result = extractor._parse_calendar_time(time_str)

        assert result is not None
        assert result.year == 2024
        assert result.month == 12
        assert result.day == 15
        assert result.hour == 14
        assert result.minute == 30

    def test_parse_string_datetime_with_timezone(self):
        """Test parsing string datetime with timezone offset."""
        extractor = EventExtractor()
        time_str = "2024-12-15T14:30:00-05:00"

        result = extractor._parse_calendar_time(time_str)

        assert result is not None
        assert result.hour == 14
        assert result.minute == 30

    def test_parse_string_date_only(self):
        """Test parsing string date (all-day events from sync)."""
        extractor = EventExtractor()
        time_str = "2024-12-25"

        result = extractor._parse_calendar_time(time_str)

        assert result is not None
        assert result.year == 2024
        assert result.month == 12
        assert result.day == 25

    def test_parse_string_invalid(self):
        """Test parsing invalid string returns None."""
        extractor = EventExtractor()
        time_str = "not-a-date"

        result = extractor._parse_calendar_time(time_str)

        assert result is None


class TestCreateEpisodeFromLLM:
    """Tests for _create_episode_from_llm method."""

    def test_create_complete_episode(self):
        """Test creating episode from complete LLM output."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        llm_output = {
            "event_type": "milestone",
            "summary": "Product Launch",
            "occurred_at": "2024-12-15T10:00:00Z",
            "location": "Company HQ",
            "location_type": "physical",
            "participants": ["CEO", "CTO", "Product Team"],
            "significance": "major",
            "emotional_valence": "positive",
            "confidence": 0.95,
        }

        episode = extractor._create_episode_from_llm(
            llm_output, user_id, "email", "email123"
        )

        assert episode is not None
        assert episode.summary == "Product Launch"
        assert episode.event_type == EventType.MILESTONE
        assert episode.location == "Company HQ"
        assert episode.location_type == LocationType.PHYSICAL
        assert len(episode.participant_names) == 3
        assert episode.significance == Significance.MAJOR
        assert episode.emotional_valence == EmotionalValence.POSITIVE
        assert episode.confidence == 0.95

    def test_create_minimal_episode(self):
        """Test creating episode from minimal LLM output."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        llm_output = {
            "summary": "Quick chat",
        }

        episode = extractor._create_episode_from_llm(llm_output, user_id, "email", None)

        assert episode is not None
        assert episode.summary == "Quick chat"
        assert episode.event_type == EventType.OTHER
        assert episode.significance == Significance.MINOR
        assert episode.emotional_valence == EmotionalValence.NEUTRAL
        assert episode.confidence == 0.5

    def test_clamp_confidence(self):
        """Test that confidence is clamped to 0-1 range."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        # Test high confidence
        episode_high = extractor._create_episode_from_llm(
            {"summary": "Test", "confidence": 1.5}, user_id, "email", None
        )
        assert episode_high.confidence == 1.0

        # Test low confidence
        episode_low = extractor._create_episode_from_llm(
            {"summary": "Test", "confidence": -0.5}, user_id, "email", None
        )
        assert episode_low.confidence == 0.0

    def test_handle_single_participant_string(self):
        """Test handling participants as string instead of list."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        llm_output = {
            "summary": "One-on-one",
            "participants": "Alice Johnson",  # String instead of list
        }

        episode = extractor._create_episode_from_llm(llm_output, user_id, "email", None)

        assert episode is not None
        assert "Alice Johnson" in episode.participant_names


class TestExtractFromRaw:
    """Tests for extract_from_raw routing method."""

    @pytest.mark.asyncio
    async def test_routes_to_calendar_extraction(self):
        """Test that calendar source routes to structured extraction."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "event123",
            "summary": "Test Meeting",
            "start": {"dateTime": "2024-12-15T09:00:00Z"},
            "end": {"dateTime": "2024-12-15T10:00:00Z"},
        }

        episodes = await extractor.extract_from_raw(calendar_data, "calendar", user_id)

        assert len(episodes) == 1
        assert episodes[0].summary == "Test Meeting"
        assert episodes[0].confidence == 0.95  # Calendar extraction confidence

    @pytest.mark.asyncio
    async def test_routes_to_llm_for_email(self):
        """Test that email source routes to LLM extraction."""
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = '[]'

        extractor = EventExtractor(llm_provider=mock_llm)
        user_id = str(uuid4())

        email_data = {"id": "email123", "body": "Test email content"}

        await extractor.extract_from_raw(email_data, "email", user_id)

        mock_llm.generate.assert_called_once()


class TestCreateParticipantEdges:
    """Tests for create_participant_edges method."""

    @pytest.mark.asyncio
    async def test_creates_edges_in_graph(self):
        """Test creation of PARTICIPATED_IN edges."""
        mock_graph = AsyncMock()
        mock_graph.is_connected = True

        extractor = EventExtractor(graph_service=mock_graph)
        user_id = str(uuid4())

        episode = EpisodeRecord.create(
            user_id=user_id,
            summary="Team Meeting",
            event_type=EventType.MEETING,
            participant_names=["Alice", "Bob"],
        )

        person_ids = {
            "Alice": f"urn:continuum:person:{user_id}:alice123",
            "Bob": f"urn:continuum:person:{user_id}:bob456",
        }

        await extractor.create_participant_edges(episode, person_ids)

        # Should have indexed the episode and created 2 relationships
        mock_graph.index_record.assert_called_once()
        assert mock_graph.create_relationship.call_count == 2

    @pytest.mark.asyncio
    async def test_skips_when_graph_not_connected(self):
        """Test that edge creation is skipped when graph not connected."""
        mock_graph = AsyncMock()
        mock_graph.is_connected = False

        extractor = EventExtractor(graph_service=mock_graph)
        user_id = str(uuid4())

        episode = EpisodeRecord.create(
            user_id=user_id,
            summary="Team Meeting",
        )

        await extractor.create_participant_edges(episode, {"Alice": "urn:123"})

        mock_graph.index_record.assert_not_called()
        mock_graph.create_relationship.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_when_no_graph_service(self):
        """Test that edge creation is skipped when graph service is None."""
        extractor = EventExtractor(graph_service=None)
        user_id = str(uuid4())

        episode = EpisodeRecord.create(
            user_id=user_id,
            summary="Team Meeting",
        )

        # Should not raise an error
        await extractor.create_participant_edges(episode, {"Alice": "urn:123"})


class TestDetermineLocationType:
    """Tests for _determine_location_type helper method."""

    def test_physical_location(self):
        """Test detection of physical location."""
        extractor = EventExtractor()
        event = {"location": "123 Main Street, New York"}

        result = extractor._determine_location_type(event)
        assert result == LocationType.PHYSICAL

    def test_virtual_from_conference_data(self):
        """Test detection of virtual meeting from conferenceData."""
        extractor = EventExtractor()
        event = {
            "conferenceData": {"entryPoints": [{"uri": "https://meet.google.com"}]}
        }

        result = extractor._determine_location_type(event)
        assert result == LocationType.VIRTUAL

    def test_virtual_from_zoom_link(self):
        """Test detection of virtual meeting from Zoom link."""
        extractor = EventExtractor()
        event = {"location": "https://zoom.us/j/123456789"}

        result = extractor._determine_location_type(event)
        assert result == LocationType.VIRTUAL

    def test_virtual_from_teams_link(self):
        """Test detection of virtual meeting from Teams."""
        extractor = EventExtractor()
        event = {"location": "Microsoft Teams meeting"}

        result = extractor._determine_location_type(event)
        assert result == LocationType.VIRTUAL

    def test_unknown_when_empty(self):
        """Test unknown location type when no location info."""
        extractor = EventExtractor()
        event = {}

        result = extractor._determine_location_type(event)
        assert result == LocationType.UNKNOWN

    def test_none_location_does_not_crash(self):
        """Test that None location value doesn't raise AttributeError."""
        extractor = EventExtractor()
        event = {"location": None}

        result = extractor._determine_location_type(event)
        assert result == LocationType.UNKNOWN

    def test_none_location_with_conference_data(self):
        """Test None location with conferenceData still detects virtual."""
        extractor = EventExtractor()
        event = {
            "location": None,
            "conferenceData": {"entryPoints": [{"uri": "https://meet.google.com"}]},
        }

        result = extractor._determine_location_type(event)
        assert result == LocationType.VIRTUAL


class TestDetermineCalendarSignificanceNoneSafety:
    """Tests for None-safe handling in _determine_calendar_significance."""

    def test_none_summary_does_not_crash(self):
        """Test that None summary doesn't raise AttributeError."""
        extractor = EventExtractor()
        event = {"summary": None, "start": {"dateTime": "2024-12-15T09:00:00Z"}, "end": {"dateTime": "2024-12-15T09:30:00Z"}}

        result = extractor._determine_calendar_significance(event)
        assert result == Significance.MINOR

    def test_none_description_does_not_crash(self):
        """Test that None description doesn't raise AttributeError."""
        extractor = EventExtractor()
        event = {"summary": "Test", "description": None}

        result = extractor._determine_calendar_significance(event)
        assert result == Significance.MINOR

    def test_both_none_does_not_crash(self):
        """Test that both summary and description None doesn't crash."""
        extractor = EventExtractor()
        event = {"summary": None, "description": None}

        result = extractor._determine_calendar_significance(event)
        assert result == Significance.MINOR

    def test_none_fields_with_many_attendees_still_detects_major(self):
        """Test that significance detection works even with None text fields."""
        extractor = EventExtractor()
        event = {
            "summary": None,
            "description": None,
            "attendees": [{"email": f"user{i}@example.com"} for i in range(15)],
        }

        result = extractor._determine_calendar_significance(event)
        assert result == Significance.MAJOR


class TestExtractFromCalendarNoneSafety:
    """Tests for None-safe extraction from calendar events."""

    @pytest.mark.asyncio
    async def test_extract_event_with_none_location(self):
        """Test extraction of event where location is explicitly None."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "event_none_loc",
            "summary": "Meeting",
            "start": {"dateTime": "2024-12-15T09:00:00Z"},
            "end": {"dateTime": "2024-12-15T10:00:00Z"},
            "location": None,
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        assert episodes[0].location is None
        assert episodes[0].location_type == LocationType.UNKNOWN

    @pytest.mark.asyncio
    async def test_extract_event_with_none_summary_and_description(self):
        """Test extraction of event with None summary and description."""
        extractor = EventExtractor()
        user_id = str(uuid4())

        calendar_data = {
            "id": "event_none_text",
            "summary": None,
            "description": None,
            "location": None,
            "start": {"dateTime": "2024-12-15T09:00:00Z"},
            "end": {"dateTime": "2024-12-15T10:00:00Z"},
        }

        episodes = await extractor._extract_from_calendar(calendar_data, user_id)

        assert len(episodes) == 1
        assert episodes[0].significance == Significance.MINOR


class TestCreateParticipantEdgesRecordType:
    """Tests for correct record_type in create_participant_edges."""

    @pytest.mark.asyncio
    async def test_indexes_episode_with_correct_record_type(self):
        """Test that create_participant_edges uses 'EpisodeRecord' record_type."""
        mock_graph = AsyncMock()
        mock_graph.is_connected = True

        extractor = EventExtractor(graph_service=mock_graph)
        user_id = str(uuid4())

        episode = EpisodeRecord.create(
            user_id=user_id,
            summary="Team Meeting",
            event_type=EventType.MEETING,
            participant_names=["Alice"],
        )

        person_ids = {"Alice": f"urn:continuum:person:{user_id}:alice123"}

        await extractor.create_participant_edges(episode, person_ids)

        mock_graph.index_record.assert_called_once()
        call_kwargs = mock_graph.index_record.call_args[1]
        assert call_kwargs["record_type"] == "EpisodeRecord"
