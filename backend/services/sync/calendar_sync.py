"""Google Calendar synchronization logic."""

from datetime import datetime, timedelta, timezone
from typing import Optional, List
from uuid import UUID, uuid4

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from backend.services.sync.models import CalendarEvent
from backend.storage.interface import StorageService

logger = structlog.get_logger()


async def sync_calendar(
    user_id: UUID,
    credentials: Credentials,
    storage: StorageService,
    cursor: Optional[str] = None,
) -> tuple[int, Optional[str]]:
    """Sync Google Calendar events.

    Args:
        user_id: The user's UUID.
        credentials: Google OAuth credentials.
        storage: Storage service for writing data.
        cursor: Optional sync token for incremental sync.

    Returns:
        Tuple of (items_synced, new_cursor).
    """
    service = build("calendar", "v3", credentials=credentials)

    items_synced = 0
    new_cursor = cursor

    try:
        # List events, using sync token if available
        if cursor:
            events_result = (
                service.events()
                .list(calendarId="primary", syncToken=cursor)
                .execute()
            )
        else:
            # Initial sync - get events from last 30 days
            time_min = datetime.now(timezone.utc).replace(
                hour=0, minute=0, second=0
            )
            time_min = time_min - timedelta(days=30)

            events_result = (
                service.events()
                .list(
                    calendarId="primary",
                    timeMin=time_min.isoformat(),
                    maxResults=100,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )

        events = events_result.get("items", [])

        for event in events:
            # Extract start/end times
            start = event.get("start", {})
            end = event.get("end", {})

            attendee_emails = [
                a.get("email", "") for a in event.get("attendees", [])
            ]

            event_data = CalendarEvent(
                id=event["id"],
                summary=event.get("summary"),
                description=event.get("description"),
                location=event.get("location"),
                start=start.get("dateTime") or start.get("date"),
                end=end.get("dateTime") or end.get("date"),
                attendees=attendee_emails,
                status=event.get("status", "confirmed"),
            )

            await storage.write_memory(
                user_id=user_id,
                memory_type="calendar_event",
                memory_id=uuid4(),
                data=event_data,
            )
            items_synced += 1

        new_cursor = events_result.get("nextSyncToken")

    except Exception as e:
        if "410" in str(e) or "fullSyncRequired" in str(e).lower():
            # Sync token invalid, need full sync
            return await sync_calendar(user_id, credentials, storage, None)
        raise

    return items_synced, new_cursor
