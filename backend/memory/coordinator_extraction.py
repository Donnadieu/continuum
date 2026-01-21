"""Extraction pipeline operations for MemoryCoordinator.

Contains extraction and embedding operations. Split from coordinator.py
to separate concerns. This module is deprecated along with MemoryCoordinator.

.. deprecated::
    This module is deprecated. Use MemoryService for memory operations
    and appropriate extractors for extraction pipelines.
"""

import structlog
from typing import Any, Dict, List, Optional
from uuid import UUID

from backend.agents.llm_provider import LLMProvider
from backend.memory.schemas.base import CanonicalRecord
from backend.storage.interface import StorageService

logger = structlog.get_logger(__name__)


class ExtractionOperations:
    """Extraction and embedding operations for memory records.

    .. deprecated::
        This class is deprecated. Use dedicated extractors
        (PersonExtractor, FactExtractor, etc.) instead.

    Handles:
    - Raw data processing
    - Embedding generation
    - Text representation conversion
    """

    def __init__(
        self,
        storage: StorageService,
        llm: Optional[LLMProvider] = None,
    ):
        """Initialize extraction operations.

        Args:
            storage: Storage service for raw data persistence.
            llm: LLM provider for extraction and embedding.
        """
        self.storage = storage
        self.llm = llm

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
        logger.info("Raw data stored, extraction pending", source_type=source_type, data_id=data_id)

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
