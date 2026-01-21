"""Gmail sync service for fetching and storing emails.

This module provides a service for synchronizing Gmail messages to canonical
JSON storage. Messages are stored in JSON-LD format with provenance tracking,
and EvidenceRecords are created via MemoryService for indexing in Neo4j.
"""

import base64
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from uuid import UUID

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from backend.integrations.google.raw_item import build_email_raw_item
from backend.memory.schemas.base import SCHEMA_CONTEXT, create_urn
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.service import MemoryService, get_memory_service
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger()

# Default batch size for message fetching
DEFAULT_BATCH_SIZE = 100


class GmailSyncError(Exception):
    """Exception raised for Gmail sync failures."""

    def __init__(self, message: str, operation: str, details: dict | None = None):
        self.message = message
        self.operation = operation
        self.details = details or {}
        super().__init__(f"Gmail sync {operation} failed: {message}")


class GmailSyncService:
    """Service for synchronizing Gmail messages to canonical storage.

    Fetches emails from Gmail API and stores them as JSON-LD formatted
    files in the user's canonical storage path. Creates EvidenceRecords
    via MemoryService for indexing in Neo4j.

    Storage path: users/{user_id}/raw/email/{message_id}.json
    """

    def __init__(
        self,
        credentials: Credentials,
        user_id: UUID,
        storage: StorageService | None = None,
        memory_service: MemoryService | None = None,
    ):
        """Initialize the Gmail sync service.

        Args:
            credentials: Google OAuth credentials for Gmail API access.
            user_id: The user's UUID for data isolation.
            storage: Optional storage service instance. If not provided,
                     uses the default configured storage service.
            memory_service: Optional MemoryService for creating EvidenceRecords.
                           If not provided, creates default instance.
        """
        self._credentials = credentials
        self._user_id = user_id
        self._storage = storage or get_storage_service()
        self._memory_service = memory_service or get_memory_service(storage=self._storage)
        self._service = build("gmail", "v1", credentials=credentials)

    async def sync_messages(
        self,
        max_results: int = DEFAULT_BATCH_SIZE,
        query: str | None = None,
        label_ids: list[str] | None = None,
    ) -> tuple[list[str], list[dict[str, Any]]]:
        """Fetch and store Gmail messages.

        Retrieves messages from Gmail API and stores each as a JSON file
        in canonical storage.

        Args:
            max_results: Maximum number of messages to fetch.
            query: Optional Gmail search query (e.g., "from:example@gmail.com").
            label_ids: Optional list of label IDs to filter by (e.g., ["INBOX"]).

        Returns:
            Tuple of (stored_paths, raw_items):
                - stored_paths: List of storage paths where messages were written.
                - raw_items: List of raw item dicts for extraction processing,
                  each containing id, snippet, subject, from, to, date, body,
                  source_type, and source_integration.

        Raises:
            GmailSyncError: If the sync operation fails.
        """
        try:
            # Build the list request
            request_params: dict[str, Any] = {
                "userId": "me",
                "maxResults": max_results,
            }
            if query:
                request_params["q"] = query
            if label_ids:
                request_params["labelIds"] = label_ids

            # Fetch message list
            response = self._service.users().messages().list(**request_params).execute()
            messages = response.get("messages", [])

            logger.info(
                "Fetched message list from Gmail",
                user_id=str(self._user_id),
                message_count=len(messages),
            )

            # Fetch and store each message
            stored_paths: list[str] = []
            raw_items: list[dict[str, Any]] = []
            for msg_ref in messages:
                message_id = msg_ref["id"]
                try:
                    path, raw_item = await self._store_message(message_id)
                    stored_paths.append(path)
                    if raw_item:
                        raw_items.append(raw_item)
                except Exception as e:
                    logger.warning(
                        "Failed to store message",
                        message_id=message_id,
                        error=str(e),
                    )
                    continue

            logger.info(
                "Gmail sync completed",
                user_id=str(self._user_id),
                stored_count=len(stored_paths),
            )

            return stored_paths, raw_items

        except HttpError as e:
            raise GmailSyncError(
                message=str(e),
                operation="sync_messages",
                details={"status_code": e.resp.status if e.resp else None},
            ) from e
        except Exception as e:
            raise GmailSyncError(
                message=str(e),
                operation="sync_messages",
            ) from e

    async def _store_message(self, message_id: str) -> tuple[str, dict[str, Any]]:
        """Fetch a single message, store it as JSON, and create EvidenceRecord.

        Args:
            message_id: The Gmail message ID.

        Returns:
            Tuple of (storage_path, raw_item):
                - storage_path: The storage path where the message was written.
                - raw_item: Dict with extraction-ready fields (id, snippet, subject,
                  from, to, date, body, source_type, source_integration).

        Raises:
            GmailSyncError: If fetching or storing fails.
        """
        try:
            # Fetch full message
            message = (
                self._service.users()
                .messages()
                .get(userId="me", id=message_id, format="full")
                .execute()
            )

            # Extract headers
            headers = {
                h["name"].lower(): h["value"]
                for h in message.get("payload", {}).get("headers", [])
            }

            # Extract body text
            body_text = self._extract_body(message.get("payload", {}))

            # Build JSON-LD record for raw storage
            record = {
                "@context": SCHEMA_CONTEXT,
                "@type": "EmailMessage",
                "@id": create_urn("email", self._user_id, message_id),
                "messageId": message_id,
                "threadId": message.get("threadId"),
                "labelIds": message.get("labelIds", []),
                "snippet": message.get("snippet", ""),
                "historyId": message.get("historyId"),
                "internalDate": message.get("internalDate"),
                "sizeEstimate": message.get("sizeEstimate"),
                "from": headers.get("from"),
                "to": headers.get("to"),
                "cc": headers.get("cc"),
                "bcc": headers.get("bcc"),
                "subject": headers.get("subject"),
                "date": headers.get("date"),
                "replyTo": headers.get("reply-to"),
                "messageIdHeader": headers.get("message-id"),
                "inReplyTo": headers.get("in-reply-to"),
                "references": headers.get("references"),
                "body": body_text,
                "user_id": str(self._user_id),
                "synced_at": datetime.now(UTC).isoformat() + "Z",
            }

            # Write to storage using write_raw_data
            path = await self._storage.write_raw_data(
                user_id=self._user_id,
                data_type="email",
                data_id=message_id,
                data=record,
            )

            # Parse email date for occurred_at
            occurred_at = self._parse_email_date(headers.get("date"))

            # Build extracted text for search (subject + body snippet)
            subject = headers.get("subject", "")
            extracted_text = f"{subject}\n\n{body_text[:2000]}" if body_text else subject

            # Create EvidenceRecord via MemoryService (indexes in Neo4j if available)
            evidence = EvidenceRecord.create(
                user_id=str(self._user_id),
                source_type="email",
                source_integration="gmail",
                source_id=message_id,
                extracted_text=extracted_text or None,
                occurred_at=occurred_at,
                raw_data_ref=path,
                metadata={
                    "from": headers.get("from"),
                    "to": headers.get("to"),
                    "cc": headers.get("cc"),
                    "subject": subject,
                    "thread_id": message.get("threadId"),
                    "label_ids": message.get("labelIds", []),
                },
            )

            await self._memory_service.save_evidence(self._user_id, evidence)

            logger.debug(
                "Stored email message and created evidence",
                message_id=message_id,
                path=path,
                evidence_id=evidence.id,
            )

            # Build raw item for extraction processing using helper
            raw_item = build_email_raw_item(
                message_id=message_id,
                snippet=message.get("snippet", ""),
                subject=headers.get("subject"),
                from_address=headers.get("from"),
                to_address=headers.get("to"),
                date=headers.get("date"),
                body=body_text,
            )

            return path, raw_item

        except HttpError as e:
            raise GmailSyncError(
                message=str(e),
                operation="_store_message",
                details={"message_id": message_id},
            ) from e

    def _parse_email_date(self, date_str: str | None) -> datetime | None:
        """Parse email date header to datetime.

        Args:
            date_str: Date string from email header.

        Returns:
            Parsed datetime or None if parsing fails.
        """
        if not date_str:
            return None
        try:
            return parsedate_to_datetime(date_str)
        except (ValueError, TypeError) as e:
            logger.debug(
                "Failed to parse email date",
                date_str=date_str,
                error=str(e),
            )
            return None

    def _extract_body(self, payload: dict) -> str:
        """Extract text body from email payload.

        Handles both simple and multipart messages, extracting plain text
        content where available.

        Args:
            payload: The Gmail message payload object.

        Returns:
            The extracted text body, or empty string if not found.
        """
        # Check for simple body
        body = payload.get("body", {})
        if body.get("data"):
            return self._decode_body(body["data"])

        # Check for multipart content
        parts = payload.get("parts", [])
        text_parts: list[str] = []

        for part in parts:
            mime_type = part.get("mimeType", "")

            # Prefer plain text
            if mime_type == "text/plain":
                part_body = part.get("body", {})
                if part_body.get("data"):
                    text_parts.append(self._decode_body(part_body["data"]))

            # Recursively check nested parts
            elif mime_type.startswith("multipart/"):
                nested_text = self._extract_body(part)
                if nested_text:
                    text_parts.append(nested_text)

        # If no plain text found, try HTML
        if not text_parts:
            for part in parts:
                if part.get("mimeType") == "text/html":
                    part_body = part.get("body", {})
                    if part_body.get("data"):
                        # Store HTML as-is for now; can be converted later
                        text_parts.append(self._decode_body(part_body["data"]))

        return "\n".join(text_parts)

    def _decode_body(self, data: str) -> str:
        """Decode base64url-encoded body data.

        Args:
            data: Base64url-encoded string.

        Returns:
            Decoded UTF-8 string.
        """
        try:
            # Gmail uses base64url encoding
            decoded = base64.urlsafe_b64decode(data + "==")
            return decoded.decode("utf-8", errors="replace")
        except (ValueError, UnicodeDecodeError, TypeError) as e:
            logger.debug(
                "Failed to decode email body data",
                error=str(e),
            )
            return ""

    def get_sync_token(self) -> str | None:
        """Get the current history ID for incremental sync.

        The history ID can be used to fetch only new messages since
        the last sync operation.

        Returns:
            The current history ID as a string, or None if unavailable.

        Raises:
            GmailSyncError: If the API call fails.
        """
        try:
            profile = self._service.users().getProfile(userId="me").execute()
            return profile.get("historyId")
        except HttpError as e:
            raise GmailSyncError(
                message=str(e),
                operation="get_sync_token",
            ) from e

    async def sync_incremental(
        self,
        start_history_id: str,
        label_ids: list[str] | None = None,
    ) -> tuple[list[str], list[dict[str, Any]]]:
        """Sync new messages since the given history ID.

        Uses Gmail's history API to fetch only new messages added since
        the specified history ID, making subsequent syncs more efficient.

        Args:
            start_history_id: The history ID from a previous sync.
            label_ids: Optional list of label IDs to filter by.

        Returns:
            Tuple of (stored_paths, raw_items):
                - stored_paths: List of storage paths where new messages were written.
                - raw_items: List of raw item dicts for extraction processing.

        Raises:
            GmailSyncError: If the sync operation fails.
        """
        try:
            # Build the history list request
            request_params: dict[str, Any] = {
                "userId": "me",
                "startHistoryId": start_history_id,
                "historyTypes": ["messageAdded"],
            }
            if label_ids:
                request_params["labelIds"] = label_ids

            # Fetch history
            response = self._service.users().history().list(**request_params).execute()
            history_records = response.get("history", [])

            logger.info(
                "Fetched history from Gmail",
                user_id=str(self._user_id),
                history_count=len(history_records),
            )

            # Extract new message IDs
            new_message_ids: set[str] = set()
            for record in history_records:
                for added in record.get("messagesAdded", []):
                    message = added.get("message", {})
                    if message.get("id"):
                        new_message_ids.add(message["id"])

            # Fetch and store each new message
            stored_paths: list[str] = []
            raw_items: list[dict[str, Any]] = []
            for message_id in new_message_ids:
                try:
                    path, raw_item = await self._store_message(message_id)
                    stored_paths.append(path)
                    if raw_item:
                        raw_items.append(raw_item)
                except Exception as e:
                    logger.warning(
                        "Failed to store message in incremental sync",
                        message_id=message_id,
                        error=str(e),
                    )
                    continue

            logger.info(
                "Incremental Gmail sync completed",
                user_id=str(self._user_id),
                new_messages=len(new_message_ids),
                stored_count=len(stored_paths),
            )

            return stored_paths, raw_items

        except HttpError as e:
            # History ID might be too old (expunged)
            if e.resp and e.resp.status == 404:
                logger.warning(
                    "History ID expired, falling back to full sync",
                    start_history_id=start_history_id,
                )
                return await self.sync_messages()

            raise GmailSyncError(
                message=str(e),
                operation="sync_incremental",
                details={"start_history_id": start_history_id},
            ) from e
        except Exception as e:
            raise GmailSyncError(
                message=str(e),
                operation="sync_incremental",
            ) from e


def get_gmail_sync_service(
    credentials: Credentials,
    user_id: UUID,
    storage: StorageService | None = None,
    memory_service: MemoryService | None = None,
) -> GmailSyncService:
    """Factory function to create a GmailSyncService.

    Args:
        credentials: Google OAuth credentials for Gmail API access.
        user_id: The user's UUID for data isolation.
        storage: Optional storage service instance.
        memory_service: Optional MemoryService for creating EvidenceRecords.

    Returns:
        A configured GmailSyncService instance.
    """
    return GmailSyncService(credentials, user_id, storage, memory_service)
