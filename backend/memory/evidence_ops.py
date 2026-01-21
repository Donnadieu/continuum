"""Evidence operations for MemoryService.

Contains all evidence-related CRUD operations and Neo4j indexing logic.
"""

import structlog
from typing import TYPE_CHECKING
from uuid import UUID

from backend.memory.schemas.evidence import EvidenceRecord

if TYPE_CHECKING:
    from backend.graph.service import Neo4jService
    from backend.storage.interface import StorageService

logger = structlog.get_logger(__name__)

# Memory type constant for storage paths
MEMORY_TYPE_EVIDENCE = "evidence"


class EvidenceOperations:
    """Operations for evidence records.

    Handles evidence CRUD operations with storage and optional Neo4j indexing.
    """

    def __init__(
        self,
        storage: "StorageService",
        graph: "Neo4jService | None" = None,
    ):
        """Initialize EvidenceOperations.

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

    async def save_evidence(
        self,
        user_id: UUID,
        evidence: EvidenceRecord,
        extract_memory_id: "callable",
    ) -> str:
        """Save an evidence record to Storage and index in Neo4j.

        Args:
            user_id: Owner user ID
            evidence: EvidenceRecord to save
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            URN of the saved evidence record
        """
        memory_id = extract_memory_id(evidence.id)

        await self.storage.write_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EVIDENCE,
            memory_id=memory_id,
            data=evidence,
        )

        logger.info("Saved evidence", evidence_id=evidence.id)

        if self.graph_available:
            await self._index_evidence_in_graph(user_id, evidence)

        return evidence.id

    async def get_evidence(
        self,
        user_id: UUID,
        evidence_id: str,
        extract_memory_id: "callable",
    ) -> EvidenceRecord | None:
        """Get an evidence record from Storage.

        Args:
            user_id: Owner user ID
            evidence_id: URN or UUID of the evidence
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            EvidenceRecord or None if not found
        """
        memory_id = extract_memory_id(evidence_id)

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

        Uses batch read to efficiently retrieve all records in fewer
        storage operations, avoiding N+1 query performance issues.

        Args:
            user_id: Owner user ID

        Returns:
            List of EvidenceRecord objects
        """
        memory_ids = await self.storage.list_memories(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EVIDENCE,
        )

        if not memory_ids:
            return []

        return await self.storage.read_memories_batch(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EVIDENCE,
            memory_ids=memory_ids,
            model_class=EvidenceRecord,
        )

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

    async def index_evidence(
        self,
        user_id: UUID,
        evidence: EvidenceRecord,
    ) -> None:
        """Public method to index an evidence record in Neo4j.

        Used during index rebuilding.
        """
        await self._index_evidence_in_graph(user_id, evidence)
