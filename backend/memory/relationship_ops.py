"""Relationship operations for MemoryService.

Contains all relationship-related CRUD operations and Neo4j indexing logic.
"""

import structlog
from typing import TYPE_CHECKING
from uuid import UUID

from backend.memory.schemas.relationship import RelationshipRecord

if TYPE_CHECKING:
    from backend.graph.service import Neo4jService
    from backend.storage.interface import StorageService

logger = structlog.get_logger(__name__)

# Memory type constant for storage paths
MEMORY_TYPE_RELATIONSHIP = "relationship"


class RelationshipOperations:
    """Operations for relationship records.

    Handles relationship CRUD operations with storage and optional Neo4j indexing.
    """

    def __init__(
        self,
        storage: "StorageService",
        graph: "Neo4jService | None" = None,
    ):
        """Initialize RelationshipOperations.

        Args:
            storage: Storage service for canonical JSON files
            graph: Optional Neo4j service for graph operations
        """
        self.storage = storage
        self.graph = graph

    @property
    def graph_available(self) -> bool:
        """Check if Neo4j graph is available."""
        return self.graph is not None and self.graph.is_connected

    async def save_relationship(
        self,
        user_id: UUID,
        relationship: RelationshipRecord,
        extract_memory_id: "callable",
    ) -> str:
        """Save a relationship record to Storage and index in Neo4j.

        Args:
            user_id: Owner user ID
            relationship: RelationshipRecord to save
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            URN of the saved relationship record
        """
        memory_id = extract_memory_id(relationship.id)

        await self.storage.write_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_RELATIONSHIP,
            memory_id=memory_id,
            data=relationship,
        )

        logger.info("Saved relationship", relationship_id=relationship.id)

        if self.graph_available:
            await self._index_relationship_in_graph(user_id, relationship)

        return relationship.id

    async def get_relationship(
        self,
        user_id: UUID,
        relationship_id: str,
        extract_memory_id: "callable",
    ) -> RelationshipRecord | None:
        """Get a relationship record from Storage.

        Args:
            user_id: Owner user ID
            relationship_id: URN or UUID of the relationship
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            RelationshipRecord or None if not found
        """
        memory_id = extract_memory_id(relationship_id)

        return await self.storage.read_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_RELATIONSHIP,
            memory_id=memory_id,
            model_class=RelationshipRecord,
        )

    async def list_relationships(
        self,
        user_id: UUID,
    ) -> list[RelationshipRecord]:
        """List all relationship records for a user.

        Uses batch read to efficiently retrieve all records in fewer
        storage operations, avoiding N+1 query performance issues.

        Args:
            user_id: Owner user ID

        Returns:
            List of RelationshipRecord objects
        """
        memory_ids = await self.storage.list_memories(
            user_id=user_id,
            memory_type=MEMORY_TYPE_RELATIONSHIP,
        )

        if not memory_ids:
            return []

        return await self.storage.read_memories_batch(
            user_id=user_id,
            memory_type=MEMORY_TYPE_RELATIONSHIP,
            memory_ids=memory_ids,
            model_class=RelationshipRecord,
        )

    async def get_relationships_for_person(
        self,
        user_id: UUID,
        person_id: str,
    ) -> list[RelationshipRecord]:
        """Get all relationships for a specific person.

        Args:
            user_id: Owner user ID
            person_id: URN or UUID of the person

        Returns:
            List of RelationshipRecord objects where person_ref matches
        """
        all_relationships = await self.list_relationships(user_id)
        return [
            rel for rel in all_relationships
            if rel.person_ref.id == person_id
        ]

    async def _index_relationship_in_graph(
        self,
        user_id: UUID,
        relationship: RelationshipRecord,
    ) -> None:
        """Index a relationship record in Neo4j."""
        if not self.graph:
            return

        properties = {
            "relationship_type": relationship.relationship_type.value,
            "relationship_subtype": relationship.relationship_subtype.value,
            "trust_level": relationship.trust_level.value,
            "relationship_strength": relationship.relationship_strength,
            "is_verified": relationship.is_verified,
        }

        await self.graph.index_record(
            record_id=relationship.id,
            record_type="RelationshipRecord",
            user_id=str(user_id),
            properties=properties,
        )

        # Create edge from relationship to person
        await self.graph.create_relationship(
            from_id=relationship.id,
            from_type="RelationshipRecord",
            to_id=relationship.person_ref.id,
            to_type="PersonRecord",
            relationship_type="RELATES_TO",
            properties={"type": relationship.relationship_type.value},
        )

    async def index_relationship(
        self,
        user_id: UUID,
        relationship: RelationshipRecord,
    ) -> None:
        """Public method to index a relationship in Neo4j.

        Used during index rebuilding.
        """
        await self._index_relationship_in_graph(user_id, relationship)
