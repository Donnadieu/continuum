"""MemoryService - Unified interface for memory operations.

Wraps Storage + Neo4j operations to provide a single interface for
API endpoints and workers. Implements graceful degradation when
Neo4j is unavailable.

This is the primary service class that should be used by API endpoints
for person, episode, relationship, and evidence operations.
"""

import logging
from typing import Any
from uuid import UUID

from backend.graph.service import Neo4jService
from backend.memory.schemas.base import extract_id_from_urn
from backend.memory.schemas.episode import EpisodeRecord
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.schemas.person import PersonRecord
from backend.memory.schemas.relationship import RelationshipRecord
from backend.storage.interface import StorageService, get_storage_service

logger = logging.getLogger(__name__)

# Memory type constants for storage paths
MEMORY_TYPE_PERSON = "person"
MEMORY_TYPE_EPISODE = "episode"
MEMORY_TYPE_RELATIONSHIP = "relationship"
MEMORY_TYPE_EVIDENCE = "evidence"


class MemoryService:
    """Unified service for memory operations.

    Wraps Storage + Neo4j to provide:
    - Person CRUD operations
    - Episode creation and retrieval
    - Relationship management
    - Evidence storage
    - Name-based queries (via Neo4j)
    - Semantic search (via Neo4j vectors)
    - Index rebuilding from Storage

    All operations gracefully degrade when Neo4j is unavailable.
    Storage is always the source of truth.
    """

    def __init__(
        self,
        storage: StorageService,
        graph: Neo4jService | None = None,
    ):
        """Initialize MemoryService.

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

    # =========================================================================
    # Person Operations
    # =========================================================================

    async def save_person(
        self,
        user_id: UUID,
        person: PersonRecord,
    ) -> str:
        """Save a person record to Storage and index in Neo4j.

        Args:
            user_id: Owner user ID
            person: PersonRecord to save

        Returns:
            URN of the saved person record

        Raises:
            StorageError: If storage write fails
        """
        # Extract ID from URN
        memory_id = self._extract_memory_id(person.id)

        # Write to storage (source of truth)
        await self.storage.write_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
            memory_id=memory_id,
            data=person,
        )

        logger.info(f"Saved person: {person.id}")

        # Index in Neo4j if available
        if self.graph_available:
            await self._index_person_in_graph(user_id, person)

        return person.id

    async def get_person(
        self,
        user_id: UUID,
        person_id: str,
    ) -> PersonRecord | None:
        """Get a person record from Storage.

        Args:
            user_id: Owner user ID
            person_id: URN or UUID of the person

        Returns:
            PersonRecord or None if not found
        """
        memory_id = self._extract_memory_id(person_id)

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

        Args:
            user_id: Owner user ID

        Returns:
            List of PersonRecord objects
        """
        memory_ids = await self.storage.list_memories(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
        )

        persons: list[PersonRecord] = []
        for memory_id in memory_ids:
            person = await self.storage.read_memory(
                user_id=user_id,
                memory_type=MEMORY_TYPE_PERSON,
                memory_id=memory_id,
                model_class=PersonRecord,
            )
            if person:
                persons.append(person)

        return persons

    async def query_persons_by_name(
        self,
        user_id: UUID,
        name: str,
    ) -> list[PersonRecord]:
        """Query persons by name using Neo4j.

        Uses Neo4j for efficient name-based search. Falls back
        to empty results with warning if Neo4j unavailable.

        Args:
            user_id: Owner user ID
            name: Name to search for (partial match supported)

        Returns:
            List of matching PersonRecord objects
        """
        if not self.graph_available:
            logger.warning(
                "Neo4j not available for name query, returning empty results"
            )
            return []

        # Cypher query for name search (case-insensitive partial match)
        query = """
        MATCH (p:PersonRecord {user_id: $user_id})
        WHERE toLower(p.canonical_name) CONTAINS toLower($name)
           OR ANY(alias IN p.aliases WHERE toLower(alias) CONTAINS toLower($name))
        RETURN p.id as id
        ORDER BY p.interaction_count DESC
        LIMIT 50
        """

        try:
            # self.graph is guaranteed non-None after graph_available check
            assert self.graph is not None
            results = await self.graph.query(
                query,
                {"user_id": str(user_id), "name": name},
            )

            # Fetch full records from storage
            persons: list[PersonRecord] = []
            for result in results:
                person_id = result.get("id")
                if person_id:
                    person = await self.get_person(user_id, person_id)
                    if person:
                        persons.append(person)

            return persons

        except Exception as e:
            logger.warning(f"Neo4j name query failed: {e}, returning empty results")
            return []

    # =========================================================================
    # Episode Operations
    # =========================================================================

    async def save_episode(
        self,
        user_id: UUID,
        episode: EpisodeRecord,
    ) -> str:
        """Save an episode record to Storage and index in Neo4j.

        Args:
            user_id: Owner user ID
            episode: EpisodeRecord to save

        Returns:
            URN of the saved episode record
        """
        memory_id = self._extract_memory_id(episode.id)

        await self.storage.write_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
            memory_id=memory_id,
            data=episode,
        )

        logger.info(f"Saved episode: {episode.id}")

        if self.graph_available:
            await self._index_episode_in_graph(user_id, episode)

        return episode.id

    async def get_episode(
        self,
        user_id: UUID,
        episode_id: str,
    ) -> EpisodeRecord | None:
        """Get an episode record from Storage.

        Args:
            user_id: Owner user ID
            episode_id: URN or UUID of the episode

        Returns:
            EpisodeRecord or None if not found
        """
        memory_id = self._extract_memory_id(episode_id)

        return await self.storage.read_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
            memory_id=memory_id,
            model_class=EpisodeRecord,
        )

    async def list_episodes(
        self,
        user_id: UUID,
    ) -> list[EpisodeRecord]:
        """List all episode records for a user.

        Args:
            user_id: Owner user ID

        Returns:
            List of EpisodeRecord objects
        """
        memory_ids = await self.storage.list_memories(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
        )

        episodes: list[EpisodeRecord] = []
        for memory_id in memory_ids:
            episode = await self.storage.read_memory(
                user_id=user_id,
                memory_type=MEMORY_TYPE_EPISODE,
                memory_id=memory_id,
                model_class=EpisodeRecord,
            )
            if episode:
                episodes.append(episode)

        return episodes

    # =========================================================================
    # Relationship Operations
    # =========================================================================

    async def save_relationship(
        self,
        user_id: UUID,
        relationship: RelationshipRecord,
    ) -> str:
        """Save a relationship record to Storage and index in Neo4j.

        Args:
            user_id: Owner user ID
            relationship: RelationshipRecord to save

        Returns:
            URN of the saved relationship record
        """
        memory_id = self._extract_memory_id(relationship.id)

        await self.storage.write_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_RELATIONSHIP,
            memory_id=memory_id,
            data=relationship,
        )

        logger.info(f"Saved relationship: {relationship.id}")

        if self.graph_available:
            await self._index_relationship_in_graph(user_id, relationship)

        return relationship.id

    async def get_relationship(
        self,
        user_id: UUID,
        relationship_id: str,
    ) -> RelationshipRecord | None:
        """Get a relationship record from Storage.

        Args:
            user_id: Owner user ID
            relationship_id: URN or UUID of the relationship

        Returns:
            RelationshipRecord or None if not found
        """
        memory_id = self._extract_memory_id(relationship_id)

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

        Args:
            user_id: Owner user ID

        Returns:
            List of RelationshipRecord objects
        """
        memory_ids = await self.storage.list_memories(
            user_id=user_id,
            memory_type=MEMORY_TYPE_RELATIONSHIP,
        )

        relationships: list[RelationshipRecord] = []
        for memory_id in memory_ids:
            relationship = await self.storage.read_memory(
                user_id=user_id,
                memory_type=MEMORY_TYPE_RELATIONSHIP,
                memory_id=memory_id,
                model_class=RelationshipRecord,
            )
            if relationship:
                relationships.append(relationship)

        return relationships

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

    # =========================================================================
    # Evidence Operations
    # =========================================================================

    async def save_evidence(
        self,
        user_id: UUID,
        evidence: EvidenceRecord,
    ) -> str:
        """Save an evidence record to Storage and index in Neo4j.

        Args:
            user_id: Owner user ID
            evidence: EvidenceRecord to save

        Returns:
            URN of the saved evidence record
        """
        memory_id = self._extract_memory_id(evidence.id)

        await self.storage.write_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EVIDENCE,
            memory_id=memory_id,
            data=evidence,
        )

        logger.info(f"Saved evidence: {evidence.id}")

        if self.graph_available:
            await self._index_evidence_in_graph(user_id, evidence)

        return evidence.id

    async def get_evidence(
        self,
        user_id: UUID,
        evidence_id: str,
    ) -> EvidenceRecord | None:
        """Get an evidence record from Storage.

        Args:
            user_id: Owner user ID
            evidence_id: URN or UUID of the evidence

        Returns:
            EvidenceRecord or None if not found
        """
        memory_id = self._extract_memory_id(evidence_id)

        return await self.storage.read_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EVIDENCE,
            memory_id=memory_id,
            model_class=EvidenceRecord,
        )

    async def list_evidence(
        self,
        user_id: UUID,
    ) -> list[EvidenceRecord]:
        """List all evidence records for a user.

        Args:
            user_id: Owner user ID

        Returns:
            List of EvidenceRecord objects
        """
        memory_ids = await self.storage.list_memories(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EVIDENCE,
        )

        evidence_list: list[EvidenceRecord] = []
        for memory_id in memory_ids:
            evidence = await self.storage.read_memory(
                user_id=user_id,
                memory_type=MEMORY_TYPE_EVIDENCE,
                memory_id=memory_id,
                model_class=EvidenceRecord,
            )
            if evidence:
                evidence_list.append(evidence)

        return evidence_list

    async def get_evidence_for_artifact(
        self,
        user_id: UUID,
        artifact_id: str,
    ) -> list[EvidenceRecord]:
        """Get all evidence records derived from a specific artifact.

        Searches evidence records by source_id or raw_data_ref matching
        the artifact ID.

        Args:
            user_id: Owner user ID
            artifact_id: ID of the source artifact

        Returns:
            List of EvidenceRecord objects from this artifact
        """
        all_evidence = await self.list_evidence(user_id)
        return [
            ev for ev in all_evidence
            if ev.source_id == artifact_id or ev.raw_data_ref == artifact_id
        ]

    # =========================================================================
    # Search Operations
    # =========================================================================

    async def semantic_search(
        self,
        user_id: UUID,
        query_embedding: list[float],
        limit: int = 10,
        score_threshold: float = 0.7,
    ) -> list[dict[str, Any]]:
        """Semantic similarity search using Neo4j vectors.

        Args:
            user_id: Owner user ID
            query_embedding: Query embedding vector
            limit: Maximum results to return
            score_threshold: Minimum similarity score (0-1)

        Returns:
            List of matching records with similarity scores.
            Returns empty list with warning if Neo4j unavailable.
        """
        if not self.graph_available:
            logger.warning(
                "Neo4j not available for semantic search, returning empty results"
            )
            return []

        try:
            # self.graph is guaranteed non-None after graph_available check
            assert self.graph is not None
            results = await self.graph.semantic_search(
                embedding=query_embedding,
                user_id=str(user_id),
                limit=limit,
                score_threshold=score_threshold,
            )
            return results

        except Exception as e:
            logger.warning(f"Neo4j semantic search failed: {e}, returning empty results")
            return []

    # =========================================================================
    # Index Operations
    # =========================================================================

    async def rebuild_index(
        self,
        user_id: UUID,
        memory_types: list[str] | None = None,
    ) -> int:
        """Rebuild Neo4j index from Storage.

        Reads all canonical records from Storage and reindexes them
        in Neo4j. This is useful for recovery or initial index building.

        Args:
            user_id: Owner user ID
            memory_types: Optional list of memory types to rebuild.
                         If None, rebuilds all types (person, episode,
                         relationship, evidence).

        Returns:
            Number of records indexed. Returns 0 with warning if
            Neo4j is unavailable.
        """
        if not self.graph_available:
            logger.warning("Neo4j not available for index rebuild")
            return 0

        # Default memory types to rebuild
        if memory_types is None:
            memory_types = [
                MEMORY_TYPE_PERSON,
                MEMORY_TYPE_EPISODE,
                MEMORY_TYPE_RELATIONSHIP,
                MEMORY_TYPE_EVIDENCE,
            ]

        count = 0

        # Index persons if requested
        if MEMORY_TYPE_PERSON in memory_types:
            persons = await self.list_persons(user_id)
            for person in persons:
                await self._index_person_in_graph(user_id, person)
                count += 1

        # Index episodes if requested
        if MEMORY_TYPE_EPISODE in memory_types:
            episodes = await self.list_episodes(user_id)
            for episode in episodes:
                await self._index_episode_in_graph(user_id, episode)
                count += 1

        # Index relationships if requested
        if MEMORY_TYPE_RELATIONSHIP in memory_types:
            relationship_ids = await self.storage.list_memories(
                user_id=user_id,
                memory_type=MEMORY_TYPE_RELATIONSHIP,
            )
            for rel_id in relationship_ids:
                relationship = await self.storage.read_memory(
                    user_id=user_id,
                    memory_type=MEMORY_TYPE_RELATIONSHIP,
                    memory_id=rel_id,
                    model_class=RelationshipRecord,
                )
                if relationship:
                    await self._index_relationship_in_graph(user_id, relationship)
                    count += 1

        # Index evidence if requested
        if MEMORY_TYPE_EVIDENCE in memory_types:
            evidence_ids = await self.storage.list_memories(
                user_id=user_id,
                memory_type=MEMORY_TYPE_EVIDENCE,
            )
            for ev_id in evidence_ids:
                evidence = await self.storage.read_memory(
                    user_id=user_id,
                    memory_type=MEMORY_TYPE_EVIDENCE,
                    memory_id=ev_id,
                    model_class=EvidenceRecord,
                )
                if evidence:
                    await self._index_evidence_in_graph(user_id, evidence)
                    count += 1

        logger.info(f"Rebuilt index for user {user_id}: {count} records")
        return count

    # Alias for backward compatibility with MemoryCoordinator interface
    async def rebuild_graph(
        self,
        user_id: UUID,
        memory_types: list[str] | None = None,
    ) -> int:
        """Rebuild Neo4j graph index from Storage.

        This is an alias for rebuild_index() for backward compatibility
        with code migrating from MemoryCoordinator.

        Args:
            user_id: Owner user ID
            memory_types: Optional list of memory types to rebuild.

        Returns:
            Number of records indexed.
        """
        return await self.rebuild_index(user_id, memory_types)

    # =========================================================================
    # Private Helpers
    # =========================================================================

    def _extract_memory_id(self, id_or_urn: str) -> UUID:
        """Extract UUID from URN or parse as UUID string.

        Args:
            id_or_urn: Either a URN string or UUID string

        Returns:
            UUID object

        Raises:
            ValueError: If ID cannot be parsed
        """
        # Try to extract from URN first
        extracted = extract_id_from_urn(id_or_urn)
        if extracted:
            _, _, record_id = extracted
            return UUID(record_id)

        # Try to parse as raw UUID
        return UUID(id_or_urn)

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
            "interaction_count": person.interaction_count,
            "confidence": person.confidence,
            "is_verified": person.is_verified,
        }

        await self.graph.index_record(
            record_id=person.id,
            record_type="PersonRecord",
            user_id=str(user_id),
            properties=properties,
        )

    async def _index_episode_in_graph(
        self,
        user_id: UUID,
        episode: EpisodeRecord,
    ) -> None:
        """Index an episode record in Neo4j."""
        if not self.graph:
            return

        properties = {
            "summary": episode.summary,
            "event_type": episode.event_type.value if episode.event_type else None,
            "occurred_at": episode.occurred_at.isoformat() if episode.occurred_at else None,
            "significance": episode.significance.value if episode.significance else None,
            "significance_score": episode.significance_score,
        }

        await self.graph.index_record(
            record_id=episode.id,
            record_type="EpisodeRecord",
            user_id=str(user_id),
            properties=properties,
        )

        # Create relationships to participants
        for participant_ref in episode.participants:
            await self.graph.create_relationship(
                from_id=participant_ref.id,
                from_type="PersonRecord",
                to_id=episode.id,
                to_type="EpisodeRecord",
                relationship_type="PARTICIPATED_IN",
                properties={"role": participant_ref.role} if participant_ref.role else None,
            )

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

        # Create edge from user to person
        await self.graph.create_relationship(
            from_id=relationship.id,
            from_type="RelationshipRecord",
            to_id=relationship.person_ref.id,
            to_type="PersonRecord",
            relationship_type="RELATES_TO",
            properties={"type": relationship.relationship_type.value},
        )

    async def _index_evidence_in_graph(
        self,
        user_id: UUID,
        evidence: EvidenceRecord,
    ) -> None:
        """Index an evidence record in Neo4j."""
        if not self.graph:
            return

        properties = {
            "source_type": evidence.source_type,
            "source_integration": evidence.source_integration,
            "occurred_at": evidence.occurred_at.isoformat() if evidence.occurred_at else None,
            "extracted_text": evidence.extracted_text[:500] if evidence.extracted_text else None,
        }

        await self.graph.index_record(
            record_id=evidence.id,
            record_type="EvidenceRecord",
            user_id=str(user_id),
            properties=properties,
        )


def get_memory_service(
    storage: StorageService | None = None,
    graph: Neo4jService | None = None,
) -> MemoryService:
    """Factory function to get MemoryService with defaults.

    Args:
        storage: Optional storage service (uses default if not provided)
        graph: Optional Neo4j service (graph features disabled if not provided)

    Returns:
        Configured MemoryService instance
    """
    if storage is None:
        storage = get_storage_service()

    return MemoryService(
        storage=storage,
        graph=graph,
    )
