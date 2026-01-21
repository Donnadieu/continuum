"""Sync tasks for data ingestion from integrations.

Handles:
- Extraction runner for post-sync entity extraction
- Periodic sync for all users
- Task registration

Google-specific sync tasks are in sync_google.py.
Extraction tasks are in sync_extraction.py.
"""

import structlog
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from backend.config import get_extractors_for_source
from backend.workers.base import BackgroundWorker, task_registry

logger = structlog.get_logger(__name__)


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


async def run_extraction(
    user_id: str,
    raw_items: list[dict[str, Any]],
    worker: BackgroundWorker | None = None,
) -> int:
    """Run extraction on raw items after sync.

    Loads extractors from the registry configuration and queues
    process_extraction tasks for each raw item. Continues processing
    remaining items if any individual item fails.

    Args:
        user_id: User UUID as string
        raw_items: List of raw item dicts from sync operations.
            Each item should have at minimum:
            - source_type: The data source type (e.g., 'google_gmail')
            - id: Unique identifier for the item
        worker: Optional BackgroundWorker instance. If not provided,
            creates a temporary worker for immediate execution.

    Returns:
        Count of successfully queued extraction tasks.
    """
    if not raw_items:
        logger.debug("No raw items to extract")
        return 0

    queued_count = 0

    for item in raw_items:
        source_type = item.get("source_type", "")
        artifact_id = item.get("id", "")

        if not source_type or not artifact_id:
            logger.warning(
                f"Skipping extraction for item with missing source_type or id: {item}"
            )
            continue

        # Check if extractors are configured for this source type
        extractors = get_extractors_for_source(source_type)
        if not extractors:
            logger.debug("No extractors configured for source_type", source_type=source_type)
            continue

        try:
            if worker:
                # Queue task via worker
                await worker.submit(
                    "sync.process_extraction",
                    user_id=user_id,
                    source_type=source_type,
                    artifact_id=artifact_id,
                    raw_data=item,
                )
                queued_count += 1
                logger.debug(
                    "Queued extraction via worker",
                    source_type=source_type,
                    artifact_id=artifact_id,
                )
            else:
                # Direct execution without worker (for testing/immediate processing)
                handler = task_registry.get("sync.process_extraction")
                if handler:
                    await handler(
                        user_id=user_id,
                        source_type=source_type,
                        artifact_id=artifact_id,
                        raw_data=item,
                    )
                    queued_count += 1
                    logger.debug(
                        "Executed extraction directly",
                        source_type=source_type,
                        artifact_id=artifact_id,
                    )
                else:
                    # In development/test environments, fail loudly for misconfiguration
                    from backend.config import get_settings
                    settings = get_settings()
                    if not settings.is_production:
                        raise AssertionError(
                            f"Task handler 'sync.process_extraction' not registered. "
                            f"Ensure register_sync_tasks() is called before running extraction. "
                            f"Skipping extraction for artifact {artifact_id}"
                        )
                    # In production, log warning and continue
                    logger.warning(
                        "process_extraction task not registered, skipping extraction",
                        artifact_id=artifact_id,
                    )
        except AssertionError:
            # Re-raise assertion errors (for dev/test environment checks)
            raise
        except Exception as e:
            logger.warning(
                "Failed to queue extraction",
                source_type=source_type,
                artifact_id=artifact_id,
                error=str(e),
            )
            # Continue with other items

    logger.info("Extraction completed", queued_count=queued_count, user_id=user_id)
    return queued_count


def _register_periodic_sync_task() -> None:
    """Register the periodic sync task for all users."""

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
            logger.info("Found users with stale sources", count=stats.users_checked)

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
                    logger.debug("Syncing user", user_id=user_id_str)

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
                    logger.error("Failed to sync user", user_id=user_id_str, error=str(e))

                    if len(stats.errors) < 100:
                        stats.errors.append(error_msg)

        # Log final statistics
        logger.info(
            "Periodic sync completed",
            checked=stats.users_checked,
            synced=stats.users_synced,
            errors=stats.users_with_errors,
            sources_synced=stats.total_sources_synced,
            sources_failed=stats.total_sources_failed,
        )

        return stats.to_dict()


def register_sync_tasks() -> None:
    """Register all sync task handlers.

    This includes:
    - Google sync tasks (gmail, calendar, contacts)
    - Extraction tasks (process_extraction)
    - Periodic sync task (all_users)
    """
    # Import and register sub-module tasks
    from backend.workers.tasks.sync_google import register_google_sync_tasks
    from backend.workers.tasks.sync_extraction import register_extraction_tasks

    register_google_sync_tasks()
    register_extraction_tasks()
    _register_periodic_sync_task()

    logger.debug("All sync tasks registered")
