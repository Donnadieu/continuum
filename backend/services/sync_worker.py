"""Background sync worker for orchestrating data synchronization.

This module provides a SyncWorker class that manages synchronization of data
from various sources (Gmail, Calendar, Contacts) for users. It coordinates
fetching data from Google APIs and storing it in canonical storage.
"""

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import Settings, get_settings
from backend.db.models.data_source import DataSource
from backend.db.session import get_session_factory
from backend.integrations.google.auth import GoogleAuthService
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger()

# Source type to Google API service mapping
SOURCE_API_MAP = {
    "google_gmail": ("gmail", "v1"),
    "google_calendar": ("calendar", "v3"),
    "google_contacts": ("people", "v1"),
}


class SyncResult:
    """Result of a sync operation."""

    def __init__(
        self,
        source_type: str,
        success: bool,
        items_synced: int = 0,
        error: Optional[str] = None,
        new_cursor: Optional[str] = None,
    ):
        self.source_type = source_type
        self.success = success
        self.items_synced = items_synced
        self.error = error
        self.new_cursor = new_cursor

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "source_type": self.source_type,
            "success": self.success,
            "items_synced": self.items_synced,
            "error": self.error,
        }


class SyncWorker:
    """Background worker for synchronizing user data from connected sources.

    The SyncWorker handles:
    - Syncing all sources for a user
    - Individual source type synchronization (gmail, calendar, contacts)
    - Continuous background sync loop
    - State management via Postgres (data_sources table)
    - Writing raw data to canonical storage
    """

    def __init__(
        self,
        settings: Optional[Settings] = None,
        storage: Optional[StorageService] = None,
    ):
        """Initialize the sync worker.

        Args:
            settings: Application settings. Uses get_settings() if not provided.
            storage: Storage service for writing data. Uses get_storage_service() if not provided.
        """
        self.settings = settings or get_settings()
        self.storage = storage or get_storage_service()
        self.auth_service = GoogleAuthService(self.settings)
        self._running = False

    async def sync_user_sources(
        self,
        user_id: UUID,
        session: AsyncSession,
        source_types: Optional[List[str]] = None,
    ) -> List[SyncResult]:
        """Sync all connected sources for a user.

        Args:
            user_id: The user's UUID.
            session: Database session.
            source_types: Optional list of specific source types to sync.
                         If None, syncs all connected sources.

        Returns:
            List of SyncResult objects for each source.
        """
        logger.info("Starting user sync", user_id=str(user_id), source_types=source_types)

        # Get user's connected data sources
        query = select(DataSource).where(DataSource.user_id == user_id)
        if source_types:
            query = query.where(DataSource.source_type.in_(source_types))

        result = await session.execute(query)
        data_sources = result.scalars().all()

        if not data_sources:
            logger.info("No data sources found for user", user_id=str(user_id))
            return []

        results = []
        for data_source in data_sources:
            sync_result = await self._sync_source(user_id, data_source, session)
            results.append(sync_result)

        logger.info(
            "Completed user sync",
            user_id=str(user_id),
            sources_synced=len(results),
            successful=[r.source_type for r in results if r.success],
            failed=[r.source_type for r in results if not r.success],
        )

        return results

    async def _sync_source(
        self,
        user_id: UUID,
        data_source: DataSource,
        session: AsyncSession,
    ) -> SyncResult:
        """Sync an individual data source.

        Args:
            user_id: The user's UUID.
            data_source: The DataSource model instance.
            session: Database session.

        Returns:
            SyncResult indicating success/failure and items synced.
        """
        source_type = data_source.source_type
        logger.info(
            "Syncing source",
            user_id=str(user_id),
            source_type=source_type,
            last_sync=data_source.last_sync_at,
        )

        # Update sync status to syncing
        await session.execute(
            update(DataSource)
            .where(DataSource.id == data_source.id)
            .values(sync_status="syncing", sync_error=None)
        )
        await session.commit()

        try:
            # Decrypt credentials
            if not data_source.credentials_encrypted:
                raise ValueError("No credentials stored for data source")

            credentials = self.auth_service.decrypt_credentials(
                data_source.credentials_encrypted
            )

            # Refresh token if needed
            if credentials.expired and credentials.refresh_token:
                from google.auth.transport.requests import Request
                credentials.refresh(Request())

            # Dispatch to appropriate sync method
            if source_type == "google_gmail":
                items_synced, new_cursor = await self._sync_gmail(
                    user_id, credentials, data_source.sync_cursor
                )
            elif source_type == "google_calendar":
                items_synced, new_cursor = await self._sync_calendar(
                    user_id, credentials, data_source.sync_cursor
                )
            elif source_type == "google_contacts":
                items_synced, new_cursor = await self._sync_contacts(
                    user_id, credentials, data_source.sync_cursor
                )
            else:
                raise ValueError(f"Unknown source type: {source_type}")

            # Update sync state on success
            await session.execute(
                update(DataSource)
                .where(DataSource.id == data_source.id)
                .values(
                    sync_status="completed",
                    last_sync_at=datetime.now(timezone.utc),
                    sync_cursor=new_cursor,
                    sync_error=None,
                )
            )
            await session.commit()

            # Log sync event to storage
            await self.storage.write_event_log(
                user_id=user_id,
                event_type="sync_completed",
                event_data={
                    "source_type": source_type,
                    "items_synced": items_synced,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

            return SyncResult(
                source_type=source_type,
                success=True,
                items_synced=items_synced,
                new_cursor=new_cursor,
            )

        except Exception as e:
            error_msg = str(e)
            logger.error(
                "Sync failed",
                user_id=str(user_id),
                source_type=source_type,
                error=error_msg,
            )

            # Update sync state on failure
            await session.execute(
                update(DataSource)
                .where(DataSource.id == data_source.id)
                .values(
                    sync_status="error",
                    sync_error=error_msg[:1000],  # Truncate long errors
                )
            )
            await session.commit()

            return SyncResult(
                source_type=source_type,
                success=False,
                error=error_msg,
            )

    async def _sync_gmail(
        self,
        user_id: UUID,
        credentials: Credentials,
        cursor: Optional[str] = None,
    ) -> tuple[int, Optional[str]]:
        """Sync Gmail messages.

        Args:
            user_id: The user's UUID.
            credentials: Google OAuth credentials.
            cursor: Optional history ID for incremental sync.

        Returns:
            Tuple of (items_synced, new_cursor).
        """
        # Build Gmail service
        service = build("gmail", "v1", credentials=credentials)

        items_synced = 0
        new_cursor = cursor

        # Get profile for historyId
        profile = service.users().getProfile(userId="me").execute()
        current_history_id = profile.get("historyId")

        if cursor:
            # Incremental sync using history API
            try:
                history = (
                    service.users()
                    .history()
                    .list(userId="me", startHistoryId=cursor, historyTypes=["messageAdded"])
                    .execute()
                )

                message_ids = []
                for record in history.get("history", []):
                    for msg in record.get("messagesAdded", []):
                        message_ids.append(msg["message"]["id"])

                # Fetch full message details
                for msg_id in message_ids[:100]:  # Limit per sync
                    msg = (
                        service.users()
                        .messages()
                        .get(userId="me", id=msg_id, format="metadata")
                        .execute()
                    )

                    # Write to canonical storage
                    from uuid import uuid4
                    from pydantic import BaseModel

                    class GmailMessage(BaseModel):
                        id: str
                        thread_id: str
                        snippet: str
                        subject: Optional[str] = None
                        from_email: Optional[str] = None
                        to_email: Optional[str] = None
                        date: Optional[str] = None
                        labels: List[str] = []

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

                    await self.storage.write_memory(
                        user_id=user_id,
                        memory_type="gmail_message",
                        memory_id=uuid4(),
                        data=message_data,
                    )
                    items_synced += 1

            except Exception as e:
                if "notFound" in str(e) or "historyId" in str(e).lower():
                    # History expired, do full sync
                    cursor = None
                else:
                    raise

        if not cursor:
            # Full sync - get recent messages
            messages = (
                service.users()
                .messages()
                .list(userId="me", maxResults=50)
                .execute()
            )

            for msg_summary in messages.get("messages", []):
                msg = (
                    service.users()
                    .messages()
                    .get(userId="me", id=msg_summary["id"], format="metadata")
                    .execute()
                )

                from uuid import uuid4
                from pydantic import BaseModel

                class GmailMessage(BaseModel):
                    id: str
                    thread_id: str
                    snippet: str
                    subject: Optional[str] = None
                    from_email: Optional[str] = None
                    to_email: Optional[str] = None
                    date: Optional[str] = None
                    labels: List[str] = []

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

                await self.storage.write_memory(
                    user_id=user_id,
                    memory_type="gmail_message",
                    memory_id=uuid4(),
                    data=message_data,
                )
                items_synced += 1

        new_cursor = current_history_id
        return items_synced, new_cursor

    async def _sync_calendar(
        self,
        user_id: UUID,
        credentials: Credentials,
        cursor: Optional[str] = None,
    ) -> tuple[int, Optional[str]]:
        """Sync Google Calendar events.

        Args:
            user_id: The user's UUID.
            credentials: Google OAuth credentials.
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
                from datetime import timedelta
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
                from uuid import uuid4
                from pydantic import BaseModel

                class CalendarEvent(BaseModel):
                    id: str
                    summary: Optional[str] = None
                    description: Optional[str] = None
                    location: Optional[str] = None
                    start: Optional[str] = None
                    end: Optional[str] = None
                    attendees: List[str] = []
                    status: str = "confirmed"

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

                await self.storage.write_memory(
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
                return await self._sync_calendar(user_id, credentials, None)
            raise

        return items_synced, new_cursor

    async def _sync_contacts(
        self,
        user_id: UUID,
        credentials: Credentials,
        cursor: Optional[str] = None,
    ) -> tuple[int, Optional[str]]:
        """Sync Google Contacts.

        Args:
            user_id: The user's UUID.
            credentials: Google OAuth credentials.
            cursor: Optional page token for pagination.

        Returns:
            Tuple of (items_synced, new_cursor).
        """
        service = build("people", "v1", credentials=credentials)

        items_synced = 0
        new_cursor = None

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
            from uuid import uuid4
            from pydantic import BaseModel

            class Contact(BaseModel):
                resource_name: str
                display_name: Optional[str] = None
                emails: List[str] = []
                phones: List[str] = []
                organization: Optional[str] = None
                title: Optional[str] = None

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

            await self.storage.write_memory(
                user_id=user_id,
                memory_type="contact",
                memory_id=uuid4(),
                data=contact_data,
            )
            items_synced += 1

        new_cursor = results.get("nextPageToken")
        return items_synced, new_cursor

    async def run_continuous(
        self,
        interval_seconds: int = 300,
        max_users_per_cycle: int = 10,
    ) -> None:
        """Run continuous background sync loop.

        This method runs indefinitely, periodically syncing data for users
        whose sources need updating.

        Args:
            interval_seconds: Seconds between sync cycles. Default 5 minutes.
            max_users_per_cycle: Maximum users to sync per cycle.
        """
        logger.info(
            "Starting continuous sync",
            interval_seconds=interval_seconds,
            max_users_per_cycle=max_users_per_cycle,
        )

        self._running = True

        while self._running:
            try:
                await self._run_sync_cycle(max_users_per_cycle)
            except Exception as e:
                logger.error("Sync cycle failed", error=str(e))

            # Wait for next cycle
            await asyncio.sleep(interval_seconds)

    async def _run_sync_cycle(self, max_users: int) -> None:
        """Run a single sync cycle.

        Args:
            max_users: Maximum number of users to sync.
        """
        logger.debug("Starting sync cycle")

        session_factory = get_session_factory()
        async with session_factory() as session:
            # Find data sources that need syncing
            # Priority: never synced > error > oldest last_sync
            from datetime import timedelta

            stale_threshold = datetime.now(timezone.utc) - timedelta(hours=1)

            query = (
                select(DataSource)
                .where(
                    (DataSource.last_sync_at.is_(None))
                    | (DataSource.sync_status == "error")
                    | (DataSource.last_sync_at < stale_threshold)
                )
                .order_by(
                    DataSource.last_sync_at.is_(None).desc(),
                    DataSource.last_sync_at.asc(),
                )
                .limit(max_users * 3)  # Account for multiple sources per user
            )

            result = await session.execute(query)
            sources_to_sync = result.scalars().all()

            # Group by user and sync
            users_synced = set()
            for source in sources_to_sync:
                if len(users_synced) >= max_users:
                    break

                if source.user_id not in users_synced:
                    await self.sync_user_sources(source.user_id, session)
                    users_synced.add(source.user_id)

            logger.debug(
                "Sync cycle complete",
                users_synced=len(users_synced),
            )

    def stop(self) -> None:
        """Stop the continuous sync loop."""
        logger.info("Stopping continuous sync")
        self._running = False


def get_sync_worker() -> SyncWorker:
    """Factory function to create a SyncWorker instance."""
    return SyncWorker()
