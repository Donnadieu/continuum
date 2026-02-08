"""Person operations for MemoryService.

Contains all person-related CRUD operations and Neo4j indexing logic.
"""

import structlog
from typing import TYPE_CHECKING
from uuid import UUID

from backend.memory.schemas.person import PersonRecord

if TYPE_CHECKING:
    from backend.graph.service import Neo4jService
    from backend.storage.interface import StorageService

logger = structlog.get_logger(__name__)

# Memory type constant for storage paths
MEMORY_TYPE_PERSON = "person"


class PersonOperations:
    """Operations for person records.

    Handles person CRUD operations with storage and optional Neo4j indexing.
    """

    def __init__(
        self,
        storage: "StorageService",
        graph: "Neo4jService | None" = None,
    ):
        """Initialize PersonOperations.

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

    async def save_person(
        self,
        user_id: UUID,
        person: PersonRecord,
        extract_memory_id: "callable",
    ) -> str:
        """Save a person record to Storage and index in Neo4j.

        Args:
            user_id: Owner user ID
            person: PersonRecord to save
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            URN of the saved person record

        Raises:
            StorageError: If storage write fails
        """
        memory_id = extract_memory_id(person.id)

        await self.storage.write_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
            memory_id=memory_id,
            data=person,
        )

        logger.info("Saved person", person_id=person.id)

        if self.graph_available:
            await self._index_person_in_graph(user_id, person)

        return person.id

    async def get_person(
        self,
        user_id: UUID,
        person_id: str,
        extract_memory_id: "callable",
    ) -> PersonRecord | None:
        """Get a person record from Storage.

        Args:
            user_id: Owner user ID
            person_id: URN or UUID of the person
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            PersonRecord or None if not found
        """
        memory_id = extract_memory_id(person_id)

        return await self.storage.read_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
            memory_id=memory_id,
            model_class=PersonRecord,
        )

    async def list_persons(
        self,
        user_id: UUID,
    ) -> list[PersonRecord]:
        """List all person records for a user.

        Uses batch read to efficiently retrieve all records in fewer
        storage operations, avoiding N+1 query performance issues.

        Args:
            user_id: Owner user ID

        Returns:
            List of PersonRecord objects
        """
        memory_ids = await self.storage.list_memories(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
        )

        if not memory_ids:
            return []

        return await self.storage.read_memories_batch(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
            memory_ids=memory_ids,
            model_class=PersonRecord,
        )

    async def query_persons_by_name(
        self,
        user_id: UUID,
        name: str,
        get_person_fn: "callable",
    ) -> list[PersonRecord]:
        """Query persons by name using Neo4j.

        Uses Neo4j for efficient name-based search. Falls back
        to empty results with warning if Neo4j unavailable.

        Args:
            user_id: Owner user ID
            name: Name to search for (partial match supported)
            get_person_fn: Function to get person by ID

        Returns:
            List of matching PersonRecord objects
        """
        if not self.graph_available:
            logger.warning(
                "Neo4j not available for name query, returning empty results"
            )
            return []

        query = """
        MATCH (p:PersonRecord {user_id: $user_id})
        WHERE toLower(p.canonical_name) CONTAINS toLower($name)
           OR ANY(alias IN p.aliases WHERE toLower(alias) CONTAINS toLower($name))
        RETURN p.id as id
        ORDER BY p.interaction_count DESC
        LIMIT 50
        """

        try:
            assert self.graph is not None
            results = await self.graph.query(
                query,
                {"user_id": str(user_id), "name": name},
            )

            persons: list[PersonRecord] = []
            for result in results:
                person_id = result.get("id")
                if person_id:
                    person = await get_person_fn(user_id, person_id)
                    if person:
                        persons.append(person)

            return persons

        except Exception as e:
            logger.warning("Neo4j name query failed, returning empty results", error=str(e))
            return []

    async def _index_person_in_graph(
        self,
        user_id: UUID,
        person: PersonRecord,
    ) -> None:
        """Index a person record in Neo4j."""
        if not self.graph:
            return

        properties = {
            "canonical_name": person.canonical_name,
            "aliases": person.aliases,
            "emails": person.emails,
            "phones": person.phones,
            "current_company": person.current_company,
            "current_title": person.current_title,
            "interaction_count": person.interaction_count,
            "confidence": person.confidence,
            "is_verified": person.is_verified,
            "entity_type": "person",
        }

        await self.graph.index_record(
            record_id=person.id,
            record_type="PersonRecord",
            user_id=str(user_id),
            properties=properties,
        )

    async def index_person(
        self,
        user_id: UUID,
        person: PersonRecord,
    ) -> None:
        """Public method to index a person in Neo4j.

        Used during index rebuilding.
        """
        await self._index_person_in_graph(user_id, person)

    async def delete_person(
        self,
        user_id: UUID,
        person_id: str,
        extract_memory_id: "callable",
    ) -> bool:
        """Delete a person record from Storage and remove from Neo4j.

        Args:
            user_id: Owner user ID
            person_id: URN or UUID of the person to delete
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            True if the person was deleted, False if not found
        """
        memory_id = extract_memory_id(person_id)

        deleted = await self.storage.delete_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
            memory_id=memory_id,
        )

        if deleted and self.graph_available:
            await self._remove_person_from_graph(person_id)

        if deleted:
            logger.info("Deleted person", person_id=person_id)

        return deleted

    async def _remove_person_from_graph(self, person_id: str) -> None:
        """Remove a person record from Neo4j."""
        if not self.graph:
            return

        try:
            query = "MATCH (n {id: $id}) DETACH DELETE n"
            await self.graph.query(query, {"id": person_id})
        except Exception as e:
            logger.warning("Failed to remove person from graph", person_id=person_id, error=str(e))
