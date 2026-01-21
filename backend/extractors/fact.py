"""Fact/Semantic knowledge extractor from raw artifacts."""

import structlog
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.extractors.fact_graph import FactGraphOperations
from backend.extractors.fact_llm import FactLLMExtractor, FACT_EXTRACTION_PROMPT
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import RefLink, create_urn
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.schemas.semantic import SemanticKnowledgeRecord
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger(__name__)

# Re-export for backward compatibility
__all__ = ["FactExtractor", "FACT_EXTRACTION_PROMPT"]


class FactExtractor:
    """Extract semantic knowledge from raw artifacts.

    Uses LLM to analyze raw content (emails, notes, etc.) and extract
    factual knowledge about the user. Creates SemanticKnowledgeRecord
    and EvidenceRecord instances with proper provenance linking.
    """

    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        storage_service: Optional[StorageService] = None,
        graph_service: Optional[Neo4jService] = None,
    ):
        """Initialize the fact extractor.

        Args:
            llm_provider: LLM provider for fact extraction. Uses default if not provided.
            storage_service: Storage service for persisting records. Uses default if not provided.
            graph_service: Neo4j service for knowledge graph operations. Optional.
        """
        self._llm = llm_provider
        self._storage = storage_service
        self._graph = graph_service
        self._graph_ops = FactGraphOperations(graph_service)
        self._llm_extractor = FactLLMExtractor()

    @property
    def llm(self) -> LLMProvider:
        """Get or create the LLM provider."""
        if self._llm is None:
            self._llm = get_llm_provider()
        return self._llm

    @property
    def storage(self) -> StorageService:
        """Get or create the storage service."""
        if self._storage is None:
            self._storage = get_storage_service()
        return self._storage

    @property
    def graph(self) -> Optional[Neo4jService]:
        """Get the graph service (may be None)."""
        return self._graph

    @property
    def graph_ops(self) -> FactGraphOperations:
        """Get the graph operations helper."""
        return self._graph_ops

    async def extract_from_raw(
        self,
        raw_data: Dict[str, Any],
        user_id: str,
        source_type: str,
        source_integration: str,
        source_id: str,
    ) -> List[Tuple[SemanticKnowledgeRecord, EvidenceRecord]]:
        """Extract facts from raw JSON data using LLM.

        Args:
            raw_data: Raw data dictionary to extract facts from.
            user_id: Owner user ID for data isolation.
            source_type: Category of the source (email, calendar, note).
            source_integration: Integration that provided the data.
            source_id: Unique identifier within the source system.

        Returns:
            List of tuples containing (SemanticKnowledgeRecord, EvidenceRecord) pairs.
        """
        # Serialize raw data to text content for LLM analysis
        content = self._llm_extractor.serialize_content(raw_data)
        if not content.strip():
            logger.debug("No content to extract facts from", source_id=source_id)
            return []

        # Extract facts using LLM
        prompt = self._llm_extractor.build_extraction_prompt(content)
        try:
            response = await self.llm.generate(
                prompt=prompt,
                system_prompt="You are a fact extraction assistant. Extract factual knowledge about the user from content and return valid JSON.",
                temperature=0.3,  # Lower temperature for more consistent extraction
                max_tokens=2000,
            )
        except Exception as e:
            logger.error("LLM extraction failed", source_id=source_id, error=str(e))
            return []

        # Parse LLM response
        extracted_facts = self._llm_extractor.parse_llm_response(response)
        if not extracted_facts:
            logger.debug("No facts extracted", source_id=source_id)
            return []

        # Create knowledge records with provenance
        results: List[Tuple[SemanticKnowledgeRecord, EvidenceRecord]] = []
        for fact_data in extracted_facts:
            try:
                knowledge, evidence = await self._create_knowledge_with_provenance(
                    fact_data=fact_data,
                    user_id=user_id,
                    source_type=source_type,
                    source_integration=source_integration,
                    source_id=source_id,
                    raw_content=content,
                )
                results.append((knowledge, evidence))
            except Exception as e:
                logger.warning("Failed to create knowledge record", error=str(e))
                continue

        logger.info("Extracted facts from source", count=len(results), source_id=source_id)
        return results

    async def _create_knowledge_with_provenance(
        self,
        fact_data: Dict[str, Any],
        user_id: str,
        source_type: str,
        source_integration: str,
        source_id: str,
        raw_content: str,
    ) -> Tuple[SemanticKnowledgeRecord, EvidenceRecord]:
        """Create SemanticKnowledge and Evidence records with provenance linking.

        Args:
            fact_data: Extracted fact data from LLM.
            user_id: Owner user ID.
            source_type: Category of the source.
            source_integration: Integration that provided the data.
            source_id: Unique identifier within the source system.
            raw_content: Original raw content for excerpt extraction.

        Returns:
            Tuple of (SemanticKnowledgeRecord, EvidenceRecord).
        """
        # Find supporting excerpt from raw content
        fact_text = fact_data.get("fact", "")
        excerpt = self._llm_extractor.find_excerpt(raw_content, fact_text)

        # Create evidence record
        evidence_id = str(uuid4())
        evidence_urn = create_urn("evidence", user_id, evidence_id)
        evidence = EvidenceRecord(
            id=evidence_urn,
            user_id=user_id,
            source_type=source_type,
            source_integration=source_integration,
            source_id=source_id,
            extracted_text=excerpt,
            occurred_at=datetime.utcnow(),
            metadata={"fact": fact_text},
        )

        # Create knowledge record
        knowledge_id = str(uuid4())
        knowledge_urn = create_urn("semantic_knowledge", user_id, knowledge_id)

        # Generate embedding for the fact if LLM supports it
        embedding = None
        try:
            embedding = await self.llm.embed(fact_text)
        except Exception as e:
            logger.debug("Failed to generate embedding", error=str(e))

        knowledge = SemanticKnowledgeRecord(
            id=knowledge_urn,
            user_id=user_id,
            domain=fact_data.get("domain", "general"),
            topic=fact_data.get("topic", "unknown"),
            fact=fact_text,
            fact_type=fact_data.get("fact_type", "general"),
            confidence=min(max(fact_data.get("confidence", 0.5), 0.0), 1.0),
            source_type="extracted",
            is_verified=False,
            evidence=[RefLink(id=evidence_urn)],
            access_count=1,
            last_accessed_at=datetime.utcnow(),
            embedding=embedding,
        )

        return knowledge, evidence

    async def process_artifacts(
        self,
        artifacts: List[Dict[str, Any]],
        user_id: str,
        source_type: str,
        source_integration: str,
    ) -> List[Tuple[SemanticKnowledgeRecord, EvidenceRecord]]:
        """Batch process multiple raw artifacts.

        Args:
            artifacts: List of raw artifact dictionaries with 'id' and data fields.
            user_id: Owner user ID.
            source_type: Category of the source.
            source_integration: Integration that provided the data.

        Returns:
            All extracted knowledge-evidence pairs.
        """
        all_results: List[Tuple[SemanticKnowledgeRecord, EvidenceRecord]] = []

        for artifact in artifacts:
            source_id = artifact.get("id") or artifact.get("source_id") or str(uuid4())
            try:
                results = await self.extract_from_raw(
                    raw_data=artifact,
                    user_id=user_id,
                    source_type=source_type,
                    source_integration=source_integration,
                    source_id=str(source_id),
                )

                # Check for similar existing knowledge and reinforce
                for knowledge, evidence in results:
                    if self._graph_ops.is_available:
                        reinforced = await self._graph_ops.process_knowledge_with_reinforcement(
                            knowledge=knowledge,
                            user_id=user_id,
                        )
                        if reinforced:
                            logger.debug("Reinforced existing knowledge", fact_preview=knowledge.fact[:50])

                    # Always add to results, whether reinforced or new
                    all_results.append((knowledge, evidence))

            except Exception as e:
                logger.error("Failed to process artifact", source_id=source_id, error=str(e))
                continue

        logger.info("Processed artifacts", artifacts_count=len(artifacts), facts_extracted=len(all_results))
        return all_results
