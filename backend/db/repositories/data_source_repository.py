"""DataSource repository for database operations."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.data_source import DataSource
from backend.db.repositories.base import BaseRepository


class DataSourceRepository(BaseRepository[DataSource]):
    """Repository for DataSource model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(DataSource, session)

    async def get_by_type(
        self,
        user_id: UUID,
        source_type: str,
    ) -> Optional[DataSource]:
        """Get a data source by type for a specific user.

        Args:
            user_id: The user's UUID
            source_type: The source type (e.g., 'google_gmail', 'google_calendar')

        Returns:
            The DataSource if found, None otherwise
        """
        result = await self.session.execute(
            select(DataSource).where(
                DataSource.user_id == user_id,
                DataSource.source_type == source_type,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_types(
        self,
        user_id: UUID,
        source_types: List[str],
    ) -> List[DataSource]:
        """Get data sources by multiple types for a user.

        Args:
            user_id: The user's UUID
            source_types: List of source types to retrieve

        Returns:
            List of DataSource instances
        """
        result = await self.session.execute(
            select(DataSource).where(
                DataSource.user_id == user_id,
                DataSource.source_type.in_(source_types),
            )
        )
        return list(result.scalars().all())

    async def get_all_for_user(self, user_id: UUID) -> List[DataSource]:
        """Get all data sources for a user.

        Args:
            user_id: The user's UUID

        Returns:
            List of DataSource instances
        """
        result = await self.session.execute(
            select(DataSource).where(DataSource.user_id == user_id)
        )
        return list(result.scalars().all())

    async def get_pending_sync(self, user_id: UUID) -> List[DataSource]:
        """Get data sources pending synchronization.

        Args:
            user_id: The user's UUID

        Returns:
            List of DataSource instances with sync_status='pending'
        """
        result = await self.session.execute(
            select(DataSource).where(
                DataSource.user_id == user_id,
                DataSource.sync_status == "pending",
            )
        )
        return list(result.scalars().all())

    async def create_data_source(
        self,
        user_id: UUID,
        source_type: str,
        credentials_encrypted: Optional[bytes] = None,
        sync_status: str = "pending",
    ) -> DataSource:
        """Create a new data source.

        Args:
            user_id: The user's UUID
            source_type: The source type (e.g., 'google_gmail')
            credentials_encrypted: Optional encrypted credentials
            sync_status: Initial sync status (default: 'pending')

        Returns:
            The created DataSource instance
        """
        data_source = DataSource(
            user_id=user_id,
            source_type=source_type,
            credentials_encrypted=credentials_encrypted,
            sync_status=sync_status,
        )
        self.session.add(data_source)
        await self.session.flush()
        await self.session.refresh(data_source)
        return data_source

    async def update_credentials(
        self,
        data_source: DataSource,
        credentials_encrypted: bytes,
    ) -> DataSource:
        """Update encrypted credentials for a data source.

        Args:
            data_source: The DataSource instance to update
            credentials_encrypted: The encrypted credentials

        Returns:
            The updated DataSource instance
        """
        data_source.credentials_encrypted = credentials_encrypted
        data_source.sync_status = "pending"
        data_source.sync_error = None
        await self.session.flush()
        await self.session.refresh(data_source)
        return data_source

    async def update_sync_status(
        self,
        data_source: DataSource,
        sync_status: str,
        sync_error: Optional[str] = None,
        sync_cursor: Optional[str] = None,
    ) -> DataSource:
        """Update sync status for a data source.

        Args:
            data_source: The DataSource instance to update
            sync_status: New sync status ('pending', 'syncing', 'completed', 'error')
            sync_error: Optional error message
            sync_cursor: Optional sync cursor for incremental sync

        Returns:
            The updated DataSource instance
        """
        data_source.sync_status = sync_status
        data_source.sync_error = sync_error
        if sync_cursor is not None:
            data_source.sync_cursor = sync_cursor
        if sync_status == "completed":
            data_source.last_sync_at = datetime.utcnow()
        await self.session.flush()
        await self.session.refresh(data_source)
        return data_source

    async def mark_sync_complete(
        self,
        data_source: DataSource,
        sync_cursor: Optional[str] = None,
    ) -> DataSource:
        """Mark a data source sync as complete.

        Args:
            data_source: The DataSource instance to update
            sync_cursor: Optional sync cursor for next incremental sync

        Returns:
            The updated DataSource instance
        """
        return await self.update_sync_status(
            data_source,
            sync_status="completed",
            sync_error=None,
            sync_cursor=sync_cursor,
        )

    async def mark_sync_error(
        self,
        data_source: DataSource,
        error_message: str,
    ) -> DataSource:
        """Mark a data source sync as failed.

        Args:
            data_source: The DataSource instance to update
            error_message: The error message

        Returns:
            The updated DataSource instance
        """
        return await self.update_sync_status(
            data_source,
            sync_status="error",
            sync_error=error_message,
        )

    async def has_any_source(self, user_id: UUID) -> bool:
        """Check if a user has any connected data sources.

        Args:
            user_id: The user's UUID

        Returns:
            True if user has at least one data source, False otherwise
        """
        result = await self.session.execute(
            select(DataSource.id)
            .where(DataSource.user_id == user_id)
            .limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def get_by_id_for_user(
        self,
        source_id: UUID,
        user_id: UUID,
    ) -> Optional[DataSource]:
        """Get a data source by ID for a specific user.

        Args:
            source_id: The data source's UUID
            user_id: The user's UUID

        Returns:
            The DataSource if found and belongs to user, None otherwise
        """
        result = await self.session.execute(
            select(DataSource).where(
                DataSource.id == source_id,
                DataSource.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()
