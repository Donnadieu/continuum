"""Google Calendar synchronization logic."""

from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional
from uuid import NAMESPACE_URL, UUID, uuid5

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from backend.services.sync.models import CalendarEvent
from backend.storage.interface import StorageService

logger = structlog.get_logger()

# Maximum page size allowed by Google Calendar API
MAX_RESULTS = 250

# Type alias for page callback function
PageCallback = Callable[[list[dict[str, Any]]], None]


async def _process_events(
    events: list[dict[str, Any]],
    user_id: UUID,
    storage: "StorageService[Any]",
) -> tuple[int, list[dict[str, Any]]]:
    """Process a list of calendar events and store them.

    Args:
        events: List of event data from Google Calendar API.
        user_id: The user's UUID.
        storage: Storage service for writing data.

    Returns:
        Tuple of (items_synced, raw_items).
    """
    items_synced = 0
    raw_items: list[dict[str, Any]] = []

    for event in events:
        # Skip cancelled events
        if event.get("status") == "cancelled":
            continue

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
            recurrence=event.get("recurrence"),
            recurring_event_id=event.get("recurringEventId"),
        )

        # Use deterministic UUID based on event ID for idempotent writes
        memory_id = uuid5(NAMESPACE_URL, f"calendar:{event['id']}")
        await storage.write_memory(
            user_id=user_id,
            memory_type="calendar_event",
            memory_id=memory_id,
            data=event_data,
        )
        items_synced += 1

        # Build raw item for extraction
        raw_item: dict[str, Any] = {
            "id": event["id"],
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
            "start": start.get("dateTime") or start.get("date"),
            "end": end.get("dateTime") or end.get("date"),
            "location": event.get("location"),
            "source_type": "google_calendar",
            "source_integration": "calendar",
        }
        if event.get("recurrence"):
            raw_item["recurrence"] = event["recurrence"]
        if event.get("recurringEventId"):
            raw_item["recurringEventId"] = event["recurringEventId"]
        raw_items.append(raw_item)

    return items_synced, raw_items


async def sync_calendar(
    user_id: UUID,
    credentials: Credentials,
    storage: "StorageService[Any]",
    cursor: Optional[str] = None,
    _full_sync_retry: bool = False,
    on_page_processed: Optional[PageCallback] = None,
) -> tuple[int, Optional[str], list[dict[str, Any]]]:
    """Sync Google Calendar events with full pagination support.

    Args:
        user_id: The user's UUID.
        credentials: Google OAuth credentials.
        storage: Storage service for writing data.
        cursor: Optional sync token for incremental sync.
        _full_sync_retry: Internal flag to prevent infinite recursion on 410 errors.
        on_page_processed: Optional callback invoked with raw items after each page.
            When provided, enables batch processing mode where items are processed
            per-page instead of accumulated. This prevents memory exhaustion for
            large syncs.

    Returns:
        Tuple of (items_synced, new_cursor, raw_items) where raw_items is
        a list of dicts for extraction processing. When on_page_processed is
        provided, raw_items will be empty (items are processed via callback).
    """
    service = build("calendar", "v3", credentials=credentials)

    items_synced = 0
    total_items = 0
    new_cursor: Optional[str] = None
    # Only accumulate raw_items when not using batch processing
    raw_items: list[dict[str, Any]] = []

    try:
        # Build initial request - use sync token for incremental sync
        if cursor:
            # Incremental sync using sync token
            request = service.events().list(
                calendarId="primary",
                syncToken=cursor,
                maxResults=MAX_RESULTS,
            )
        else:
            # Initial sync - get events from last 30 days
            time_min = datetime.now(timezone.utc).replace(
                hour=0, minute=0, second=0
            )
            time_min = time_min - timedelta(days=30)

            request = service.events().list(
                calendarId="primary",
                timeMin=time_min.isoformat(),
                maxResults=MAX_RESULTS,
            )

        # Pagination loop - fetch all pages
        page_count = 0
        while request is not None:
            page_count += 1
            events_result = request.execute()

            events = events_result.get("items", [])
            logger.info(
                "calendar_sync_page",
                user_id=str(user_id),
                page=page_count,
                events_in_page=len(events),
            )

            # Process events in this page
            page_synced, page_items = await _process_events(
                events, user_id, storage
            )
            items_synced += page_synced
            total_items += len(page_items)

            # Batch processing: invoke callback and clear page items
            if on_page_processed is not None and page_items:
                on_page_processed(page_items)
                # Clear page_items after callback to free memory
                page_items.clear()
            else:
                # Legacy mode: accumulate all items
                raw_items.extend(page_items)

            # Get next page request (returns None if no more pages)
            request = service.events().list_next(request, events_result)

        # Capture sync token ONLY after all pages are fetched
        # The nextSyncToken is only present on the final page
        new_cursor = events_result.get("nextSyncToken")

        logger.info(
            "calendar_sync_complete",
            user_id=str(user_id),
            total_pages=page_count,
            total_items=total_items,
            has_sync_token=new_cursor is not None,
            batch_mode=on_page_processed is not None,
        )

    except HttpError as e:
        # 410 Gone: syncToken is invalid or expired, need full sync
        if e.status_code == 410:
            logger.warning(
                "calendar_sync_token_expired",
                user_id=str(user_id),
                error=str(e),
            )
            # Prevent infinite recursion if full sync also gets 410
            if _full_sync_retry:
                raise
            return await sync_calendar(
                user_id, credentials, storage, cursor=None,
                _full_sync_retry=True, on_page_processed=on_page_processed
            )
        raise

    return items_synced, new_cursor, raw_items
