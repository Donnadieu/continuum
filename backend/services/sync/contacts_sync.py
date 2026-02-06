"""Google Contacts synchronization logic."""

from typing import Any, Callable, Optional
from uuid import NAMESPACE_URL, UUID, uuid5

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from backend.services.sync.models import Contact
from backend.storage.interface import StorageService

logger = structlog.get_logger()

# Maximum page size allowed by Google People API (1000)
MAX_PAGE_SIZE = 1000

# Type alias for page callback function
PageCallback = Callable[[list[dict[str, Any]]], None]


async def _process_contacts(
    connections: list[dict[str, Any]],
    user_id: UUID,
    storage: "StorageService[Any]",
) -> tuple[int, list[dict[str, Any]]]:
    """Process a list of contacts and store them.

    Args:
        connections: List of person data from Google People API.
        user_id: The user's UUID.
        storage: Storage service for writing data.

    Returns:
        Tuple of (items_synced, raw_items).
    """
    items_synced = 0
    raw_items: list[dict[str, Any]] = []

    for person in connections:
        # Skip deleted contacts (returned during incremental sync)
        metadata = person.get("metadata", {})
        if metadata.get("deleted"):
            continue

        # Extract data
        names = person.get("names", [])
        display_name = names[0].get("displayName") if names else None

        emails = [
            e.get("value", "") for e in person.get("emailAddresses", [])
        ]

        phones = [
            p.get("value", "") for p in person.get("phoneNumbers", [])
        ]

        orgs = person.get("organizations", [])
        org = orgs[0].get("name") if orgs else None
        title = orgs[0].get("title") if orgs else None

        contact_data = Contact(
            resource_name=person["resourceName"],
            display_name=display_name,
            emails=emails,
            phones=phones,
            organization=org,
            title=title,
        )

        # Use deterministic UUID based on resource name for idempotent writes
        memory_id = uuid5(NAMESPACE_URL, f"contact:{person['resourceName']}")
        await storage.write_memory(
            user_id=user_id,
            memory_type="contact",
            memory_id=memory_id,
            data=contact_data,
        )
        items_synced += 1

        # Build raw item for extraction
        raw_items.append({
            "id": person["resourceName"],
            "display_name": display_name,
            "email_addresses": emails,
            "phone_numbers": phones,
            "organizations": [{"name": org, "title": title}] if org else [],
            "source_type": "google_contacts",
            "source_integration": "contacts",
        })

    return items_synced, raw_items


async def sync_contacts(
    user_id: UUID,
    credentials: Credentials,
    storage: "StorageService[Any]",
    cursor: Optional[str] = None,
    _full_sync_retry: bool = False,
    on_page_processed: Optional[PageCallback] = None,
) -> tuple[int, Optional[str], list[dict[str, Any]]]:
    """Sync Google Contacts with full pagination support.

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
    service = build("people", "v1", credentials=credentials)

    items_synced = 0
    total_items = 0
    new_cursor: Optional[str] = None
    # Only accumulate raw_items when not using batch processing
    raw_items: list[dict[str, Any]] = []

    # Build base request parameters (immutable - do not modify during pagination)
    # requestSyncToken=True enables getting nextSyncToken for future incremental syncs
    base_params: dict[str, Any] = {
        "resourceName": "people/me",
        "pageSize": MAX_PAGE_SIZE,
        "personFields": "names,emailAddresses,phoneNumbers,organizations",
        "requestSyncToken": True,
    }

    # Use sync token for incremental sync if provided
    if cursor:
        base_params["syncToken"] = cursor

    page_token: Optional[str] = None
    page_count = 0
    results: dict[str, Any] = {}

    try:
        # Pagination loop - fetch all pages
        while True:
            page_count += 1

            # Create fresh params copy for this request (never mutate base_params)
            current_params = base_params.copy()
            if page_token:
                current_params["pageToken"] = page_token

            results = (
                service.people()
                .connections()
                .list(**current_params)
                .execute()
            )

            connections = results.get("connections", [])
            logger.info(
                "contacts_sync_page",
                user_id=str(user_id),
                page=page_count,
                contacts_in_page=len(connections),
            )

            # Process contacts in this page
            page_synced, page_items = await _process_contacts(
                connections, user_id, storage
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

            # Get next page token (None if no more pages)
            page_token = results.get("nextPageToken")
            if not page_token:
                break

        # Capture sync token ONLY after all pages are fetched
        # The nextSyncToken is only present on the final page
        new_cursor = results.get("nextSyncToken")

        if new_cursor is None and items_synced > 0:
            logger.warning(
                "contacts_sync_no_sync_token",
                user_id=str(user_id),
                items_synced=items_synced,
            )

        logger.info(
            "contacts_sync_complete",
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
                "contacts_sync_token_expired",
                user_id=str(user_id),
                error=str(e),
            )
            # Prevent infinite recursion if full sync also gets 410
            if _full_sync_retry:
                raise
            return await sync_contacts(
                user_id, credentials, storage, cursor=None,
                _full_sync_retry=True, on_page_processed=on_page_processed
            )
        raise

    return items_synced, new_cursor, raw_items
