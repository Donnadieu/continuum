"""Memory Coordinator for centralized orchestration of memory operations.

The MemoryCoordinator provides a unified interface for:
- Write operations across Storage + Neo4j
- Read operations with caching
- Graph rebuilding and synchronization
- Extraction pipeline orchestration

.. deprecated::
    MemoryCoordinator is deprecated and will be removed in a future release.
    Use MemoryService instead for all memory operations. MemoryService provides
    the same functionality with a cleaner interface.

    Migration example:
        # Before (deprecated)
        from backend.memory.coordinator import get_memory_coordinator
        coordinator = get_memory_coordinator(graph=neo4j)
        count = await coordinator.rebuild_graph(user_id)

        # After (recommended)
        from backend.memory.service import get_memory_service
        memory_service = get_memory_service(graph=neo4j)
        count = await memory_service.rebuild_graph(user_id)
"""

import logging
import warnings
from typing import Any, Dict, List, Optional, Type, TypeVar
from uuid import UUID

from backend.agents.llm_provider import LLMProvider
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import CanonicalRecord, extract_id_from_urn
from backend.storage.interface import StorageService, StorageError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=CanonicalRecord)


class MemoryCoordinator:
    """Centralized orchestration layer for memory operations.

    .. deprecated::
        This class is deprecated. Use MemoryService instead for all
        memory operations. MemoryService provides the same functionality
        with a cleaner, more focused interface.

    Coordinates writes across Storage + Neo4j, handles read operations,
    manages graph rebuilding, and orchestrates extraction pipelines.

    Attributes:
        storage: Storage service for canonical JSON files
        graph: Neo4j service for graph operations
        llm: LLM provider for extraction and embedding
    """

    def __init__(
        self,
        storage: StorageService,
        graph: Optional[Neo4jService] = None,
        llm: Optional[LLMProvider] = None,
    ):
        """Initialize Memory Coordinator.

        Args:
            storage: Storage service for canonical JSON files
            graph: Optional Neo4j service for graph operations
            llm: Optional LLM provider for extraction and embedding
        """
        warnings.warn(
            "MemoryCoordinator is deprecated and will be removed in a future release. "
            "Use MemoryService instead for all memory operations. "
            "See backend/memory/service.py for the recommended interface.",
            DeprecationWarning,
            stacklevel=2,
        )
        self.storage = storage
        self.graph = graph
        self.llm = llm

    # =========================================================================
    # Write Operations
    # =========================================================================

    async def create_memory(
        self,
        user_id: UUID,
        record: CanonicalRecord,
        sync_to_graph: bool = True,
    ) -> str:
        """Create a new memory record.

        Writes to storage and optionally syncs to Neo4j graph.

        Args:
            user_id: Owner user ID
            record: Canonical record to create
            sync_to_graph: Whether to sync to Neo4j (default True)

        Returns:
            URN of the created record

        Raises:
            StorageError: If storage write fails
        """
        # Extract memory type and ID from URN
        memory_type = self._get_memory_type(record)
        memory_id = self._get_memory_id(record)

        # Write to storage
        path = await self.storage.write_memory(
            user_id=user_id,
            memory_type=memory_type,
            memory_id=memory_id,
            data=record,
        )

        logger.info(f"Created memory record: {record.id} at {path}")

        # Sync to graph if enabled and graph is available
        if sync_to_graph and self.graph and self.graph.is_connected:
            await self._sync_record_to_graph(user_id, record)

        return record.id

    async def update_memory(
        self,
        user_id: UUID,
        record: CanonicalRecord,
        sync_to_graph: bool = True,
    ) -> str:
        """Update an existing memory record.

        Overwrites in storage and optionally syncs to Neo4j graph.

        Args:
            user_id: Owner user ID
            record: Updated canonical record
            sync_to_graph: Whether to sync to Neo4j (default True)

        Returns:
            URN of the updated record

        Raises:
            StorageError: If storage write fails
        """
        # Same as create - storage uses upsert semantics
        return await self.create_memory(user_id, record, sync_to_graph)

    async def delete_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        remove_from_graph: bool = True,
    ) -> bool:
        """Delete a memory record.

        Removes from storage and optionally from Neo4j graph.

        Args:
            user_id: Owner user ID
            memory_type: Type of memory record
            memory_id: Record UUID
            remove_from_graph: Whether to remove from Neo4j (default True)

        Returns:
            True if deleted, False if not found
        """
        # Delete from storage
        deleted = await self.storage.delete_memory(
            user_id=user_id,
            memory_type=memory_type,
            memory_id=memory_id,
        )

        if deleted:
            logger.info(f"Deleted memory record: {memory_type}/{memory_id}")

            # Remove from graph if enabled
            if remove_from_graph and self.graph and self.graph.is_connected:
                urn = f"urn:continuum:{memory_type}:{user_id}:{memory_id}"
                await self._remove_from_graph(str(user_id), urn)

        return deleted

    # =========================================================================
    # Read Operations
    # =========================================================================

    async def get_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        model_class: Type[T],
    ) -> Optional[T]:
        """Get a memory record by type and ID.

        Args:
            user_id: Owner user ID
            memory_type: Type of memory record
            memory_id: Record UUID
            model_class: Pydantic model class for deserialization

        Returns:
            Deserialized record or None if not found
        """
        return await self.storage.read_memory(
            user_id=user_id,
            memory_type=memory_type,
            memory_id=memory_id,
            model_class=model_class,
        )

    async def list_memories(
        self,
        user_id: UUID,
        memory_type: str,
    ) -> List[UUID]:
        """List all memory record IDs of a given type.

        Args:
            user_id: Owner user ID
            memory_type: Type of memory to list

        Returns:
            List of memory record UUIDs
        """
        return await self.storage.list_memories(
            user_id=user_id,
            memory_type=memory_type,
        )

    async def search_memories(
        self,
        user_id: UUID,
        query: str,
        limit: int = 10,
        score_threshold: float = 0.7,
    ) -> List[Dict[str, Any]]:
        """Search memories using semantic similarity.

        Uses the Neo4j vector index for semantic search.

        Args:
            user_id: Owner user ID
            query: Search query text
            limit: Maximum results to return
            score_threshold: Minimum similarity score

        Returns:
            List of matching records with similarity scores
        """
        if not self.graph or not self.graph.is_connected:
            logger.warning("Graph not available for semantic search")
            return []

        if not self.llm:
            logger.warning("LLM not available for embedding generation")
            return []

        # Generate embedding for query
        embedding = await self.llm.embed(query)

        # Search graph
        results = await self.graph.semantic_search(
            embedding=embedding,
            user_id=str(user_id),
            limit=limit,
            score_threshold=score_threshold,
        )

        return results

    # =========================================================================
    # Graph Operations
    # =========================================================================

    async def rebuild_graph(
        self,
        user_id: UUID,
        memory_types: Optional[List[str]] = None,
    ) -> int:
        """Rebuild Neo4j graph index from canonical storage.

        Clears existing user data in graph and reindexes from storage.

        Args:
            user_id: Owner user ID
            memory_types: Types to rebuild (default: all)

        Returns:
            Number of records indexed
        """
        if not self.graph or not self.graph.is_connected:
            logger.warning("Graph not available for rebuild")
            return 0

        # Default memory types to rebuild
        if memory_types is None:
            memory_types = [
                "person",
                "relationship",
                "episode",
                "claim",
                "evidence",
                "preference",
                "semantic",
                "narrative",
                "decision",
                "reasoning",
            ]

        # Collect all records from storage
        all_records: List[Dict[str, Any]] = []

        for memory_type in memory_types:
            try:
                memory_ids = await self.storage.list_memories(user_id, memory_type)
                for memory_id in memory_ids:
                    # Read raw JSON for graph indexing
                    # We need a generic read that returns dict
                    record_data = await self._read_raw_memory(
                        user_id, memory_type, memory_id
                    )
                    if record_data:
                        all_records.append({
                            "id": record_data.get("@id", str(memory_id)),
                            "type": record_data.get("@type", "Entity"),
                            "properties": record_data,
                            "embedding": record_data.get("embedding"),
                        })
            except Exception as e:
                logger.warning(f"Error reading {memory_type} memories: {e}")
                continue

        # Rebuild graph
        count = await self.graph.rebuild_from_storage(
            canonical_records=all_records,
            user_id=str(user_id),
        )

        logger.info(f"Rebuilt graph for user {user_id}: {count} records")
        return count

    async def sync_to_graph(
        self,
        user_id: UUID,
        record: CanonicalRecord,
    ) -> bool:
        """Sync a single record to the Neo4j graph.

        Args:
            user_id: Owner user ID
            record: Record to sync

        Returns:
            True if synced successfully
        """
        if not self.graph or not self.graph.is_connected:
            return False

        await self._sync_record_to_graph(user_id, record)
        return True

    # =========================================================================
    # Extraction Pipeline
    # =========================================================================

    async def process_raw_data(
        self,
        user_id: UUID,
        source_type: str,
        raw_data: Dict[str, Any],
    ) -> List[CanonicalRecord]:
        """Process raw data from external sources into canonical records.

        This is a placeholder for the full extraction pipeline.
        In production, this would use LLM-based extraction agents.

        Args:
            user_id: Owner user ID
            source_type: Type of source (email, calendar, contact)
            raw_data: Raw data dictionary from source

        Returns:
            List of extracted canonical records
        """
        if not self.llm:
            logger.warning("LLM not available for extraction")
            return []

        # Store raw data first
        data_id = raw_data.get("id", "unknown")
        await self.storage.write_raw_data(
            user_id=user_id,
            data_type=source_type,
            data_id=str(data_id),
            data=raw_data,
        )

        # Placeholder for extraction logic
        # In production, this would call extraction agents
        logger.info(f"Raw data stored for {source_type}/{data_id}, extraction pending")

        return []

    async def generate_embeddings(
        self,
        user_id: UUID,
        record: CanonicalRecord,
    ) -> Optional[List[float]]:
        """Generate embeddings for a record.

        Args:
            user_id: Owner user ID
            record: Record to generate embeddings for

        Returns:
            Embedding vector or None if LLM not available
        """
        if not self.llm:
            return None

        # Create text representation for embedding
        text = self._record_to_text(record)
        if not text:
            return None

        embedding = await self.llm.embed(text)
        return embedding

    # =========================================================================
    # Private Helpers
    # =========================================================================

    def _get_memory_type(self, record: CanonicalRecord) -> str:
        """Extract memory type from record URN or type_name."""
        if record.id and ":" in record.id:
            # Parse from URN: urn:continuum:{type}:{user_id}:{record_id}
            parts = record.id.split(":")
            if len(parts) >= 3:
                return parts[2]

        # Fall back to type_name
        type_name = getattr(record, "type_name", "unknown")
        return type_name.lower().replace("record", "")

    def _get_memory_id(self, record: CanonicalRecord) -> UUID:
        """Extract memory UUID from record URN."""
        if record.id:
            extracted = extract_id_from_urn(record.id)
            if extracted:
                return UUID(extracted)

        # Fall back to generating new UUID
        import uuid
        return uuid.uuid4()

    async def _sync_record_to_graph(
        self,
        user_id: UUID,
        record: CanonicalRecord,
    ) -> None:
        """Sync a record to Neo4j graph."""
        if not self.graph:
            return

        # Get properties for indexing
        properties = record.model_dump(by_alias=True, exclude_none=True)

        # Get embedding if available
        embedding = getattr(record, "embedding", None)

        # Index in graph
        await self.graph.index_record(
            record_id=record.id,
            record_type=properties.get("@type", "Entity"),
            user_id=str(user_id),
            properties=properties,
            embedding=embedding,
        )

    async def _remove_from_graph(
        self,
        user_id: str,
        record_id: str,
    ) -> None:
        """Remove a record from Neo4j graph."""
        if not self.graph:
            return

        query = """
        MATCH (n {id: $record_id, user_id: $user_id})
        DETACH DELETE n
        """

        await self.graph.query(
            query,
            {"record_id": record_id, "user_id": user_id},
        )

    async def _read_raw_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
    ) -> Optional[Dict[str, Any]]:
        """Read raw JSON from storage without deserialization."""
        # This is a workaround - ideally storage interface would have this
        try:
            path = self.storage._build_memory_path(user_id, memory_type, memory_id)
            # Read as generic BaseModel and convert to dict
            from pydantic import BaseModel, ConfigDict

            class GenericModel(BaseModel):
                model_config = ConfigDict(extra="allow")

            result = await self.storage.read_memory(
                user_id, memory_type, memory_id, GenericModel
            )
            if result:
                return result.model_dump()
            return None
        except Exception as e:
            logger.debug(f"Error reading raw memory: {e}")
            return None

    def _record_to_text(self, record: CanonicalRecord) -> str:
        """Convert a record to text for embedding."""
        # Build text from key fields
        parts = []

        # Get common fields
        if hasattr(record, "canonical_name"):
            parts.append(f"Name: {record.canonical_name}")
        if hasattr(record, "summary"):
            parts.append(f"Summary: {record.summary}")
        if hasattr(record, "description"):
            parts.append(f"Description: {record.description}")
        if hasattr(record, "fact"):
            parts.append(f"Fact: {record.fact}")
        if hasattr(record, "claim_text"):
            parts.append(f"Claim: {record.claim_text}")
        if hasattr(record, "subject"):
            parts.append(f"Subject: {record.subject}")
        if hasattr(record, "question"):
            parts.append(f"Question: {record.question}")

        return " ".join(parts) if parts else ""


def get_memory_coordinator(
    storage: Optional[StorageService] = None,
    graph: Optional[Neo4jService] = None,
    llm: Optional[LLMProvider] = None,
) -> MemoryCoordinator:
    """Factory function to get Memory Coordinator with defaults.

    .. deprecated::
        This function is deprecated. Use get_memory_service() instead.

    Args:
        storage: Optional storage service (uses default if not provided)
        graph: Optional Neo4j service
        llm: Optional LLM provider

    Returns:
        Configured MemoryCoordinator instance
    """
    warnings.warn(
        "get_memory_coordinator() is deprecated. "
        "Use get_memory_service() from backend.memory.service instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    if storage is None:
        from backend.storage.interface import get_storage_service
        storage = get_storage_service()

    return MemoryCoordinator(
        storage=storage,
        graph=graph,
        llm=llm,
    )
