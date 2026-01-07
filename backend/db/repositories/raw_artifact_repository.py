"""RawArtifact repository for database operations."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.raw_artifact import RawArtifact
from backend.db.repositories.base import BaseRepository


class RawArtifactRepository(BaseRepository[RawArtifact]):
    """Repository for RawArtifact model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(RawArtifact, session)

    async def get_by_external_id(
        self,
        data_source_id: UUID,
        external_id: str,
    ) -> Optional[RawArtifact]:
        """Get a raw artifact by its external ID from the source system.

        Args:
            data_source_id: The data source UUID
            external_id: The external ID from the source system

        Returns:
            The RawArtifact if found, None otherwise
        """
        result = await self.session.execute(
            select(RawArtifact).where(
                RawArtifact.data_source_id == data_source_id,
                RawArtifact.external_id == external_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_type(
        self,
        user_id: UUID,
        artifact_type: str,
        limit: int = 100,
        offset: int = 0,
    ) -> List[RawArtifact]:
        """Get raw artifacts by type for a user.

        Args:
            user_id: The user's UUID
            artifact_type: The artifact type ('email', 'calendar_event', 'contact')
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of RawArtifact instances
        """
        result = await self.session.execute(
            select(RawArtifact)
            .where(
                RawArtifact.user_id == user_id,
                RawArtifact.artifact_type == artifact_type,
            )
            .order_by(desc(RawArtifact.artifact_date))
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_by_data_source(
        self,
        data_source_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> List[RawArtifact]:
        """Get all raw artifacts for a data source.

        Args:
            data_source_id: The data source UUID
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of RawArtifact instances
        """
        result = await self.session.execute(
            select(RawArtifact)
            .where(RawArtifact.data_source_id == data_source_id)
            .order_by(desc(RawArtifact.artifact_date))
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_by_date_range(
        self,
        user_id: UUID,
        start_date: datetime,
        end_date: datetime,
        artifact_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[RawArtifact]:
        """Get raw artifacts within a date range.

        Args:
            user_id: The user's UUID
            start_date: Start of date range
            end_date: End of date range
            artifact_type: Optional artifact type filter
            limit: Maximum number of results

        Returns:
            List of RawArtifact instances
        """
        query = select(RawArtifact).where(
            RawArtifact.user_id == user_id,
            RawArtifact.artifact_date >= start_date,
            RawArtifact.artifact_date <= end_date,
        )

        if artifact_type:
            query = query.where(RawArtifact.artifact_type == artifact_type)

        query = query.order_by(desc(RawArtifact.artifact_date)).limit(limit)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def create_artifact(
        self,
        user_id: UUID,
        data_source_id: UUID,
        artifact_type: str,
        external_id: str,
        raw_content: dict,
        content_hash: str,
        artifact_date: Optional[datetime] = None,
        storage_path: Optional[str] = None,
    ) -> RawArtifact:
        """Create a new raw artifact.

        Args:
            user_id: The user's UUID
            data_source_id: The data source UUID
            artifact_type: The artifact type ('email', 'calendar_event', 'contact')
            external_id: External ID from source system
            raw_content: The raw content as a dict (will be stored as JSONB)
            content_hash: SHA-256 hash of content for deduplication
            artifact_date: Optional date when the artifact occurred
            storage_path: Optional path in Supabase Storage for large content

        Returns:
            The created RawArtifact instance
        """
        artifact = RawArtifact(
            user_id=user_id,
            data_source_id=data_source_id,
            artifact_type=artifact_type,
            external_id=external_id,
            raw_content=raw_content,
            content_hash=content_hash,
            artifact_date=artifact_date,
            storage_path=storage_path,
        )
        self.session.add(artifact)
        await self.session.flush()
        await self.session.refresh(artifact)
        return artifact

    async def exists_by_hash(
        self,
        data_source_id: UUID,
        content_hash: str,
    ) -> bool:
        """Check if an artifact with the given hash already exists.

        Args:
            data_source_id: The data source UUID
            content_hash: The content hash to check

        Returns:
            True if artifact exists, False otherwise
        """
        result = await self.session.execute(
            select(RawArtifact.id)
            .where(
                RawArtifact.data_source_id == data_source_id,
                RawArtifact.content_hash == content_hash,
            )
            .limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def count_by_type(
        self,
        user_id: UUID,
        artifact_type: str,
    ) -> int:
        """Count artifacts of a specific type for a user.

        Args:
            user_id: The user's UUID
            artifact_type: The artifact type to count

        Returns:
            Count of artifacts
        """
        from sqlalchemy import func

        result = await self.session.execute(
            select(func.count())
            .select_from(RawArtifact)
            .where(
                RawArtifact.user_id == user_id,
                RawArtifact.artifact_type == artifact_type,
            )
        )
        return result.scalar() or 0

    async def count_by_data_source(
        self,
        data_source_id: UUID,
    ) -> int:
        """Count artifacts for a specific data source.

        Args:
            data_source_id: The data source UUID

        Returns:
            Count of artifacts
        """
        from sqlalchemy import func

        result = await self.session.execute(
            select(func.count())
            .select_from(RawArtifact)
            .where(RawArtifact.data_source_id == data_source_id)
        )
        return result.scalar() or 0
