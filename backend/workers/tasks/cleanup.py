"""Cleanup tasks for maintenance operations.

Handles:
- Expiring old prompts
- Cleaning up stale sessions
- Purging old event logs
- Retrying failed extractions
"""

import asyncio
import structlog
from collections import defaultdict
from typing import Optional
from uuid import UUID

from backend.workers.base import task_registry

logger = structlog.get_logger(__name__)

# Maximum number of retry attempts for failed extractions
MAX_EXTRACTION_RETRIES = 3


async def reset_failed_extractions(
    max_retries: int = MAX_EXTRACTION_RETRIES,
    trigger_sync: bool = True,
    log_prefix: str = "extraction_retry",
) -> list[str]:
    """Reset failed extractions to pending and optionally trigger background sync.

    Shared logic used by both the scheduled cleanup task and startup recovery.
    Finds data sources with extraction_status='error' that have not exceeded
    the retry limit, increments their retry count, and resets to 'pending'.

    Args:
        max_retries: Maximum number of retry attempts allowed.
        trigger_sync: Whether to trigger background sync for affected users.
        log_prefix: Prefix for log messages to distinguish caller context.

    Returns:
        List of source IDs that were reset for retry.
    """
    from sqlalchemy import select

    from backend.core.enums import ExtractionStatus
    from backend.db.models.data_source import DataSource
    from backend.db.session import get_session_factory

    session_factory = get_session_factory()
    async with session_factory() as session:
        result = await session.execute(
            select(DataSource).where(
                DataSource.extraction_status == ExtractionStatus.ERROR.value,
                DataSource.extraction_retry_count < max_retries,
            )
        )
        failed_sources = result.scalars().all()

        if not failed_sources:
            logger.info(f"{log_prefix}: no failed extractions to retry")
            return []

        source_ids = [str(s.id) for s in failed_sources]

        for source in failed_sources:
            source.extraction_retry_count += 1
            source.extraction_status = ExtractionStatus.PENDING.value
            source.extraction_error = None
            logger.info(
                f"{log_prefix}: queued extraction retry",
                source_id=str(source.id),
                source_type=source.source_type,
                user_id=str(source.user_id),
                retry_count=source.extraction_retry_count,
            )

        await session.commit()

        if trigger_sync:
            from backend.services.background_sync import trigger_background_sync

            user_sources: defaultdict[UUID, list[str]] = defaultdict(list)
            for source in failed_sources:
                user_sources[source.user_id].append(source.source_type)

            for uid, source_types in user_sources.items():
                asyncio.create_task(trigger_background_sync(uid, source_types=source_types))
                logger.info(
                    f"{log_prefix}: triggered background sync",
                    user_id=str(uid),
                    source_types=source_types,
                )

        logger.info(f"{log_prefix}: reset failed extractions", count=len(source_ids))
        return source_ids


def register_cleanup_tasks() -> None:
    """Register cleanup task handlers."""

    @task_registry.register("cleanup.expire_prompts")
    async def expire_prompts(user_id: Optional[str] = None) -> int:
        """Expire prompts past their expiration date.

        Args:
            user_id: Optional user ID to limit expiration to

        Returns:
            Number of prompts expired
        """
        from backend.db.session import async_session_maker
        from backend.services.prompt_queue import PromptQueueService

        async with async_session_maker() as session:
            service = PromptQueueService(session)

            user_uuid = UUID(user_id) if user_id else None
            count = await service.expire_old_prompts(user_uuid)

            await session.commit()
            logger.info("Expired prompts", count=count)
            return count

    @task_registry.register("cleanup.purge_old_events")
    async def purge_old_events(
        days_to_keep: int = 90,
        event_type: Optional[str] = None,
    ) -> int:
        """Purge event logs older than specified days.

        Args:
            days_to_keep: Keep events from this many days
            event_type: Optional event type to purge

        Returns:
            Number of events purged
        """
        # Placeholder - would need storage support for deletion by date
        logger.info("Purge events (not implemented)", days_to_keep=days_to_keep)
        return 0

    @task_registry.register("cleanup.clean_stale_sessions")
    async def clean_stale_sessions(max_age_hours: int = 24) -> int:
        """Clean up stale user sessions.

        Args:
            max_age_hours: Sessions older than this are stale

        Returns:
            Number of sessions cleaned
        """
        # Placeholder - depends on session management implementation
        logger.info("Clean sessions (not implemented)", max_age_hours=max_age_hours)
        return 0

    @task_registry.register("cleanup.vacuum_embeddings")
    async def vacuum_embeddings() -> int:
        """Remove orphaned embeddings not linked to records.

        Returns:
            Number of embeddings removed
        """
        from backend.db.session import async_session_maker
        from sqlalchemy import text

        async with async_session_maker() as session:
            # Find and remove embeddings without parent records
            # This is a placeholder query - actual implementation depends on schema
            result = await session.execute(
                text("""
                    SELECT COUNT(*) FROM embeddings e
                    LEFT JOIN entities ent ON e.entity_id = ent.id
                    WHERE ent.id IS NULL
                """)
            )
            orphan_count = result.scalar() or 0

            if orphan_count > 0:
                await session.execute(
                    text("""
                        DELETE FROM embeddings e
                        WHERE e.entity_id NOT IN (SELECT id FROM entities)
                    """)
                )
                await session.commit()
                logger.info("Removed orphaned embeddings", count=orphan_count)

            return orphan_count

    @task_registry.register("cleanup.retry_failed_extractions")
    async def retry_failed_extractions(
        max_retries: int = MAX_EXTRACTION_RETRIES,
    ) -> dict[str, int | list[str]]:
        """Retry extractions that failed but haven't exceeded retry limit.

        Delegates to the shared reset_failed_extractions helper.

        Args:
            max_retries: Maximum number of retry attempts allowed

        Returns:
            Dict with 'retried' count and list of 'source_ids' retried
        """
        source_ids = await reset_failed_extractions(
            max_retries=max_retries,
            trigger_sync=True,
            log_prefix="cleanup.retry_failed_extractions",
        )
        return {"retried": len(source_ids), "source_ids": source_ids}

    logger.debug("Cleanup tasks registered")
