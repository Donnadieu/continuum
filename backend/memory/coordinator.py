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

import structlog
import warnings
from typing import Any, Dict, List, Optional, Type, TypeVar
from uuid import UUID

from backend.agents.llm_provider import LLMProvider
from backend.graph.service import Neo4jService
from backend.memory.coordinator_extraction import ExtractionOperations
from backend.memory.coordinator_graph import GraphSyncOperations
from backend.memory.schemas.base import CanonicalRecord, extract_id_from_urn
from backend.storage.interface import StorageService

logger = structlog.get_logger(__name__)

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
        self._extraction_ops = ExtractionOperations(storage, llm)
        self._graph_ops = GraphSyncOperations(storage, graph)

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
        memory_type = self._get_memory_type(record)
        memory_id = self._get_memory_id(record)

        path = await self.storage.write_memory(
            user_id=user_id,
            memory_type=memory_type,
            memory_id=memory_id,
            data=record,
        )

        logger.info("Created memory record", record_id=record.id, path=path)

        if sync_to_graph and self._graph_ops.is_available:
            await self._graph_ops.sync_record_to_graph(user_id, record)

        return record.id

    async def update_memory(
        self,
        user_id: UUID,
        record: CanonicalRecord,
        sync_to_graph: bool = True,
    ) -> str:
        """Update an existing memory record."""
        return await self.create_memory(user_id, record, sync_to_graph)

    async def delete_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        remove_from_graph: bool = True,
    ) -> bool:
        """Delete a memory record."""
        deleted = await self.storage.delete_memory(
            user_id=user_id,
            memory_type=memory_type,
            memory_id=memory_id,
        )

        if deleted:
            logger.info("Deleted memory record", memory_type=memory_type, memory_id=str(memory_id))
            if remove_from_graph and self._graph_ops.is_available:
                urn = f"urn:continuum:{memory_type}:{user_id}:{memory_id}"
                await self._graph_ops.remove_from_graph(str(user_id), urn)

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
        """Get a memory record by type and ID."""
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
        """List all memory record IDs of a given type."""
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
        """Search memories using semantic similarity."""
        if not self._graph_ops.is_available:
            logger.warning("Graph not available for semantic search")
            return []

        if not self.llm:
            logger.warning("LLM not available for embedding generation")
            return []

        embedding = await self.llm.embed(query)
        results = await self.graph.semantic_search(
            embedding=embedding,
            user_id=str(user_id),
            limit=limit,
            score_threshold=score_threshold,
        )
        return results

    # =========================================================================
    # Graph Operations (delegated to GraphSyncOperations)
    # =========================================================================

    async def rebuild_graph(
        self,
        user_id: UUID,
        memory_types: Optional[List[str]] = None,
    ) -> int:
        """Rebuild Neo4j graph index from canonical storage."""
        return await self._graph_ops.rebuild_graph(user_id, memory_types)

    async def sync_to_graph(
        self,
        user_id: UUID,
        record: CanonicalRecord,
    ) -> bool:
        """Sync a single record to the Neo4j graph."""
        return await self._graph_ops.sync_record_to_graph(user_id, record)

    # =========================================================================
    # Extraction Pipeline (delegated to ExtractionOperations)
    # =========================================================================

    async def process_raw_data(
        self,
        user_id: UUID,
        source_type: str,
        raw_data: Dict[str, Any],
    ) -> List[CanonicalRecord]:
        """Process raw data from external sources into canonical records."""
        return await self._extraction_ops.process_raw_data(user_id, source_type, raw_data)

    async def generate_embeddings(
        self,
        user_id: UUID,
        record: CanonicalRecord,
    ) -> Optional[List[float]]:
        """Generate embeddings for a record."""
        return await self._extraction_ops.generate_embeddings(user_id, record)

    # =========================================================================
    # Private Helpers
    # =========================================================================

    def _get_memory_type(self, record: CanonicalRecord) -> str:
        """Extract memory type from record URN or type_name."""
        if record.id and ":" in record.id:
            parts = record.id.split(":")
            if len(parts) >= 3:
                return parts[2]
        type_name = getattr(record, "type_name", "unknown")
        return type_name.lower().replace("record", "")

    def _get_memory_id(self, record: CanonicalRecord) -> UUID:
        """Extract memory UUID from record URN."""
        if record.id:
            extracted = extract_id_from_urn(record.id)
            if extracted:
                return UUID(extracted)
        import uuid
        return uuid.uuid4()


def get_memory_coordinator(
    storage: Optional[StorageService] = None,
    graph: Optional[Neo4jService] = None,
    llm: Optional[LLMProvider] = None,
) -> MemoryCoordinator:
    """Factory function to get Memory Coordinator with defaults.

    .. deprecated::
        This function is deprecated. Use get_memory_service() instead.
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
