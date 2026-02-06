"""Cleanup tasks for maintenance operations.

Handles:
- Expiring old prompts
- Cleaning up stale sessions
- Purging old event logs
- Retrying failed extractions
"""

import structlog
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from backend.workers.base import task_registry

logger = structlog.get_logger(__name__)

# Maximum number of retry attempts for failed extractions
MAX_EXTRACTION_RETRIES = 3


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

        Finds data sources with extraction_status='error' and
        extraction_retry_count < max_retries, resets them to 'pending'
        status, and increments the retry count.

        Args:
            max_retries: Maximum number of retry attempts allowed

        Returns:
            Dict with 'retried' count and list of 'source_ids' retried
        """
        from backend.db.session import async_session_maker
        from backend.db.models.data_source import DataSource
        from backend.core.enums import ExtractionStatus
        from sqlalchemy import select, update

        async with async_session_maker() as session:
            # Find sources that failed but can still be retried
            query = select(DataSource).where(
                DataSource.extraction_status == ExtractionStatus.ERROR.value,
                DataSource.extraction_retry_count < max_retries,
            )
            result = await session.execute(query)
            sources_to_retry = result.scalars().all()

            if not sources_to_retry:
                logger.info("No failed extractions to retry")
                return {"retried": 0, "source_ids": []}

            source_ids = [str(s.id) for s in sources_to_retry]

            # Update each source: reset status and increment retry count
            for source in sources_to_retry:
                source.extraction_status = ExtractionStatus.PENDING.value
                source.extraction_retry_count += 1
                source.extraction_error = None  # Clear previous error
                logger.info(
                    "Queued extraction retry",
                    source_id=str(source.id),
                    source_type=source.source_type,
                    retry_count=source.extraction_retry_count,
                )

            await session.commit()

            # Group sources by user and trigger background sync for each
            from collections import defaultdict
            import asyncio
            from backend.services.background_sync import trigger_background_sync

            user_sources: dict[UUID, list[str]] = defaultdict(list)
            for source in sources_to_retry:
                user_sources[source.user_id].append(source.source_type)

            for uid, source_types in user_sources.items():
                asyncio.create_task(trigger_background_sync(uid, source_types=source_types))
                logger.info(
                    "Triggered background sync for retry",
                    user_id=str(uid),
                    source_types=source_types,
                )

            logger.info("Retried failed extractions", count=len(source_ids))
            return {"retried": len(source_ids), "source_ids": source_ids}

    logger.debug("Cleanup tasks registered")
