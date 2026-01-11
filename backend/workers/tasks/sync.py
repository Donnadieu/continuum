"""Sync tasks for data ingestion from integrations.

Handles:
- Background sync for Google data (Gmail, Calendar, Contacts)
- Incremental sync updates
- Sync status tracking
- Periodic sync for all users
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from backend.workers.base import task_registry

logger = logging.getLogger(__name__)


@dataclass
class PeriodicSyncStats:
    """Statistics from a periodic sync run."""

    users_checked: int = 0
    users_synced: int = 0
    users_with_errors: int = 0
    total_sources_synced: int = 0
    total_sources_failed: int = 0
    errors: list[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "users_checked": self.users_checked,
            "users_synced": self.users_synced,
            "users_with_errors": self.users_with_errors,
            "total_sources_synced": self.total_sources_synced,
            "total_sources_failed": self.total_sources_failed,
            "errors": self.errors,
        }


def register_sync_tasks() -> None:
    """Register sync task handlers."""

    @task_registry.register("sync.google_full")
    async def sync_google_full(user_id: str, source_id: str) -> dict:
        """Run full sync for a Google data source.

        Args:
            user_id: User UUID
            source_id: Data source UUID

        Returns:
            Sync result with counts
        """
        from backend.db.session import async_session_maker
        from backend.integrations.google.service import GoogleIntegrationService

        async with async_session_maker() as session:
            service = GoogleIntegrationService(session)

            result = await service.sync_all(
                user_id=UUID(user_id),
                source_id=UUID(source_id),
            )

            await session.commit()
            logger.info(f"Full Google sync completed for user {user_id}: {result}")
            return result

    @task_registry.register("sync.google_incremental")
    async def sync_google_incremental(user_id: str, source_id: str) -> dict:
        """Run incremental sync for a Google data source.

        Args:
            user_id: User UUID
            source_id: Data source UUID

        Returns:
            Sync result with counts
        """
        from backend.db.session import async_session_maker
        from backend.integrations.google.service import GoogleIntegrationService

        async with async_session_maker() as session:
            service = GoogleIntegrationService(session)

            result = await service.sync_incremental(
                user_id=UUID(user_id),
                source_id=UUID(source_id),
            )

            await session.commit()
            logger.info(f"Incremental Google sync completed for user {user_id}: {result}")
            return result

    @task_registry.register("sync.gmail")
    async def sync_gmail(
        user_id: str,
        source_id: str,
        max_results: int = 100,
    ) -> dict:
        """Sync Gmail messages.

        Args:
            user_id: User UUID
            source_id: Data source UUID
            max_results: Maximum messages to fetch

        Returns:
            Sync result with counts
        """
        from backend.db.session import async_session_maker
        from backend.integrations.google.service import GoogleIntegrationService

        async with async_session_maker() as session:
            service = GoogleIntegrationService(session)

            result = await service.sync_gmail(
                user_id=UUID(user_id),
                source_id=UUID(source_id),
                max_results=max_results,
            )

            await session.commit()
            logger.info(f"Gmail sync completed for user {user_id}: {result}")
            return result

    @task_registry.register("sync.calendar")
    async def sync_calendar(
        user_id: str,
        source_id: str,
        days_back: int = 30,
        days_forward: int = 90,
    ) -> dict:
        """Sync Google Calendar events.

        Args:
            user_id: User UUID
            source_id: Data source UUID
            days_back: Days to look back
            days_forward: Days to look forward

        Returns:
            Sync result with counts
        """
        from backend.db.session import async_session_maker
        from backend.integrations.google.service import GoogleIntegrationService

        async with async_session_maker() as session:
            service = GoogleIntegrationService(session)

            result = await service.sync_calendar(
                user_id=UUID(user_id),
                source_id=UUID(source_id),
                days_back=days_back,
                days_forward=days_forward,
            )

            await session.commit()
            logger.info(f"Calendar sync completed for user {user_id}: {result}")
            return result

    @task_registry.register("sync.contacts")
    async def sync_contacts(user_id: str, source_id: str) -> dict:
        """Sync Google Contacts.

        Args:
            user_id: User UUID
            source_id: Data source UUID

        Returns:
            Sync result with counts
        """
        from backend.db.session import async_session_maker
        from backend.integrations.google.service import GoogleIntegrationService

        async with async_session_maker() as session:
            service = GoogleIntegrationService(session)

            result = await service.sync_contacts(
                user_id=UUID(user_id),
                source_id=UUID(source_id),
            )

            await session.commit()
            logger.info(f"Contacts sync completed for user {user_id}: {result}")
            return result

    @task_registry.register("sync.process_extraction")
    async def process_extraction(
        user_id: str,
        source_type: str,
        artifact_id: str,
        raw_data: dict | None = None,
    ) -> dict:
        """Process extraction for a raw artifact.

        Runs person and relationship extraction on raw artifacts using
        MemoryService for unified storage operations. MemoryService handles
        both Storage writes and Neo4j indexing automatically.

        Args:
            user_id: User UUID
            source_type: Type of source data (email, calendar, document, etc.)
            artifact_id: Artifact UUID
            raw_data: Optional raw artifact data. If provided, extraction runs
                on this data directly. If not provided, returns status pending.

        Returns:
            Extraction result with counts for persons and relationships extracted
        """
        from backend.extractors.person import PersonExtractor
        from backend.extractors.relationship import RelationshipExtractor
        from backend.memory.service import get_memory_service
        from backend.storage.interface import get_storage_service

        logger.info(f"Processing extraction for {source_type}/{artifact_id}")

        result: dict = {
            "status": "completed",
            "artifact_id": artifact_id,
            "source_type": source_type,
            "persons_extracted": 0,
            "relationships_extracted": 0,
            "errors": [],
        }

        # If no raw_data provided, return pending status
        if not raw_data:
            result["status"] = "pending"
            logger.info(
                f"No raw_data provided for extraction {artifact_id}, "
                "extraction will be processed when data is available"
            )
            return result

        # Initialize services
        storage = get_storage_service()
        memory_service = get_memory_service(storage=storage)

        # Initialize extractors with MemoryService injection
        person_extractor = PersonExtractor(
            storage=storage,
            memory_service=memory_service,
        )
        relationship_extractor = RelationshipExtractor(
            storage=storage,
            memory_service=memory_service,
        )

        try:
            # Extract persons
            person_results = await person_extractor.extract_and_store(
                user_id=user_id,
                raw_data=raw_data,
                source_id=artifact_id,
            )
            result["persons_extracted"] = len(person_results)
            logger.info(
                f"Extracted {len(person_results)} PersonRecords from artifact "
                f"{artifact_id} to Storage via MemoryService"
            )

            # Extract relationships from the same content
            content = raw_data.get("body") or raw_data.get("content") or ""
            if content:
                rel_result = await relationship_extractor.process_for_user(
                    user_id=user_id,
                    content=content,
                    source_type=source_type,
                    source_integration=raw_data.get("source_integration", source_type),
                    source_artifact_id=artifact_id,
                )
                result["relationships_extracted"] = rel_result.get("created_count", 0)
                rel_errors = rel_result.get("errors", [])
                if rel_errors:
                    result["errors"].extend(rel_errors)
                logger.info(
                    f"Extracted {result['relationships_extracted']} RelationshipRecords "
                    f"from artifact {artifact_id} to Storage via MemoryService"
                )

            logger.info(
                f"Extraction complete for {source_type}/{artifact_id}: "
                f"persons={result['persons_extracted']}, "
                f"relationships={result['relationships_extracted']}"
            )

        except Exception as e:
            result["status"] = "failed"
            result["errors"].append(str(e))
            logger.error(f"Extraction failed for {artifact_id}: {e}")

        return result

    @task_registry.register("sync.all_users")
    async def sync_all_users(stale_hours: int = 24) -> dict:
        """Sync all users with stale data sources.

        This task is designed to run periodically (e.g., every 24 hours) to
        ensure all users' data is kept up-to-date. It queries for users with
        stale sources (last_sync > stale_hours or null) and triggers sync
        for each user's sources.

        Errors for one user don't prevent syncing other users. All errors
        are collected and logged at the end.

        Args:
            stale_hours: Consider sources stale if last_sync > this many hours.
                        Default is 24 hours.

        Returns:
            Dictionary with sync statistics including:
            - users_checked: Total users with data sources checked
            - users_synced: Users that were synced successfully
            - users_with_errors: Users that had at least one sync error
            - total_sources_synced: Total sources synced across all users
            - total_sources_failed: Total sources that failed to sync
            - errors: List of error messages (truncated to 100)
        """
        from sqlalchemy import distinct, or_, select

        from backend.core.enums import SyncStatus
        from backend.db.models.data_source import DataSource
        from backend.db.session import async_session_maker
        from backend.services.sync import get_sync_worker

        stats = PeriodicSyncStats()
        stale_threshold = datetime.now(UTC) - timedelta(hours=stale_hours)

        logger.info(
            f"Starting periodic sync for all users: stale_hours={stale_hours}, "
            f"threshold={stale_threshold.isoformat()}"
        )

        async with async_session_maker() as session:
            # Find distinct users with stale or never-synced sources
            # A source is stale if:
            # 1. last_sync_at is NULL (never synced)
            # 2. last_sync_at is older than stale_threshold
            # We exclude sources currently syncing to avoid conflicts
            stale_users_query = (
                select(distinct(DataSource.user_id))
                .where(
                    or_(
                        DataSource.last_sync_at.is_(None),
                        DataSource.last_sync_at < stale_threshold,
                    )
                )
                .where(DataSource.sync_status != SyncStatus.SYNCING.value)
            )

            result = await session.execute(stale_users_query)
            stale_user_ids = [row[0] for row in result.fetchall()]

            stats.users_checked = len(stale_user_ids)
            logger.info(f"Found {stats.users_checked} users with stale sources")

            if not stale_user_ids:
                logger.info("No users need syncing")
                return stats.to_dict()

            # Get the sync worker
            sync_worker = get_sync_worker()

            # Sync each user's sources
            for user_id in stale_user_ids:
                user_id_str = str(user_id)
                user_had_error = False

                try:
                    logger.debug(f"Syncing user {user_id_str}")

                    # Sync user's sources
                    sync_results = await sync_worker.sync_user_sources(
                        user_id=user_id,
                        session=session,
                    )

                    # Count successful and failed sources
                    for result in sync_results:
                        if result.success:
                            stats.total_sources_synced += 1
                        else:
                            stats.total_sources_failed += 1
                            user_had_error = True
                            if len(stats.errors) < 100:  # Limit error list size
                                stats.errors.append(
                                    f"User {user_id_str} - {result.source_type}: {result.error}"
                                )

                    if user_had_error:
                        stats.users_with_errors += 1
                    else:
                        stats.users_synced += 1

                except Exception as e:
                    # Catch all errors for individual users to prevent affecting others
                    stats.users_with_errors += 1
                    error_msg = f"User {user_id_str}: {str(e)}"
                    logger.error(f"Failed to sync user {user_id_str}: {e}")

                    if len(stats.errors) < 100:
                        stats.errors.append(error_msg)

        # Log final statistics
        logger.info(
            f"Periodic sync completed: checked={stats.users_checked}, "
            f"synced={stats.users_synced}, errors={stats.users_with_errors}, "
            f"sources_synced={stats.total_sources_synced}, "
            f"sources_failed={stats.total_sources_failed}"
        )

        return stats.to_dict()

    logger.debug("Sync tasks registered")
