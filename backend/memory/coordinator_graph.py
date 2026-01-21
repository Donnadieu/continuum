"""Graph operations for MemoryCoordinator.

Contains Neo4j graph rebuild and sync operations. Split from coordinator.py
to separate concerns. This module is deprecated along with MemoryCoordinator.

.. deprecated::
    This module is deprecated. Use MemoryService for memory operations.
"""

import structlog
from typing import Any, Dict, List, Optional
from uuid import UUID

from backend.graph.service import Neo4jService
from backend.memory.schemas.base import CanonicalRecord
from backend.storage.interface import StorageService

logger = structlog.get_logger(__name__)


class GraphSyncOperations:
    """Graph synchronization operations for memory records.

    .. deprecated::
        This class is deprecated. Use MemoryService instead.

    Handles:
    - Syncing records to Neo4j graph
    - Rebuilding graph from storage
    - Removing records from graph
    """

    def __init__(
        self,
        storage: StorageService,
        graph: Optional[Neo4jService] = None,
    ):
        """Initialize graph sync operations.

        Args:
            storage: Storage service for reading records.
            graph: Neo4j service for graph operations.
        """
        self.storage = storage
        self.graph = graph

    @property
    def is_available(self) -> bool:
        """Check if graph is available and connected."""
        return self.graph is not None and self.graph.is_connected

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
        if not self.is_available:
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
                logger.warning("Error reading memories", memory_type=memory_type, error=str(e))
                continue

        # Rebuild graph
        count = await self.graph.rebuild_from_storage(
            canonical_records=all_records,
            user_id=str(user_id),
        )

        logger.info("Rebuilt graph for user", user_id=str(user_id), records=count)
        return count

    async def sync_record_to_graph(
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
        if not self.is_available:
            return False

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
        return True

    async def remove_from_graph(
        self,
        user_id: str,
        record_id: str,
    ) -> None:
        """Remove a record from Neo4j graph.

        Args:
            user_id: Owner user ID
            record_id: Record ID (URN) to remove
        """
        if not self.is_available:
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
        try:
            path = self.storage._build_memory_path(user_id, memory_type, memory_id)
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
            logger.debug("Error reading raw memory", error=str(e))
            return None
