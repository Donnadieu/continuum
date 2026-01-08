"""Entity repository for database operations."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.entity import Entity, EntityAlias
from backend.db.repositories.base import BaseRepository


class EntityRepository(BaseRepository[Entity]):
    """Repository for Entity model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(Entity, session)

    async def get_by_canonical_name(
        self,
        user_id: UUID,
        canonical_name: str,
    ) -> Optional[Entity]:
        """Get an entity by its canonical name for a specific user.

        Args:
            user_id: The user's UUID
            canonical_name: The canonical name to search for

        Returns:
            The Entity if found, None otherwise
        """
        result = await self.session.execute(
            select(Entity).where(
                Entity.user_id == user_id,
                Entity.canonical_name == canonical_name,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_type(
        self,
        user_id: UUID,
        entity_type: str,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Entity]:
        """Get all entities of a specific type for a user.

        Args:
            user_id: The user's UUID
            entity_type: The entity type ('person', 'organization', 'place')
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of Entity instances
        """
        result = await self.session.execute(
            select(Entity)
            .where(
                Entity.user_id == user_id,
                Entity.entity_type == entity_type,
            )
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def search_by_name(
        self,
        user_id: UUID,
        name_query: str,
        limit: int = 20,
    ) -> List[Entity]:
        """Search entities by name (case-insensitive partial match).

        Args:
            user_id: The user's UUID
            name_query: The name to search for
            limit: Maximum number of results

        Returns:
            List of Entity instances matching the query
        """
        result = await self.session.execute(
            select(Entity)
            .where(
                Entity.user_id == user_id,
                Entity.canonical_name.ilike(f"%{name_query}%"),
            )
            .limit(limit)
        )
        return list(result.scalars().all())

    async def create_entity(
        self,
        user_id: UUID,
        entity_type: str,
        canonical_name: str,
        attributes: dict = None,
        confidence_score: float = 1.0,
    ) -> Entity:
        """Create a new entity.

        Args:
            user_id: The user's UUID
            entity_type: The entity type ('person', 'organization', 'place')
            canonical_name: The canonical name for the entity
            attributes: Optional dict of additional attributes
            confidence_score: Confidence score (0-1)

        Returns:
            The created Entity instance
        """
        entity = Entity(
            user_id=user_id,
            entity_type=entity_type,
            canonical_name=canonical_name,
            attributes=attributes or {},
            confidence_score=confidence_score,
        )
        self.session.add(entity)
        await self.session.flush()
        await self.session.refresh(entity)
        return entity


class EntityAliasRepository(BaseRepository[EntityAlias]):
    """Repository for EntityAlias model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(EntityAlias, session)

    async def get_by_entity(
        self,
        entity_id: UUID,
    ) -> List[EntityAlias]:
        """Get all aliases for an entity.

        Args:
            entity_id: The entity's UUID

        Returns:
            List of EntityAlias instances
        """
        result = await self.session.execute(
            select(EntityAlias).where(EntityAlias.entity_id == entity_id)
        )
        return list(result.scalars().all())

    async def find_by_alias(
        self,
        alias_value: str,
        alias_type: Optional[str] = None,
    ) -> List[EntityAlias]:
        """Find entities by alias value.

        Args:
            alias_value: The alias value to search for
            alias_type: Optional alias type to filter by

        Returns:
            List of EntityAlias instances matching the criteria
        """
        query = select(EntityAlias).where(EntityAlias.alias_value == alias_value)

        if alias_type:
            query = query.where(EntityAlias.alias_type == alias_type)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def create_alias(
        self,
        entity_id: UUID,
        alias_type: str,
        alias_value: str,
        source_artifact_id: Optional[UUID] = None,
    ) -> EntityAlias:
        """Create a new alias for an entity.

        Args:
            entity_id: The entity's UUID
            alias_type: The alias type ('name', 'email', 'phone', 'nickname')
            alias_value: The alias value
            source_artifact_id: Optional source artifact UUID for evidence

        Returns:
            The created EntityAlias instance
        """
        alias = EntityAlias(
            entity_id=entity_id,
            alias_type=alias_type,
            alias_value=alias_value,
            source_artifact_id=source_artifact_id,
        )
        self.session.add(alias)
        await self.session.flush()
        await self.session.refresh(alias)
        return alias
