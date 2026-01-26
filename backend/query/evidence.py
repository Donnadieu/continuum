"""Evidence retrieval module for fetching relevant evidence from the knowledge graph.

Provides evidence retrieval functionality:
- Coordinated evidence retrieval based on query analysis
- Graph query orchestration
- Vector semantic search
- Evidence deduplication
"""

import structlog
from typing import Any, Dict, List, Optional
from uuid import UUID

from backend.agents.llm_provider import LLMProvider
from backend.graph.service import Neo4jService
from backend.memory.service import MemoryService

from backend.query import graph_queries

logger = structlog.get_logger(__name__)


class EvidenceRetriever:
    """Retrieves relevant evidence from the knowledge graph.

    Uses multiple strategies based on query analysis:
    - Entity lookups by name
    - Relationship queries
    - Episode/event queries
    - Semantic knowledge queries
    - Vector semantic search fallback
    """

    def __init__(
        self,
        graph: Optional[Neo4jService],
        memory_service: MemoryService,
        llm: LLMProvider,
    ):
        """Initialize the evidence retriever.

        Args:
            graph: Neo4j service for graph queries.
            memory_service: MemoryService for unified memory operations.
            llm: LLM provider for generating embeddings.
        """
        self._graph = graph
        self._memory_service = memory_service
        self._llm = llm

    async def retrieve(
        self,
        user_id: str,
        query_analysis: Dict[str, Any],
        original_query: str,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant evidence from the knowledge graph.

        Args:
            user_id: User ID for data isolation
            query_analysis: Results from query analysis
            original_query: The original query text for semantic search

        Returns:
            List of evidence items with source information
        """
        evidence: List[Dict[str, Any]] = []

        # Ensure graph is connected
        if self._graph is None or not self._graph.is_connected:
            try:
                if self._graph:
                    await self._graph.connect()
            except Exception as e:
                logger.warning("failed_to_connect_to_neo4j", error=str(e))
                return evidence

        if self._graph is None or not self._graph.is_connected:
            logger.warning("neo4j_not_connected")
            return evidence

        # Strategy 1: Entity lookups by name
        entities = query_analysis.get("entities", [])
        for entity_name in entities:
            entity_results = await self.lookup_entity_by_name(user_id, entity_name)
            evidence.extend(entity_results)

        # Strategy 2: Relationship queries
        if query_analysis.get("relationships") or query_analysis.get("query_type") == "relationship":
            for entity_name in entities:
                rel_results = await self.query_relationships(
                    user_id, [entity_name], query_analysis.get("relationships", [])
                )
                evidence.extend(rel_results)

        # Strategy 3: Episode/event queries
        if query_analysis.get("query_type") in ["when", "event"]:
            episode_results = await self.query_episodes(
                user_id, entities, query_analysis.get("time_context")
            )
            evidence.extend(episode_results)

        # Strategy 4: Semantic knowledge queries
        if query_analysis.get("query_type") in ["what_is", "how"]:
            semantic_results = await self.query_semantic_knowledge(user_id, entities)
            evidence.extend(semantic_results)

        # Strategy 5: Vector semantic search fallback
        if query_analysis.get("needs_semantic_search", True) or not evidence:
            semantic_results = await self.semantic_search(user_id, original_query)
            evidence.extend(semantic_results)

        # Deduplicate evidence by source_id
        return self._deduplicate_evidence(evidence)

    def _deduplicate_evidence(
        self,
        evidence: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Deduplicate evidence by source_id."""
        seen_ids = set()
        unique_evidence = []
        for item in evidence:
            item_id = item.get("source_id", item.get("entity_id", item.get("name", "")))
            if item_id and item_id not in seen_ids:
                seen_ids.add(item_id)
                unique_evidence.append(item)
            elif not item_id:
                unique_evidence.append(item)
        return unique_evidence

    async def lookup_entity_by_name(
        self,
        user_id: str,
        entity_name: str,
    ) -> List[Dict[str, Any]]:
        """Look up an entity by name and enrich with evidence content."""
        entities = await graph_queries.lookup_entity_by_name(
            self._graph, user_id, entity_name
        )

        # Enrich entities with actual evidence content from Storage
        for entity in entities:
            await self._enrich_entity_with_evidence(user_id, entity)

        return entities

    async def _enrich_entity_with_evidence(
        self,
        user_id: str,
        entity: Dict[str, Any],
    ) -> None:
        """Fetch linked evidence records and add extracted_text to entity data.

        Since evidence_refs are NOT indexed in Neo4j (only in Storage), we need to:
        1. Get the person's ID from the Neo4j result
        2. Fetch the full PersonRecord from Storage to get evidence_refs
        3. Fetch each linked EvidenceRecord to get extracted_text

        Args:
            user_id: User ID for data isolation
            entity: Entity dict to enrich with evidence content
        """
        from uuid import UUID

        entity_data = entity.get("data", {})
        entity_id = entity.get("source_id") or entity_data.get("id")

        if not entity_id:
            return

        user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
        evidence_refs = []

        # Step 1: evidence_refs are NOT in Neo4j, so fetch full PersonRecord from Storage
        try:
            full_person = await self._memory_service.get_person(user_uuid, entity_id)
            if full_person:
                evidence_refs = full_person.evidence_refs or []
                # Also add any missing data from Storage to the entity
                if full_person.current_company and not entity_data.get("current_company"):
                    entity_data["current_company"] = full_person.current_company
                if full_person.current_title and not entity_data.get("current_title"):
                    entity_data["current_title"] = full_person.current_title
        except Exception as e:
            logger.debug("failed_to_fetch_person_from_storage", person_id=entity_id, error=str(e))

        if not evidence_refs:
            logger.debug("no_evidence_refs_for_entity", entity_id=entity_id)
            return

        # Step 2: Fetch each linked EvidenceRecord to get extracted_text
        evidence_texts = []
        for ref in evidence_refs[:5]:  # Limit to 5 evidence records
            # RefLink is stored as object with 'id' attribute or dict with 'id' key
            if hasattr(ref, 'id'):
                evidence_id = ref.id
            elif isinstance(ref, dict):
                evidence_id = ref.get("id")
            else:
                evidence_id = str(ref)

            if not evidence_id:
                continue

            try:
                evidence_record = await self._memory_service.get_evidence(
                    user_uuid, evidence_id
                )
                if evidence_record and evidence_record.extracted_text:
                    # Build a descriptive evidence snippet with separate fields
                    source_date = None
                    if evidence_record.occurred_at:
                        source_date = evidence_record.occurred_at.strftime('%Y-%m-%d')

                    evidence_texts.append({
                        "source_type": evidence_record.source_type,  # e.g., "google_gmail"
                        "source_date": source_date,
                        "text": evidence_record.extracted_text[:500],  # Limit length
                        "source_id": evidence_id,
                    })
                    logger.debug(
                        "fetched_evidence_content",
                        evidence_id=evidence_id,
                        text_length=len(evidence_record.extracted_text or ""),
                    )
            except Exception as e:
                logger.debug("failed_to_fetch_evidence", evidence_id=evidence_id, error=str(e))

        # Step 3: Add evidence content to entity data
        if evidence_texts:
            entity["evidence_content"] = evidence_texts
            entity_data["evidence_content"] = evidence_texts
            logger.info(
                "enriched_entity_with_evidence",
                entity_id=entity_id,
                evidence_count=len(evidence_texts),
            )
        else:
            logger.debug("no_evidence_content_found", entity_id=entity_id, refs_count=len(evidence_refs))

    async def query_relationships(
        self,
        user_id: str,
        entities: List[str],
        relationship_types: List[str],
    ) -> List[Dict[str, Any]]:
        """Query relationships between entities."""
        return await graph_queries.query_relationships(
            self._graph, user_id, entities, relationship_types
        )

    async def query_episodes(
        self,
        user_id: str,
        entities: List[str],
        time_context: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Query episodes/events related to entities."""
        return await graph_queries.query_episodes(
            self._graph, user_id, entities, time_context
        )

    async def query_semantic_knowledge(
        self,
        user_id: str,
        entities: List[str],
    ) -> List[Dict[str, Any]]:
        """Query semantic knowledge records (claims)."""
        return await graph_queries.query_semantic_knowledge(
            self._graph, user_id, entities
        )

    async def semantic_search(
        self,
        user_id: str,
        query: str,
    ) -> List[Dict[str, Any]]:
        """Perform semantic vector search for relevant content.

        Uses MemoryService.semantic_search() which provides graceful
        degradation when Neo4j is unavailable.

        Args:
            user_id: User ID for data isolation
            query: Query text to embed and search

        Returns:
            List of semantically similar evidence.
        """
        try:
            # Generate embedding for the query
            embedding = await self._llm.embed(query)

            # Use MemoryService for semantic search
            user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
            results = await self._memory_service.semantic_search(
                user_id=user_uuid,
                query_embedding=embedding,
                limit=5,
                score_threshold=0.6,
            )

            evidence = []
            for result in results:
                evidence.append({
                    "type": "semantic_match",
                    "source_type": "semantic_match",
                    "source_id": result.get("id", ""),
                    "name": result.get("canonical_name") or result.get("name", ""),
                    "score": result.get("score", 0.0),
                    "match_type": "semantic",
                    "data": result,
                    "confidence": result.get("score", 0.6),
                })

            return evidence

        except Exception as e:
            logger.warning("semantic_search_failed", error=str(e))
            return []
