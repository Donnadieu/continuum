"""Google Calendar sync service.

Provides calendar event synchronization from Google Calendar to canonical JSON storage.
Events are stored in JSON-LD format with provenance tracking, and EpisodeRecords
are created via MemoryService for indexing in Neo4j.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from backend.config import Settings, get_settings
from backend.memory.schemas.base import SCHEMA_CONTEXT, create_urn
from backend.memory.schemas.episode import (
    EpisodeRecord,
    EventType,
    LocationType,
    Significance,
)
from backend.memory.service import MemoryService, get_memory_service
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger()


class CalendarSyncService:
    """Service for syncing Google Calendar events to canonical storage.

    Fetches calendar events from Google Calendar API and stores them as
    JSON-LD formatted files in canonical storage. Creates EpisodeRecords
    via MemoryService for indexing in Neo4j.
    """

    def __init__(
        self,
        storage_service: StorageService | None = None,
        settings: Settings | None = None,
        memory_service: MemoryService | None = None,
    ):
        """Initialize the Calendar sync service.

        Args:
            storage_service: Storage service for writing canonical JSON files.
                If not provided, uses the configured storage service.
            settings: Application settings. If not provided, uses default settings.
            memory_service: Optional MemoryService for creating EpisodeRecords.
                           If not provided, creates default instance.
        """
        self._storage = storage_service or get_storage_service()
        self._settings = settings or get_settings()
        self._memory_service = memory_service or get_memory_service(storage=self._storage)

    def _build_calendar_service(self, credentials: Credentials):
        """Build the Google Calendar API service.

        Args:
            credentials: Google OAuth credentials with calendar scope.

        Returns:
            Google Calendar API service instance.
        """
        return build("calendar", "v3", credentials=credentials)

    def _build_raw_path(self, user_id: UUID, event_id: str) -> str:
        """Build the storage path for a raw calendar event.

        Args:
            user_id: The user's UUID.
            event_id: The Google Calendar event ID.

        Returns:
            Storage path in format: users/{user_id}/raw/calendar/{event_id}.json
        """
        # Sanitize event_id to be filesystem-safe
        safe_event_id = event_id.replace("/", "_").replace("\\", "_")
        return f"users/{user_id}/raw/calendar/{safe_event_id}.json"

    def _convert_to_jsonld(
        self,
        event: dict[str, Any],
        user_id: UUID,
        calendar_id: str,
    ) -> dict[str, Any]:
        """Convert a Google Calendar event to JSON-LD format.

        Args:
            event: Raw Google Calendar event data.
            user_id: The user's UUID.
            calendar_id: The calendar ID this event belongs to.

        Returns:
            JSON-LD formatted event with @context, @type, and @id fields.
        """
        event_id = event.get("id", "")

        # Build the JSON-LD record
        jsonld_event = {
            "@context": SCHEMA_CONTEXT,
            "@type": "CalendarEvent",
            "@id": create_urn("calendar_event", user_id, event_id),
            "user_id": str(user_id),
            "source": {
                "provider": "google_calendar",
                "calendar_id": calendar_id,
                "event_id": event_id,
            },
            "created_at": datetime.now(UTC).isoformat(),
            "updated_at": datetime.now(UTC).isoformat(),
            # Preserve original Google Calendar data
            "raw_data": event,
            # Extract key fields for easy access
            "summary": event.get("summary"),
            "description": event.get("description"),
            "location": event.get("location"),
            "start": event.get("start"),
            "end": event.get("end"),
            "attendees": event.get("attendees", []),
            "organizer": event.get("organizer"),
            "status": event.get("status"),
            "html_link": event.get("htmlLink"),
            "hangout_link": event.get("hangoutLink"),
            "conference_data": event.get("conferenceData"),
            "recurrence": event.get("recurrence"),
            "recurring_event_id": event.get("recurringEventId"),
        }

        return jsonld_event

    async def _store_event(
        self,
        user_id: UUID,
        event: dict[str, Any],
        calendar_id: str,
    ) -> tuple[str, dict[str, Any]]:
        """Store a calendar event as JSON and create EpisodeRecord.

        Args:
            user_id: The user's UUID.
            event: Raw Google Calendar event data.
            calendar_id: The calendar ID this event belongs to.

        Returns:
            Tuple of (storage_path, raw_item):
                - storage_path: The storage path where the event was written.
                - raw_item: Dict with extraction-ready fields (id, summary,
                  description, attendees, start, end, location, source_type,
                  source_integration).
        """
        event_id = event.get("id", "")

        # Convert to JSON-LD format
        jsonld_event = self._convert_to_jsonld(event, user_id, calendar_id)

        # Write to storage using write_raw_data
        path = await self._storage.write_raw_data(
            user_id=user_id,
            data_type="calendar",
            data_id=event_id,
            data=jsonld_event,
        )

        # Parse event times
        occurred_at = self._parse_event_time(event.get("start"))
        ended_at = self._parse_event_time(event.get("end"))

        # Determine location type
        location = event.get("location")
        location_type = LocationType.UNKNOWN
        if event.get("hangoutLink") or event.get("conferenceData"):
            location_type = LocationType.VIRTUAL
        elif location:
            location_type = LocationType.PHYSICAL

        # Extract participant names from attendees
        participant_names = self._extract_participant_names(event.get("attendees", []))

        # Create EpisodeRecord via MemoryService (indexes in Neo4j if available)
        episode = EpisodeRecord.create(
            user_id=str(user_id),
            summary=event.get("summary", "Untitled Event"),
            event_type=EventType.MEETING,
            occurred_at=occurred_at,
            ended_at=ended_at,
            location=location,
            location_type=location_type,
            participant_names=participant_names,
            significance=Significance.MINOR,
            confidence=0.8,  # Calendar events have high confidence
            source_type="calendar",
            source_id=event_id,
            notes=event.get("description"),
        )

        await self._memory_service.save_episode(user_id, episode)

        logger.debug(
            "Stored calendar event and created episode",
            user_id=str(user_id),
            event_id=event_id,
            path=path,
            episode_id=episode.id,
        )

        # Build raw item for extraction processing
        raw_item: dict[str, Any] = {
            "id": event_id,
            "summary": event.get("summary"),
            "description": event.get("description"),
            "attendees": [
                {
                    "email": a.get("email"),
                    "displayName": a.get("displayName"),
                    "responseStatus": a.get("responseStatus"),
                }
                for a in event.get("attendees", [])
            ],
            "start": event.get("start"),
            "end": event.get("end"),
            "location": event.get("location"),
            "source_type": "google_calendar",
            "source_integration": "calendar",
        }

        return path, raw_item

    def _parse_event_time(self, time_data: dict[str, Any] | None) -> datetime | None:
        """Parse Google Calendar event time to datetime.

        Args:
            time_data: Time data from Google Calendar (dateTime or date).

        Returns:
            Parsed datetime or None if parsing fails.
        """
        if not time_data:
            return None

        # Try dateTime first (for timed events)
        date_time_str = time_data.get("dateTime")
        if date_time_str:
            try:
                # Handle ISO format with timezone
                return datetime.fromisoformat(date_time_str.replace("Z", "+00:00"))
            except ValueError:
                pass

        # Try date (for all-day events)
        date_str = time_data.get("date")
        if date_str:
            try:
                return datetime.strptime(date_str, "%Y-%m-%d").replace(
                    tzinfo=UTC
                )
            except ValueError:
                pass

        return None

    def _extract_participant_names(
        self, attendees: list[dict[str, Any]]
    ) -> list[str]:
        """Extract participant names from attendees list.

        Args:
            attendees: List of attendee objects from Google Calendar.

        Returns:
            List of participant names.
        """
        names: list[str] = []
        for attendee in attendees:
            # Prefer displayName, fall back to email
            name = attendee.get("displayName") or attendee.get("email")
            if name:
                names.append(name)
        return names

    async def sync_events(
        self,
        user_id: UUID,
        credentials: Credentials,
        calendar_id: str = "primary",
        time_min: datetime | None = None,
        time_max: datetime | None = None,
        max_results: int = 100,
    ) -> tuple[list[str], list[dict[str, Any]]]:
        """Fetch and store calendar events from a specific calendar.

        Args:
            user_id: The user's UUID.
            credentials: Google OAuth credentials with calendar.readonly scope.
            calendar_id: Calendar ID to sync from (default: "primary").
            time_min: Minimum time bound for events. If None, no lower bound.
            time_max: Maximum time bound for events. If None, no upper bound.
            max_results: Maximum number of events to fetch per request.

        Returns:
            Tuple of (stored_paths, raw_items):
                - stored_paths: List of storage paths where events were written.
                - raw_items: List of raw item dicts for extraction processing,
                  each containing id, summary, description, attendees, start,
                  end, location, source_type, and source_integration.
        """
        service = self._build_calendar_service(credentials)
        stored_paths: list[str] = []
        raw_items: list[dict[str, Any]] = []

        # Build request parameters
        request_params: dict[str, Any] = {
            "calendarId": calendar_id,
            "maxResults": max_results,
            "singleEvents": True,  # Expand recurring events
            "orderBy": "startTime",
        }

        if time_min:
            request_params["timeMin"] = time_min.isoformat()
        if time_max:
            request_params["timeMax"] = time_max.isoformat()

        logger.info(
            "Starting calendar sync",
            user_id=str(user_id),
            calendar_id=calendar_id,
        )

        # Fetch events with pagination
        page_token = None
        total_events = 0

        while True:
            if page_token:
                request_params["pageToken"] = page_token

            events_result = service.events().list(**request_params).execute()
            events = events_result.get("items", [])

            for event in events:
                path, raw_item = await self._store_event(user_id, event, calendar_id)
                stored_paths.append(path)
                if raw_item:
                    raw_items.append(raw_item)
                total_events += 1

            page_token = events_result.get("nextPageToken")
            if not page_token:
                break

        logger.info(
            "Calendar sync completed",
            user_id=str(user_id),
            calendar_id=calendar_id,
            events_synced=total_events,
        )

        return stored_paths, raw_items

    async def sync_all_calendars(
        self,
        user_id: UUID,
        credentials: Credentials,
        time_min: datetime | None = None,
        time_max: datetime | None = None,
        max_results_per_calendar: int = 100,
    ) -> tuple[dict[str, list[str]], list[dict[str, Any]]]:
        """Sync events from all accessible calendars for a user.

        Args:
            user_id: The user's UUID.
            credentials: Google OAuth credentials with calendar.readonly scope.
            time_min: Minimum time bound for events. If None, no lower bound.
            time_max: Maximum time bound for events. If None, no upper bound.
            max_results_per_calendar: Maximum events to fetch per calendar.

        Returns:
            Tuple of (results, raw_items):
                - results: Dictionary mapping calendar IDs to lists of stored paths.
                - raw_items: Combined list of all raw items from all calendars.
        """
        service = self._build_calendar_service(credentials)
        results: dict[str, list[str]] = {}
        all_raw_items: list[dict[str, Any]] = []

        logger.info(
            "Starting full calendar sync",
            user_id=str(user_id),
        )

        # Fetch list of calendars
        calendar_list = service.calendarList().list().execute()
        calendars = calendar_list.get("items", [])

        for calendar in calendars:
            calendar_id = calendar.get("id")
            if not calendar_id:
                continue

            # Check if calendar has read access
            access_role = calendar.get("accessRole", "")
            if access_role not in ("owner", "writer", "reader"):
                logger.debug(
                    "Skipping calendar without read access",
                    calendar_id=calendar_id,
                    access_role=access_role,
                )
                continue

            try:
                paths, raw_items = await self.sync_events(
                    user_id=user_id,
                    credentials=credentials,
                    calendar_id=calendar_id,
                    time_min=time_min,
                    time_max=time_max,
                    max_results=max_results_per_calendar,
                )
                results[calendar_id] = paths
                all_raw_items.extend(raw_items)
            except Exception as e:
                logger.error(
                    "Failed to sync calendar",
                    user_id=str(user_id),
                    calendar_id=calendar_id,
                    error=str(e),
                )
                results[calendar_id] = []

        total_events = sum(len(paths) for paths in results.values())
        logger.info(
            "Full calendar sync completed",
            user_id=str(user_id),
            calendars_synced=len(results),
            total_events=total_events,
        )

        return results, all_raw_items


def get_calendar_sync_service(
    storage_service: StorageService | None = None,
    settings: Settings | None = None,
    memory_service: MemoryService | None = None,
) -> CalendarSyncService:
    """Factory function to create CalendarSyncService.

    Args:
        storage_service: Optional storage service override.
        settings: Optional settings override.
        memory_service: Optional MemoryService for creating EpisodeRecords.

    Returns:
        Configured CalendarSyncService instance.
    """
    return CalendarSyncService(
        storage_service=storage_service,
        settings=settings,
        memory_service=memory_service,
    )
