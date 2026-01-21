"""Google sync tasks for data ingestion.

Handles background sync for Google data sources:
- Gmail messages
- Calendar events
- Contacts
"""

import logging
from uuid import UUID

from backend.workers.base import task_registry

logger = logging.getLogger(__name__)


def register_google_sync_tasks() -> None:
    """Register Google-specific sync task handlers."""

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

    logger.debug("Google sync tasks registered")
