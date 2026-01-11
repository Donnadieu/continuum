"""Google Contacts synchronization logic."""

from typing import Any, Optional, List
from uuid import UUID, uuid4

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from backend.services.sync.models import Contact
from backend.storage.interface import StorageService

logger = structlog.get_logger()


async def sync_contacts(
    user_id: UUID,
    credentials: Credentials,
    storage: StorageService,
    cursor: Optional[str] = None,
) -> tuple[int, Optional[str], list[dict[str, Any]]]:
    """Sync Google Contacts.

    Args:
        user_id: The user's UUID.
        credentials: Google OAuth credentials.
        storage: Storage service for writing data.
        cursor: Optional page token for pagination.

    Returns:
        Tuple of (items_synced, new_cursor, raw_items) where raw_items is
        a list of dicts for extraction processing.
    """
    service = build("people", "v1", credentials=credentials)

    items_synced = 0
    new_cursor = None
    raw_items: list[dict[str, Any]] = []

    # Get connections (contacts)
    results = (
        service.people()
        .connections()
        .list(
            resourceName="people/me",
            pageSize=100,
            personFields="names,emailAddresses,phoneNumbers,organizations",
            pageToken=cursor if cursor else None,
        )
        .execute()
    )

    connections = results.get("connections", [])

    for person in connections:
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

        await storage.write_memory(
            user_id=user_id,
            memory_type="contact",
            memory_id=uuid4(),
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

    new_cursor = results.get("nextPageToken")
    return items_synced, new_cursor, raw_items
