"""Google Calendar sync service.

Provides calendar event synchronization from Google Calendar to canonical JSON storage.
Events are stored in JSON-LD format with provenance tracking.
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from backend.config import Settings, get_settings
from backend.memory.schemas.base import SCHEMA_CONTEXT, create_urn
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger()


class CalendarSyncService:
    """Service for syncing Google Calendar events to canonical storage.

    Fetches calendar events from Google Calendar API and stores them as
    JSON-LD formatted files in canonical storage. Each event is stored
    as a separate JSON file with full provenance tracking.
    """

    def __init__(
        self,
        storage_service: Optional[StorageService] = None,
        settings: Optional[Settings] = None,
    ):
        """Initialize the Calendar sync service.

        Args:
            storage_service: Storage service for writing canonical JSON files.
                If not provided, uses the configured storage service.
            settings: Application settings. If not provided, uses default settings.
        """
        self._storage = storage_service or get_storage_service()
        self._settings = settings or get_settings()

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
        event: Dict[str, Any],
        user_id: UUID,
        calendar_id: str,
    ) -> Dict[str, Any]:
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
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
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
        event: Dict[str, Any],
        calendar_id: str,
    ) -> str:
        """Store a calendar event as JSON in canonical storage.

        Args:
            user_id: The user's UUID.
            event: Raw Google Calendar event data.
            calendar_id: The calendar ID this event belongs to.

        Returns:
            The storage path where the event was written.
        """
        event_id = event.get("id", "")
        path = self._build_raw_path(user_id, event_id)

        # Convert to JSON-LD format
        jsonld_event = self._convert_to_jsonld(event, user_id, calendar_id)

        # Serialize to JSON
        json_content = json.dumps(jsonld_event, indent=2, default=str)
        content_bytes = json_content.encode("utf-8")

        # Write to storage using the underlying storage client
        # Access the internal storage client for raw file writes
        storage = self._storage._get_storage()
        storage.upload(
            path,
            content_bytes,
            file_options={
                "content-type": "application/json",
                "upsert": "true",
            },
        )

        logger.debug(
            "Stored calendar event",
            user_id=str(user_id),
            event_id=event_id,
            path=path,
        )

        return path

    async def sync_events(
        self,
        user_id: UUID,
        credentials: Credentials,
        calendar_id: str = "primary",
        time_min: Optional[datetime] = None,
        time_max: Optional[datetime] = None,
        max_results: int = 100,
    ) -> List[str]:
        """Fetch and store calendar events from a specific calendar.

        Args:
            user_id: The user's UUID.
            credentials: Google OAuth credentials with calendar.readonly scope.
            calendar_id: Calendar ID to sync from (default: "primary").
            time_min: Minimum time bound for events. If None, no lower bound.
            time_max: Maximum time bound for events. If None, no upper bound.
            max_results: Maximum number of events to fetch per request.

        Returns:
            List of storage paths where events were written.
        """
        service = self._build_calendar_service(credentials)
        stored_paths: List[str] = []

        # Build request parameters
        request_params: Dict[str, Any] = {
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
                path = await self._store_event(user_id, event, calendar_id)
                stored_paths.append(path)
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

        return stored_paths

    async def sync_all_calendars(
        self,
        user_id: UUID,
        credentials: Credentials,
        time_min: Optional[datetime] = None,
        time_max: Optional[datetime] = None,
        max_results_per_calendar: int = 100,
    ) -> Dict[str, List[str]]:
        """Sync events from all accessible calendars for a user.

        Args:
            user_id: The user's UUID.
            credentials: Google OAuth credentials with calendar.readonly scope.
            time_min: Minimum time bound for events. If None, no lower bound.
            time_max: Maximum time bound for events. If None, no upper bound.
            max_results_per_calendar: Maximum events to fetch per calendar.

        Returns:
            Dictionary mapping calendar IDs to lists of stored paths.
        """
        service = self._build_calendar_service(credentials)
        results: Dict[str, List[str]] = {}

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
                paths = await self.sync_events(
                    user_id=user_id,
                    credentials=credentials,
                    calendar_id=calendar_id,
                    time_min=time_min,
                    time_max=time_max,
                    max_results=max_results_per_calendar,
                )
                results[calendar_id] = paths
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

        return results


def get_calendar_sync_service(
    storage_service: Optional[StorageService] = None,
    settings: Optional[Settings] = None,
) -> CalendarSyncService:
    """Factory function to create CalendarSyncService.

    Args:
        storage_service: Optional storage service override.
        settings: Optional settings override.

    Returns:
        Configured CalendarSyncService instance.
    """
    return CalendarSyncService(
        storage_service=storage_service,
        settings=settings,
    )
