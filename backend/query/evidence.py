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
    ) -> List[Dict[str, Any]]:
        """Execute evidence retrieval strategies based on query analysis.

        Intent-based strategy matrix:
        - who_is: entity + relationships + episodes + semantic
        - how_do_i_know: entity + relationships + episodes
        - relationship: entity + relationships
        - when/event: entity + episodes
        - what_is/how: entity + semantic knowledge
        - general: entity + semantic search

        Args:
            user_id: User ID for data isolation
            query_analysis: Results from query analysis
            original_query: The original query text for semantic search

        Returns:
            List of evidence items
        """
        evidence: List[Dict[str, Any]] = []
        query_type = query_analysis.get("query_type", "general")
        entities = query_analysis.get("entities", [])

        # Strategy 1: Entity lookups by name (always executed if entities present)
        for entity_name in entities:
            entity_results = await self.lookup_entity_by_name(user_id, entity_name)
            evidence.extend(entity_results)

        # Strategy 2: Relationship queries based on intent
        if query_type in ["who_is", "how_do_i_know", "relationship"] or query_analysis.get("relationships"):
            for entity_name in entities:
                rel_results = await self.query_relationships(
                    user_id, [entity_name], query_analysis.get("relationships", [])
                )
                evidence.extend(rel_results)

        # Strategy 3: Episode/event queries based on intent or time context
        if query_type in ["who_is", "how_do_i_know", "when", "event"] or query_analysis.get("time_context"):
            episode_results = await self.query_episodes(
                user_id, entities, query_analysis.get("time_context")
            )
            evidence.extend(episode_results)

        # Strategy 4: Semantic knowledge queries based on intent
        if query_type in ["who_is", "what_is", "how"]:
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
        """Look up an entity by name and enrich with evidence content.

        Uses Neo4j for graph lookup with Storage fallback when Neo4j
        returns empty results.
        """
        entities = await graph_queries.lookup_entity_by_name(
            self._graph, user_id, entity_name
        )

        # Enrich entities with actual evidence content from Storage
        for entity in entities:
            await self._enrich_entity_with_evidence(user_id, entity)

        # Storage fallback: if Neo4j returned nothing, check Storage
        if not entities:
            entities = await self._storage_fallback_entity_lookup(user_id, entity_name)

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
        """Query relationships between entities.

        Uses Neo4j for graph queries with Storage fallback when Neo4j
        returns empty results.
        """
        results = await graph_queries.query_relationships(
            self._graph, user_id, entities, relationship_types
        )

        # Storage fallback: if Neo4j returned nothing, check Storage
        if not results and entities:
            results = await self._storage_fallback_relationships(user_id, entities)

        return results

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

    async def _storage_fallback_entity_lookup(
        self,
        user_id: str,
        entity_name: str,
    ) -> List[Dict[str, Any]]:
        """Fallback: Look up entities from Storage when Neo4j returns empty."""
        try:
            user_uuid = UUID(user_id)
            all_persons = await self._memory_service.list_persons(user_uuid)
            name_lower = entity_name.lower()

            entities = []
            for person in all_persons:
                if name_lower in (person.canonical_name or "").lower():
                    entity_data: Dict[str, Any] = {
                        "id": person.id,
                        "canonical_name": person.canonical_name,
                        "current_company": person.current_company,
                        "current_title": person.current_title,
                        "confidence": person.confidence,
                    }

                    # Include relationship data from Storage
                    rels = await self._memory_service.get_relationships_for_person(
                        user_uuid, person.id
                    )
                    if rels:
                        rel = rels[0]
                        entity_data["relationship_type"] = rel.relationship_type.value
                        entity_data["relationship_verified"] = rel.is_verified

                    entity: Dict[str, Any] = {
                        "type": "entity",
                        "source_type": "entity",
                        "source_id": person.id,
                        "name": person.canonical_name,
                        "entity_type": "person",
                        "entity_id": person.id,
                        "data": entity_data,
                        "confidence": person.confidence or 0.9,
                    }

                    await self._enrich_entity_with_evidence(user_id, entity)
                    entities.append(entity)

            if entities:
                logger.info(
                    "storage_fallback_found_entities",
                    count=len(entities),
                    entity_name=entity_name,
                )
            return entities
        except Exception as e:
            logger.warning("storage_fallback_entity_lookup_failed", error=str(e))
            return []

    async def _storage_fallback_relationships(
        self,
        user_id: str,
        entities: List[str],
    ) -> List[Dict[str, Any]]:
        """Fallback: Read relationships from Storage when Neo4j returns empty."""
        try:
            user_uuid = UUID(user_id)
            all_persons = await self._memory_service.list_persons(user_uuid)
            evidence: List[Dict[str, Any]] = []

            for entity_name in entities:
                name_lower = entity_name.lower()
                matching = [
                    p for p in all_persons
                    if name_lower in (p.canonical_name or "").lower()
                ]

                for person in matching:
                    rels = await self._memory_service.get_relationships_for_person(
                        user_uuid, person.id
                    )
                    for rel in rels:
                        evidence.append({
                            "type": "relationship",
                            "source_type": "relationship",
                            "source_id": f"{rel.id}-{rel.relationship_type.value}-{person.id}",
                            "from_name": "User",
                            "to_name": person.canonical_name,
                            "relationship_type": rel.relationship_type.value,
                            "data": {
                                "relationship_type": rel.relationship_type.value,
                                "notes": rel.notes,
                            },
                            "confidence": 1.0 if rel.is_verified else 0.8,
                            "is_verified": rel.is_verified,
                            "user_provided": False,
                        })

            if evidence:
                logger.info(
                    "storage_fallback_found_relationships",
                    count=len(evidence),
                )
            return evidence
        except Exception as e:
            logger.warning("storage_fallback_relationships_failed", error=str(e))
            return []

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
