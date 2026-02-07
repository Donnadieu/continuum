"""Gmail synchronization logic."""

from typing import Any, Optional, List
from uuid import UUID, uuid4

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from backend.services.sync.models import GmailMessage
from backend.storage.interface import StorageService

logger = structlog.get_logger()


async def sync_gmail(
    user_id: UUID,
    credentials: Credentials,
    storage: StorageService,
    cursor: Optional[str] = None,
) -> tuple[int, Optional[str], list[dict[str, Any]]]:
    """Sync Gmail messages.

    Args:
        user_id: The user's UUID.
        credentials: Google OAuth credentials.
        storage: Storage service for writing data.
        cursor: Optional history ID for incremental sync.

    Returns:
        Tuple of (items_synced, new_cursor, raw_items) where raw_items is
        a list of dicts for extraction processing.
    """
    # Build Gmail service
    service = build("gmail", "v1", credentials=credentials)

    items_synced = 0
    new_cursor = cursor
    raw_items: list[dict[str, Any]] = []

    # Get profile for historyId
    profile = service.users().getProfile(userId="me").execute()
    current_history_id = profile.get("historyId")

    if cursor:
        # Incremental sync using history API
        try:
            message_ids = []
            page_token = None
            while True:
                list_kwargs: dict[str, Any] = {
                    "userId": "me",
                    "startHistoryId": cursor,
                    "historyTypes": ["messageAdded"],
                }
                if page_token:
                    list_kwargs["pageToken"] = page_token
                history = (
                    service.users()
                    .history()
                    .list(**list_kwargs)
                    .execute()
                )

                for record in history.get("history", []):
                    for msg in record.get("messagesAdded", []):
                        message_ids.append(msg["message"]["id"])

                page_token = history.get("nextPageToken")
                if not page_token:
                    break

            # Fetch full message details
            for msg_id in message_ids:
                msg = (
                    service.users()
                    .messages()
                    .get(userId="me", id=msg_id, format="metadata")
                    .execute()
                )

                # Extract headers
                headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}

                message_data = GmailMessage(
                    id=msg["id"],
                    thread_id=msg.get("threadId", ""),
                    snippet=msg.get("snippet", ""),
                    subject=headers.get("Subject"),
                    from_email=headers.get("From"),
                    to_email=headers.get("To"),
                    date=headers.get("Date"),
                    labels=msg.get("labelIds", []),
                )

                await storage.write_memory(
                    user_id=user_id,
                    memory_type="gmail_message",
                    memory_id=uuid4(),
                    data=message_data,
                )
                items_synced += 1

                # Build raw item for extraction
                raw_items.append({
                    "id": msg["id"],
                    "snippet": msg.get("snippet", ""),
                    "subject": headers.get("Subject"),
                    "from": headers.get("From"),
                    "to": headers.get("To"),
                    "date": headers.get("Date"),
                    "body": msg.get("snippet", ""),  # Use snippet for metadata sync
                    "source_type": "google_gmail",
                    "source_integration": "gmail",
                })

        except HttpError as e:
            # 404 Not Found: historyId not found (expired or invalid)
            if e.status_code == 404:
                # History expired, do full sync
                cursor = None
            else:
                raise

    if not cursor:
        # Full sync - get all messages via pagination
        page_token = None
        while True:
            list_kwargs: dict[str, Any] = {"userId": "me"}
            if page_token:
                list_kwargs["pageToken"] = page_token
            messages = (
                service.users()
                .messages()
                .list(**list_kwargs)
                .execute()
            )

            for msg_summary in messages.get("messages", []):
                msg = (
                    service.users()
                    .messages()
                    .get(userId="me", id=msg_summary["id"], format="metadata")
                    .execute()
                )

                headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}

                message_data = GmailMessage(
                    id=msg["id"],
                    thread_id=msg.get("threadId", ""),
                    snippet=msg.get("snippet", ""),
                    subject=headers.get("Subject"),
                    from_email=headers.get("From"),
                    to_email=headers.get("To"),
                    date=headers.get("Date"),
                    labels=msg.get("labelIds", []),
                )

                await storage.write_memory(
                    user_id=user_id,
                    memory_type="gmail_message",
                    memory_id=uuid4(),
                    data=message_data,
                )
                items_synced += 1

                # Build raw item for extraction
                raw_items.append({
                    "id": msg["id"],
                    "snippet": msg.get("snippet", ""),
                    "subject": headers.get("Subject"),
                    "from": headers.get("From"),
                    "to": headers.get("To"),
                    "date": headers.get("Date"),
                    "body": msg.get("snippet", ""),  # Use snippet for metadata sync
                    "source_type": "google_gmail",
                    "source_integration": "gmail",
                })

            page_token = messages.get("nextPageToken")
            if not page_token:
                break

    new_cursor = current_history_id
    return items_synced, new_cursor, raw_items
