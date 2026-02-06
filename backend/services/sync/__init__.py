"""Background sync worker for orchestrating data synchronization.

This module provides a SyncWorker class that manages synchronization of data
from various sources (Gmail, Calendar, Contacts) for users. It coordinates
fetching data from Google APIs and storing it in canonical storage.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

import structlog
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from googleapiclient.errors import HttpError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import Settings, get_settings
from backend.core.enums import DataSourceType, ExtractionStatus, SyncStatus
from backend.core.exceptions import OAuthReauthRequired
from backend.db.models.data_source import DataSource
from backend.db.session import get_session_factory
from backend.integrations.google.auth import GoogleAuthService
from backend.storage.interface import StorageService, get_storage_service

from .models import SyncResult
from .gmail_sync import sync_gmail
from .calendar_sync import sync_calendar
from .contacts_sync import sync_contacts
from backend.workers.tasks.sync import run_extraction

logger = structlog.get_logger()


async def _run_extraction_background(
    user_id: str,
    source_type: str,
    data_source_id: UUID,
    raw_items: List[dict],
    task_id: str,
) -> None:
    """Run extraction as a completely independent background task.

    This function runs in the background without blocking sync operations.
    It updates extraction_status in the database to track progress.
    Any errors are logged but do not affect the sync status.

    Args:
        user_id: The user's UUID as string.
        source_type: The type of source that was synced.
        data_source_id: The data source UUID for status tracking.
        raw_items: List of raw data items to extract entities from.
        task_id: The unique task identifier for recovery tracking.
    """
    session_factory = get_session_factory()

    try:
        # Update status to extracting (task_id was already set before task creation)
        async with session_factory() as session:
            await session.execute(
                update(DataSource)
                .where(DataSource.id == data_source_id)
                .values(
                    extraction_status=ExtractionStatus.EXTRACTING.value,
                    extraction_error=None,
                )
            )
            await session.commit()

        logger.info(
            "Starting background extraction",
            user_id=user_id,
            source_type=source_type,
            items_count=len(raw_items),
        )

        extraction_count = await run_extraction(
            user_id=user_id,
            raw_items=raw_items,
        )

        # Update status to completed with count and clear task_id
        async with session_factory() as session:
            await session.execute(
                update(DataSource)
                .where(DataSource.id == data_source_id)
                .values(
                    extraction_status=ExtractionStatus.COMPLETED.value,
                    last_extraction_at=datetime.now(timezone.utc),
                    items_extracted=extraction_count,
                    extraction_error=None,
                    extraction_task_id=None,  # Clear task ID on completion
                )
            )
            await session.commit()

        logger.info(
            "Background extraction completed",
            user_id=user_id,
            source_type=source_type,
            extraction_count=extraction_count,
        )
    except Exception as e:
        # Update status to error and clear task_id
        error_msg = (str(e) or repr(e) or type(e).__name__)[:1000]
        try:
            async with session_factory() as session:
                await session.execute(
                    update(DataSource)
                    .where(DataSource.id == data_source_id)
                    .values(
                        extraction_status=ExtractionStatus.ERROR.value,
                        extraction_error=error_msg,
                        extraction_task_id=None,  # Clear task ID on error
                    )
                )
                await session.commit()
        except Exception as db_err:
            logger.error("Failed to update extraction error status", error=str(db_err))

        # Log error but don't propagate - this is fire-and-forget
        logger.error(
            "Background extraction failed",
            user_id=user_id,
            source_type=source_type,
            error=error_msg,
            exc_info=True,
        )

# Source type to Google API service mapping
SOURCE_API_MAP = {
    DataSourceType.GOOGLE_GMAIL: ("gmail", "v1"),
    DataSourceType.GOOGLE_CALENDAR: ("calendar", "v3"),
    DataSourceType.GOOGLE_CONTACTS: ("people", "v1"),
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

        # Check if sync is already in progress to prevent concurrent syncs
        if data_source.sync_status == SyncStatus.SYNCING.value:
            logger.warning(
                "Sync already in progress, skipping",
                user_id=str(user_id),
                source_type=source_type,
            )
            return SyncResult(
                source_type=source_type,
                success=False,
                error="Sync already in progress for this data source",
            )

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
            .values(sync_status=SyncStatus.SYNCING.value, sync_error=None)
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
                try:
                    credentials.refresh(Request())
                except RefreshError as e:
                    # Token refresh failed - user needs to re-authenticate
                    raise OAuthReauthRequired(
                        source_type=source_type,
                        reason=f"Token refresh failed: {e}",
                    ) from e

            # Dispatch to appropriate sync method
            # Wrap in try/except to catch 401 errors from Google APIs
            # Use batch processing to process items per-page and avoid memory accumulation
            total_raw_items = 0
            extraction_items: List[dict] = []

            def collect_page_items(page_items: List[dict]) -> None:
                """Callback to collect raw items from each page for extraction.

                This enables batch processing mode where items are collected
                per-page for extraction. Items are processed immediately after
                each page to avoid memory accumulation in the sync function.
                """
                nonlocal total_raw_items
                page_size = len(page_items)
                total_raw_items += page_size
                # Collect items for extraction - we still need them for the
                # extraction pipeline, but they're collected here in the worker
                # rather than accumulated in the sync function itself
                extraction_items.extend(list(page_items))
                logger.info(
                    "Collected page items for extraction",
                    user_id=str(user_id),
                    source_type=source_type,
                    page_size=page_size,
                    total_so_far=total_raw_items,
                )

            raw_items: List[dict] = []
            try:
                if source_type == DataSourceType.GOOGLE_GMAIL.value:
                    items_synced, new_cursor, gmail_items = await sync_gmail(
                        user_id, credentials, self.storage, data_source.sync_cursor
                    )
                    # Gmail sync doesn't support batch processing yet, use returned items
                    raw_items = gmail_items
                    total_raw_items = len(gmail_items)
                elif source_type == DataSourceType.GOOGLE_CALENDAR.value:
                    items_synced, new_cursor, _ = await sync_calendar(
                        user_id, credentials, self.storage, data_source.sync_cursor,
                        on_page_processed=collect_page_items,
                    )
                    # Use collected items for extraction
                    raw_items = extraction_items
                elif source_type == DataSourceType.GOOGLE_CONTACTS.value:
                    items_synced, new_cursor, _ = await sync_contacts(
                        user_id, credentials, self.storage, data_source.sync_cursor,
                        on_page_processed=collect_page_items,
                    )
                    # Use collected items for extraction
                    raw_items = extraction_items
                else:
                    raise ValueError(f"Unknown source type: {source_type}")
            except HttpError as e:
                # Check if it's a 401 Unauthorized error
                if e.resp.status == 401:
                    raise OAuthReauthRequired(
                        source_type=source_type,
                        reason=f"Google API returned 401: {e}",
                    ) from e
                # Re-raise other HTTP errors
                raise

            # Log sync completion with item counts for diagnostics
            logger.info(
                "Sync collection completed",
                user_id=str(user_id),
                source_type=source_type,
                raw_items_count=len(raw_items),
                extraction_items_count=len(extraction_items),
            )

            # Update sync state on success
            await session.execute(
                update(DataSource)
                .where(DataSource.id == data_source.id)
                .values(
                    sync_status=SyncStatus.COMPLETED.value,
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

            # Schedule extraction as a truly separate background task (fire-and-forget)
            # This does NOT block sync - extraction runs independently
            if raw_items:
                # Generate task ID and store it BEFORE creating the task
                # This allows detection of orphaned tasks after server restart
                task_id = f"extraction-{user_id}-{source_type}-{datetime.now(timezone.utc).timestamp()}"

                # Store task ID in database before creating task
                await session.execute(
                    update(DataSource)
                    .where(DataSource.id == data_source.id)
                    .values(extraction_task_id=task_id)
                )
                await session.commit()

                asyncio.create_task(
                    _run_extraction_background(
                        user_id=str(user_id),
                        source_type=source_type,
                        data_source_id=data_source.id,
                        raw_items=raw_items,
                        task_id=task_id,
                    ),
                    name=task_id,
                )
                logger.info(
                    "Scheduled background extraction",
                    user_id=str(user_id),
                    source_type=source_type,
                    items_count=len(raw_items),
                    task_id=task_id,
                )

            return SyncResult(
                source_type=source_type,
                success=True,
                items_synced=items_synced,
                new_cursor=new_cursor,
            )

        except OAuthReauthRequired as e:
            # OAuth errors are not retryable - user must re-authenticate
            logger.warning(
                "OAuth re-authentication required",
                user_id=str(user_id),
                source_type=source_type,
                reason=e.reason,
            )

            # Update sync state to needs_reauth (not error - this is expected)
            await session.execute(
                update(DataSource)
                .where(DataSource.id == data_source.id)
                .values(
                    sync_status=SyncStatus.NEEDS_REAUTH.value,
                    sync_error=e.reason[:1000],
                )
            )
            await session.commit()

            return SyncResult(
                source_type=source_type,
                success=False,
                error=f"Re-authentication required: {e.reason}",
            )

        except Exception as e:
            error_msg = (str(e) or repr(e) or type(e).__name__)[:1000]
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
                    sync_status=SyncStatus.ERROR.value,
                    sync_error=error_msg,
                )
            )
            await session.commit()

            return SyncResult(
                source_type=source_type,
                success=False,
                error=error_msg,
            )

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
            stale_threshold = datetime.now(timezone.utc) - timedelta(hours=1)

            query = (
                select(DataSource)
                .where(
                    (DataSource.last_sync_at.is_(None))
                    | (DataSource.sync_status == SyncStatus.ERROR.value)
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


# Export for backward compatibility
__all__ = ["SyncWorker", "SyncResult", "get_sync_worker"]
