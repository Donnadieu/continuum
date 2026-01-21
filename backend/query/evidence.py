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
        """Look up an entity by name."""
        return await graph_queries.lookup_entity_by_name(
            self._graph, user_id, entity_name
        )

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
