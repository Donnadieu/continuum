"""Evidence retrieval module for fetching relevant evidence from the knowledge graph.

Provides evidence retrieval functionality:
- Coordinated evidence retrieval based on query analysis
- Graph query orchestration with caching
- Vector semantic search
- Evidence deduplication
- Graceful degradation when Neo4j unavailable (serve from cache)
"""

import structlog
from typing import Any, Dict, List, Optional
from uuid import UUID

from backend.agents.llm_provider import LLMProvider
from backend.graph.service import Neo4jService
from backend.memory.service import MemoryService
from backend.services.query_cache import QueryCacheService, get_query_cache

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

    Features caching layer for Neo4j queries with:
    - TTL-based expiration (5 minutes default)
    - Entity-based cache invalidation
    - Graceful degradation when Neo4j unavailable
    """

    def __init__(
        self,
        graph: Optional[Neo4jService],
        memory_service: MemoryService,
        llm: LLMProvider,
        cache: Optional[QueryCacheService] = None,
    ):
        """Initialize the evidence retriever.

        Args:
            graph: Neo4j service for graph queries.
            memory_service: MemoryService for unified memory operations.
            llm: LLM provider for generating embeddings.
            cache: Optional cache service (uses global instance if not provided).
        """
        self._graph = graph
        self._memory_service = memory_service
        self._llm = llm
        self._cache = cache or get_query_cache()

    async def _ensure_graph_connected(self) -> bool:
        """Attempt to connect to Neo4j if not already connected.

        Returns:
            True if connected, False otherwise
        """
        if self._graph is None:
            return False

        if self._graph.is_connected:
            return True

        try:
            await self._graph.connect()
            return self._graph.is_connected
        except Exception as e:
            logger.warning("failed_to_connect_to_neo4j", error=str(e))
            return False

    async def retrieve(
        self,
        user_id: str,
        query_analysis: Dict[str, Any],
        original_query: str,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant evidence from the knowledge graph.

        Implements caching with graceful degradation:
        - Check cache first for known intent types
        - If Neo4j unavailable, serve from cache if available
        - Store results in cache after successful retrieval

        Args:
            user_id: User ID for data isolation
            query_analysis: Results from query analysis
            original_query: The original query text for semantic search

        Returns:
            List of evidence items with source information
        """
        query_type = query_analysis.get("query_type", "general")
        entities = query_analysis.get("entities", [])

        # Check cache first for structured queries
        if query_type in ["who_is", "how_do_i_know", "relationship", "when", "event"]:
            cached = self._cache.get(user_id, query_type, entities)
            if cached is not None:
                return cached

        # Try to connect to Neo4j
        graph_available = await self._ensure_graph_connected()

        if not graph_available:
            logger.warning("neo4j_unavailable_for_evidence_retrieval")
            # Try to serve from cache for graceful degradation
            # Check all relevant intent types that might have cached data
            for intent in ["who_is", "how_do_i_know", "relationship", "general"]:
                cached = self._cache.get(user_id, intent, entities)
                if cached is not None:
                    logger.info(
                        "serving_from_cache_during_degradation",
                        intent_type=intent,
                        entities=entities,
                    )
                    return cached
            # No cache available
            return []

        # Execute retrieval based on query type
        evidence = await self._retrieve_by_strategy(
            user_id, query_analysis, original_query
        )

        # Cache results for structured queries (not for empty results)
        if evidence and query_type in ["who_is", "how_do_i_know", "relationship", "when", "event"]:
            self._cache.set(user_id, query_type, entities, evidence)

        return evidence

    async def _retrieve_by_strategy(
        self,
        user_id: str,
        query_analysis: Dict[str, Any],
        original_query: str,
        context_budget: int = 40,
    ) -> List[Dict[str, Any]]:
        """Execute broad evidence retrieval across all data sources.

        Broad retrieval strategy:
        - ALL queries get comprehensive retrieval (no query-type gating)
        - When entities are mentioned: use entity-specific queries
        - When no entities are mentioned: use recent-data helper methods
        - All strategies run in parallel for performance
        - Results are deduplicated and trimmed to context budget

        Args:
            user_id: User ID for data isolation
            query_analysis: Results from query analysis
            original_query: The original query text for semantic search
            context_budget: Maximum number of evidence items to return (30-50 recommended)

        Returns:
            List of evidence items (deduplicated, limited to context_budget)
        """
        import asyncio

        entities = query_analysis.get("entities", [])
        has_entities = len(entities) > 0

        # Build list of async tasks to run in parallel
        tasks: List[asyncio.Task[List[Dict[str, Any]]]] = []

        if has_entities:
            # Entity-specific retrieval strategies
            # Strategy 1: Entity lookups by name
            for entity_name in entities:
                tasks.append(
                    asyncio.create_task(
                        self._safe_lookup_entity(user_id, entity_name)
                    )
                )

            # Strategy 2: Relationship queries for each entity
            for entity_name in entities:
                tasks.append(
                    asyncio.create_task(
                        self._safe_query_relationships(
                            user_id, [entity_name], query_analysis.get("relationships", [])
                        )
                    )
                )

            # Strategy 3: Episode queries with entities
            tasks.append(
                asyncio.create_task(
                    self._safe_query_episodes(
                        user_id, entities, query_analysis.get("time_context")
                    )
                )
            )

            # Strategy 4: Semantic knowledge queries with entities
            tasks.append(
                asyncio.create_task(
                    self._safe_query_semantic_knowledge(user_id, entities)
                )
            )
        else:
            # Broad retrieval using recent-data helper methods
            # Strategy 1: Recent relationships
            tasks.append(
                asyncio.create_task(
                    self._safe_get_recent_relationships(user_id, limit=10)
                )
            )

            # Strategy 2: Recent episodes
            tasks.append(
                asyncio.create_task(
                    self._safe_get_recent_episodes(user_id, limit=10)
                )
            )

            # Strategy 3: Recent claims
            tasks.append(
                asyncio.create_task(
                    self._safe_get_recent_claims(user_id, limit=10)
                )
            )

        # Strategy 5: Vector semantic search (always run)
        tasks.append(
            asyncio.create_task(
                self._safe_semantic_search(user_id, original_query)
            )
        )

        # Execute all strategies in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Collect all evidence, ignoring failures
        evidence: List[Dict[str, Any]] = []
        for result in results:
            if isinstance(result, list):
                evidence.extend(result)
            # Exceptions are silently ignored (logged in safe_* methods)

        # Deduplicate and trim to context budget
        deduplicated = self._deduplicate_evidence(evidence)
        return deduplicated[:context_budget]

    async def _safe_lookup_entity(
        self,
        user_id: str,
        entity_name: str,
    ) -> List[Dict[str, Any]]:
        """Safely lookup entity, returning empty list on failure."""
        try:
            return await self.lookup_entity_by_name(user_id, entity_name)
        except Exception as e:
            logger.debug("entity_lookup_failed", entity=entity_name, error=str(e))
            return []

    async def _safe_query_relationships(
        self,
        user_id: str,
        entities: List[str],
        relationship_types: List[str],
    ) -> List[Dict[str, Any]]:
        """Safely query relationships, returning empty list on failure."""
        try:
            return await self.query_relationships(user_id, entities, relationship_types)
        except Exception as e:
            logger.debug("relationship_query_failed", entities=entities, error=str(e))
            return []

    async def _safe_query_episodes(
        self,
        user_id: str,
        entities: List[str],
        time_context: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Safely query episodes, returning empty list on failure."""
        try:
            return await self.query_episodes(user_id, entities, time_context)
        except Exception as e:
            logger.debug("episode_query_failed", entities=entities, error=str(e))
            return []

    async def _safe_query_semantic_knowledge(
        self,
        user_id: str,
        entities: List[str],
    ) -> List[Dict[str, Any]]:
        """Safely query semantic knowledge, returning empty list on failure."""
        try:
            return await self.query_semantic_knowledge(user_id, entities)
        except Exception as e:
            logger.debug("semantic_knowledge_query_failed", entities=entities, error=str(e))
            return []

    async def _safe_get_recent_relationships(
        self,
        user_id: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Safely get recent relationships, returning empty list on failure."""
        try:
            return await self._get_recent_relationships(user_id, limit)
        except Exception as e:
            logger.debug("recent_relationships_failed", error=str(e))
            return []

    async def _safe_get_recent_episodes(
        self,
        user_id: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Safely get recent episodes, returning empty list on failure."""
        try:
            return await self._get_recent_episodes(user_id, limit)
        except Exception as e:
            logger.debug("recent_episodes_failed", error=str(e))
            return []

    async def _safe_get_recent_claims(
        self,
        user_id: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Safely get recent claims, returning empty list on failure."""
        try:
            return await self._get_recent_claims(user_id, limit)
        except Exception as e:
            logger.debug("recent_claims_failed", error=str(e))
            return []

    async def _safe_semantic_search(
        self,
        user_id: str,
        query: str,
    ) -> List[Dict[str, Any]]:
        """Safely perform semantic search, returning empty list on failure."""
        try:
            return await self.semantic_search(user_id, query)
        except Exception as e:
            logger.debug("semantic_search_failed_safe", error=str(e))
            return []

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

    async def _get_recent_relationships(
        self,
        user_id: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Get recent relationships sorted by confidence score.

        Useful for broad retrieval when no specific entities are mentioned.

        Args:
            user_id: User ID for data isolation
            limit: Maximum number of relationships to return (default 5)

        Returns:
            List of relationship evidence sorted by confidence
        """
        if not self._graph or not self._graph.is_connected:
            return []

        cypher = """
        MATCH (rel:RelationshipRecord {user_id: $user_id})-[:RELATES_TO]->(person:PersonRecord {user_id: $user_id})
        RETURN 'User' as from_name,
               rel.relationship_type as relationship_type,
               rel as relationship,
               person.canonical_name as to_name,
               rel.id as from_id,
               person.id as to_id,
               rel.is_verified as is_verified,
               rel.user_provided as user_provided,
               COALESCE(rel.confidence, 0.8) as confidence_score
        ORDER BY confidence_score DESC
        LIMIT $limit
        """

        try:
            results = await self._graph.query(
                cypher,
                {"user_id": user_id, "limit": limit},
            )
        except Exception as e:
            logger.warning("failed_to_get_recent_relationships", error=str(e))
            return []

        evidence = []
        for result in results:
            from_name = result.get("from_name", "?")
            to_name = result.get("to_name", "?")
            rel_type = result.get("relationship_type", "RELATES_TO")
            is_verified = result.get("is_verified", False)
            user_provided = result.get("user_provided", False)
            confidence = 1.0 if user_provided else (0.95 if is_verified else 0.8)
            evidence.append({
                "type": "relationship",
                "source_type": "relationship",
                "source_id": f"{result.get('from_id', '')}-{rel_type}-{result.get('to_id', '')}",
                "from_name": from_name,
                "to_name": to_name,
                "relationship_type": rel_type,
                "data": result.get("relationship", {}),
                "confidence": confidence,
                "is_verified": is_verified,
                "user_provided": user_provided,
            })

        return evidence

    async def _get_recent_episodes(
        self,
        user_id: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Get recent episodes sorted by confidence score.

        Useful for broad retrieval when no specific entities are mentioned.

        Args:
            user_id: User ID for data isolation
            limit: Maximum number of episodes to return (default 5)

        Returns:
            List of episode evidence sorted by confidence
        """
        if not self._graph or not self._graph.is_connected:
            return []

        cypher = """
        MATCH (ep:EpisodeRecord {user_id: $user_id})
        RETURN ep {.*} as episode,
               COALESCE(ep.confidence, 0.85) as confidence_score
        ORDER BY confidence_score DESC
        LIMIT $limit
        """

        try:
            results = await self._graph.query(
                cypher,
                {"user_id": user_id, "limit": limit},
            )
        except Exception as e:
            logger.warning("failed_to_get_recent_episodes", error=str(e))
            return []

        evidence = []
        for result in results:
            episode = result.get("episode", {})
            if episode:
                evidence.append({
                    "type": "episode",
                    "source_type": "episode",
                    "source_id": episode.get("id", ""),
                    "summary": episode.get("summary", ""),
                    "timestamp": episode.get("occurred_at") or episode.get("timestamp"),
                    "episode_type": episode.get("event_type") or episode.get("episode_type", "unknown"),
                    "data": episode,
                    "confidence": result.get("confidence_score", 0.85),
                })

        return evidence

    async def _get_recent_claims(
        self,
        user_id: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Get recent claims sorted by confidence score.

        Useful for broad retrieval when no specific entities are mentioned.

        Args:
            user_id: User ID for data isolation
            limit: Maximum number of claims to return (default 5)

        Returns:
            List of claim evidence sorted by confidence
        """
        if not self._graph or not self._graph.is_connected:
            return []

        cypher = """
        MATCH (c:ClaimRecord {user_id: $user_id})
        RETURN c {.*} as claim,
               COALESCE(c.confidence, 0.5) as confidence_score
        ORDER BY confidence_score DESC
        LIMIT $limit
        """

        try:
            results = await self._graph.query(
                cypher,
                {"user_id": user_id, "limit": limit},
            )
        except Exception as e:
            logger.warning("failed_to_get_recent_claims", error=str(e))
            return []

        evidence = []
        for result in results:
            claim = result.get("claim", {})
            if claim:
                evidence.append({
                    "type": "claim",
                    "source_type": "claim",
                    "source_id": claim.get("id", ""),
                    "claim_text": claim.get("claim_text", ""),
                    "claim_type": claim.get("claim_type", "unknown"),
                    "confidence": result.get("confidence_score", 0.5),
                    "data": claim,
                })

        return evidence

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
