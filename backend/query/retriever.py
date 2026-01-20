"""Retrieval orchestrator for evidence-backed query responses.

Provides the RetrievalOrchestrator class for:
- Analyzing user queries to understand intent
- Retrieving relevant evidence from Neo4j graph via MemoryService
- Generating responses with proper citations
- Specialized queries like "who is X"
"""

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.graph.service import Neo4jService
from backend.memory.service import MemoryService, get_memory_service
from backend.storage.interface import StorageService, get_storage_service

logger = logging.getLogger(__name__)


# ==============================================================================
# Data Classes
# ==============================================================================


@dataclass
class Citation:
    """A citation to a source that supports part of the response.

    Attributes:
        source_type: Type of source (email, calendar, note, entity, episode)
        source_id: Unique identifier of the source (URN or ID)
        excerpt: Relevant excerpt from the source
        confidence: Confidence score (0.0 to 1.0) for this citation
    """

    source_type: str
    source_id: str
    excerpt: str
    confidence: float = 0.0


@dataclass
class QueryResult:
    """Result of a query with answer and citations.

    Attributes:
        answer: The generated response text
        citations: List of citations supporting the answer
        entities_mentioned: List of entity IDs mentioned in the response
        confidence: Overall confidence score (0.0 to 1.0)
    """

    answer: str
    citations: List[Citation] = field(default_factory=list)
    entities_mentioned: List[str] = field(default_factory=list)
    confidence: float = 0.0


# ==============================================================================
# Prompts
# ==============================================================================


QUERY_UNDERSTANDING_PROMPT = """You are a query analysis system for a personal knowledge graph.
Analyze the user's query and extract structured information about their intent.

Given the query, identify:
1. query_type: One of "who_is", "what_is", "when", "where", "how", "relationship", "event", "general"
2. entities: Names of people, places, or things mentioned
3. relationships: Any relationships being asked about (e.g., "works with", "is friends with")
4. time_context: Any temporal references (e.g., "last week", "in 2023")
5. needs_semantic_search: Whether the query requires semantic/vector search (true/false)

Respond with valid JSON only, no other text:
{{
  "query_type": "string",
  "entities": ["list of entity names"],
  "relationships": ["list of relationship types"],
  "time_context": "string or null",
  "needs_semantic_search": boolean
}}

User query: {query}"""


RESPONSE_GENERATION_PROMPT = """You are a helpful assistant with access to a personal knowledge graph.
Generate a response to the user's query based on the retrieved evidence.

IMPORTANT RULES:
1. Only include information that is supported by the evidence provided
2. If you don't have enough evidence, say so clearly
3. Reference specific evidence when making claims
4. Be concise and helpful
5. Never make up information not in the evidence

Retrieved Evidence:
{evidence}

User Query: {query}

Generate a helpful response with references to the evidence. If evidence is insufficient,
explain what information is available and what is missing."""


# ==============================================================================
# Retrieval Orchestrator
# ==============================================================================


class RetrievalOrchestrator:
    """Orchestrates query understanding, evidence retrieval, and response generation.

    Uses MemoryService for semantic search and memory access, Neo4j for graph queries,
    and LLM for query analysis and response generation.
    """

    def __init__(
        self,
        llm: Optional[LLMProvider] = None,
        graph: Optional[Neo4jService] = None,
        storage: Optional[StorageService] = None,
        memory_service: Optional[MemoryService] = None,
    ):
        """Initialize the retrieval orchestrator.

        Args:
            llm: LLM provider for query analysis and response generation.
                 If None, initialized lazily on first use.
            graph: Neo4j service for graph queries.
                   If None, initialized lazily on first use.
            storage: Storage service for memory record access.
                     If None, initialized lazily on first use.
            memory_service: MemoryService for unified memory operations.
                           If None, initialized lazily on first use.
                           This is the preferred interface for semantic search.
        """
        self._llm = llm
        self._graph = graph
        self._storage = storage
        self._memory_service = memory_service

    @property
    def llm(self) -> LLMProvider:
        """Get the LLM provider, initializing if needed."""
        if self._llm is None:
            self._llm = get_llm_provider()
        return self._llm

    @property
    def graph(self) -> Optional[Neo4jService]:
        """Get the graph service, initializing if needed."""
        if self._graph is None:
            self._graph = Neo4jService()
        return self._graph

    @property
    def storage(self) -> StorageService:
        """Get the storage service, initializing if needed."""
        if self._storage is None:
            self._storage = get_storage_service()
        return self._storage

    @property
    def memory_service(self) -> MemoryService:
        """Get the memory service, initializing if needed."""
        if self._memory_service is None:
            self._memory_service = get_memory_service(
                storage=self.storage,
                graph=self.graph,
            )
        return self._memory_service

    async def query(
        self,
        user_id: Union[str, UUID],
        query: str,
    ) -> QueryResult:
        """Process a user query and return an evidence-backed response.

        Args:
            user_id: The user's ID for data isolation
            query: The natural language query from the user

        Returns:
            QueryResult with answer, citations, and confidence
        """
        user_id_str = str(user_id)

        # Step 1: Analyze the query to understand intent
        query_analysis = await self._analyze_query(query)
        logger.debug(f"Query analysis: {query_analysis}")

        # Step 2: Retrieve relevant evidence from the graph
        evidence = await self._retrieve_evidence(user_id_str, query_analysis, query)
        logger.debug(f"Retrieved {len(evidence)} evidence items")

        # Step 3: Generate response with citations
        result = await self._generate_response(query, evidence)

        return result

    async def _analyze_query(self, query: str) -> Dict[str, Any]:
        """Analyze a query to understand its intent and extract key information.

        Args:
            query: The natural language query

        Returns:
            Dictionary with query analysis results including:
            - query_type: Type of query (who_is, what_is, when, where, how, relationship, event, general)
            - entities: List of entity names mentioned
            - relationships: List of relationship types being asked about
            - time_context: Any temporal references
            - needs_semantic_search: Whether vector search is needed
        """
        prompt = QUERY_UNDERSTANDING_PROMPT.format(query=query)

        try:
            response = await self.llm.generate(
                prompt=prompt,
                temperature=0.1,  # Low temperature for consistent structured output
                max_tokens=500,
            )

            # Parse JSON response - strip markdown code blocks if present
            response = response.strip()
            if response.startswith("```"):
                lines = response.split("\n")
                # Remove first line and last line if it's a code block marker
                if lines[-1].strip() == "```":
                    response = "\n".join(lines[1:-1])
                else:
                    response = "\n".join(lines[1:])
                response = response.strip()

            analysis = json.loads(response)
            return analysis

        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse query analysis: {e}")
            # Return default analysis on failure
            return {
                "query_type": "general",
                "entities": [],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": True,
            }

    async def _retrieve_evidence(
        self,
        user_id: str,
        query_analysis: Dict[str, Any],
        original_query: str,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant evidence from the knowledge graph.

        Uses multiple strategies based on query analysis:
        - Entity lookups by name
        - Relationship queries
        - Episode/event queries
        - Semantic knowledge queries
        - Vector semantic search fallback

        Args:
            user_id: User ID for data isolation
            query_analysis: Results from query analysis
            original_query: The original query text for semantic search

        Returns:
            List of evidence items with source information
        """
        evidence: List[Dict[str, Any]] = []

        # Ensure graph is connected
        if self.graph is None or not self.graph.is_connected:
            try:
                if self.graph:
                    await self.graph.connect()
            except Exception as e:
                logger.warning(f"Failed to connect to Neo4j: {e}")
                return evidence

        if self.graph is None or not self.graph.is_connected:
            logger.warning("Neo4j not connected, no evidence retrieved")
            return evidence

        # Strategy 1: Entity lookups by name
        entities = query_analysis.get("entities", [])
        for entity_name in entities:
            entity_results = await self._lookup_entity_by_name(user_id, entity_name)
            evidence.extend(entity_results)

        # Strategy 2: Relationship queries
        if query_analysis.get("relationships") or query_analysis.get("query_type") == "relationship":
            for entity_name in entities:
                rel_results = await self._query_relationships(
                    user_id, [entity_name], query_analysis.get("relationships", [])
                )
                evidence.extend(rel_results)

        # Strategy 3: Episode/event queries
        if query_analysis.get("query_type") in ["when", "event"]:
            episode_results = await self._query_episodes(
                user_id, entities, query_analysis.get("time_context")
            )
            evidence.extend(episode_results)

        # Strategy 4: Semantic knowledge queries
        if query_analysis.get("query_type") in ["what_is", "how"]:
            semantic_results = await self._query_semantic_knowledge(user_id, entities)
            evidence.extend(semantic_results)

        # Strategy 5: Vector semantic search fallback
        if query_analysis.get("needs_semantic_search", True) or not evidence:
            semantic_results = await self._semantic_search(user_id, original_query)
            evidence.extend(semantic_results)

        # Deduplicate evidence by source_id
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

    async def _lookup_entity_by_name(
        self,
        user_id: str,
        entity_name: str,
    ) -> List[Dict[str, Any]]:
        """Look up an entity by name.

        Args:
            user_id: User ID for data isolation
            entity_name: Name to search for

        Returns:
            List of matching entity evidence
        """
        if not self.graph or not self.graph.is_connected:
            return []

        # Case-insensitive name search across Entity and PersonRecord nodes
        cypher = """
        MATCH (e {user_id: $user_id})
        WHERE (e:Entity OR e:PersonRecord)
          AND (toLower(e.canonical_name) CONTAINS toLower($name)
               OR toLower(e.name) CONTAINS toLower($name))
        OPTIONAL MATCH (e)-[:PARTICIPATED_IN]->(ep:Episode)
        WITH e, collect(DISTINCT ep {.id, .summary, .occurred_at})[0..5] as episodes
        RETURN e {.*, episodes: episodes} as entity
        LIMIT 10
        """

        results = await self.graph.query(
            cypher,
            {"user_id": user_id, "name": entity_name},
        )

        evidence = []
        for result in results:
            entity = result.get("entity", {})
            if entity:
                evidence.append({
                    "type": "entity",
                    "source_type": "entity",
                    "source_id": entity.get("id", ""),
                    "name": entity.get("canonical_name") or entity.get("name", ""),
                    "entity_type": entity.get("entity_type", "unknown"),
                    "entity_id": entity.get("id", ""),
                    "data": entity,
                    "confidence": entity.get("confidence", 0.9),
                })

        return evidence

    async def _query_relationships(
        self,
        user_id: str,
        entities: List[str],
        relationship_types: List[str],
    ) -> List[Dict[str, Any]]:
        """Query relationships between entities.

        Args:
            user_id: User ID for data isolation
            entities: List of entity names to search
            relationship_types: Types of relationships to find

        Returns:
            List of relationship evidence
        """
        if not entities or not self.graph or not self.graph.is_connected:
            return []

        # Query for relationships involving any of the named entities (Entity or PersonRecord)
        cypher = """
        MATCH (e1 {user_id: $user_id})-[r]->(e2 {user_id: $user_id})
        WHERE (e1:Entity OR e1:PersonRecord)
          AND (e2:Entity OR e2:PersonRecord)
          AND ((toLower(e1.canonical_name) IN $names OR toLower(e1.name) IN $names)
               OR (toLower(e2.canonical_name) IN $names OR toLower(e2.name) IN $names))
        RETURN e1.canonical_name as from_name,
               type(r) as relationship_type,
               r as relationship,
               e2.canonical_name as to_name,
               e1.id as from_id,
               e2.id as to_id
        LIMIT 20
        """

        names_lower = [name.lower() for name in entities]
        results = await self.graph.query(
            cypher,
            {"user_id": user_id, "names": names_lower},
        )

        evidence = []
        for result in results:
            from_name = result.get("from_name", "?")
            to_name = result.get("to_name", "?")
            rel_type = result.get("relationship_type", "RELATES_TO")
            evidence.append({
                "type": "relationship",
                "source_type": "relationship",
                "source_id": f"{result.get('from_id', '')}-{rel_type}-{result.get('to_id', '')}",
                "from_name": from_name,
                "to_name": to_name,
                "relationship_type": rel_type,
                "data": result.get("relationship", {}),
                "confidence": 0.8,
            })

        return evidence

    async def _query_episodes(
        self,
        user_id: str,
        entities: List[str],
        time_context: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Query episodes/events related to entities.

        Args:
            user_id: User ID for data isolation
            entities: List of entity names to search
            time_context: Optional time filter context

        Returns:
            List of episode evidence
        """
        if not self.graph or not self.graph.is_connected:
            return []

        # Query for episodes involving named entities (Entity or PersonRecord)
        if entities:
            cypher = """
            MATCH (e {user_id: $user_id})-[:PARTICIPATED_IN]->(ep:Episode)
            WHERE (e:Entity OR e:PersonRecord)
              AND (toLower(e.canonical_name) IN $names
                   OR toLower(e.name) IN $names)
            RETURN ep {.*} as episode
            ORDER BY ep.occurred_at DESC
            LIMIT 10
            """
            names_lower = [name.lower() for name in entities]
            results = await self.graph.query(
                cypher,
                {"user_id": user_id, "names": names_lower},
            )
        else:
            # Get recent episodes without entity filter
            cypher = """
            MATCH (ep:Episode {user_id: $user_id})
            RETURN ep {.*} as episode
            ORDER BY ep.occurred_at DESC
            LIMIT 10
            """
            results = await self.graph.query(cypher, {"user_id": user_id})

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
                    "confidence": 0.85,
                })

        return evidence

    async def _query_semantic_knowledge(
        self,
        user_id: str,
        entities: List[str],
    ) -> List[Dict[str, Any]]:
        """Query semantic knowledge records (claims).

        Args:
            user_id: User ID for data isolation
            entities: List of entity names to search

        Returns:
            List of semantic knowledge evidence
        """
        if not self.graph or not self.graph.is_connected:
            return []

        # Query for claims related to entities
        if entities:
            cypher = """
            MATCH (c:ClaimRecord {user_id: $user_id})
            WHERE ANY(name IN $names WHERE toLower(c.claim_text) CONTAINS toLower(name))
            RETURN c {.*} as claim
            ORDER BY c.confidence DESC
            LIMIT 10
            """
            results = await self.graph.query(
                cypher,
                {"user_id": user_id, "names": entities},
            )
        else:
            # Get high-confidence claims without entity filter
            cypher = """
            MATCH (c:ClaimRecord {user_id: $user_id})
            WHERE c.confidence > 0.7
            RETURN c {.*} as claim
            ORDER BY c.confidence DESC
            LIMIT 10
            """
            results = await self.graph.query(cypher, {"user_id": user_id})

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
                    "confidence": claim.get("confidence", 0.5),
                    "data": claim,
                })

        return evidence

    async def _semantic_search(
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
            Returns empty list with logged warning if Neo4j unavailable.
        """
        try:
            # Generate embedding for the query
            embedding = await self.llm.embed(query)

            # Use MemoryService for semantic search (handles Neo4j unavailability)
            user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
            results = await self.memory_service.semantic_search(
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
            logger.warning(f"Semantic search failed: {e}")
            return []

    async def _generate_response(
        self,
        query: str,
        evidence: List[Dict[str, Any]],
    ) -> QueryResult:
        """Generate a response based on retrieved evidence.

        Args:
            query: The original user query
            evidence: List of evidence items

        Returns:
            QueryResult with answer and citations
        """
        if not evidence:
            return QueryResult(
                answer="I don't have enough information to answer that question. "
                       "Could you provide more details or ask about something else?",
                citations=[],
                entities_mentioned=[],
                confidence=0.0,
            )

        # Format evidence for the prompt
        formatted_evidence = self._format_evidence_for_prompt(evidence)

        # Generate response using LLM
        prompt = RESPONSE_GENERATION_PROMPT.format(
            evidence=formatted_evidence,
            query=query,
        )

        try:
            response = await self.llm.generate(
                prompt=prompt,
                temperature=0.3,  # Moderate temperature for helpful but factual responses
                max_tokens=1500,
            )

            # Build citations from evidence
            citations = self._build_citations(evidence)

            # Extract mentioned entity IDs
            entities_mentioned = [
                item.get("source_id", item.get("entity_id", ""))
                for item in evidence
                if item.get("type") in ("entity", "person")
            ]

            # Calculate overall confidence
            confidences = [item.get("confidence", 0.5) for item in evidence]
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

            return QueryResult(
                answer=response,
                citations=citations,
                entities_mentioned=entities_mentioned,
                confidence=avg_confidence,
            )

        except Exception as e:
            logger.error(f"Response generation failed: {e}")
            return QueryResult(
                answer="I encountered an error while generating a response. Please try again.",
                citations=[],
                entities_mentioned=[],
                confidence=0.0,
            )

    def _format_evidence_for_prompt(
        self,
        evidence: List[Dict[str, Any]],
    ) -> str:
        """Format evidence items for inclusion in the LLM prompt.

        Args:
            evidence: List of evidence items

        Returns:
            Formatted string representation of evidence
        """
        formatted_parts = []

        for i, item in enumerate(evidence, 1):
            source_type = item.get("type", item.get("source_type", "unknown"))
            source_id = item.get("source_id", item.get("entity_id", ""))

            if source_type in ("entity", "person"):
                name = item.get("name", "Unknown")
                entity_type = item.get("entity_type", "unknown")
                episodes = item.get("data", {}).get("episodes", [])
                episode_info = ""
                if episodes:
                    episode_summaries = [
                        ep.get("summary", "") for ep in episodes if ep.get("summary")
                    ]
                    if episode_summaries:
                        episode_info = f"\n   Related events: {'; '.join(episode_summaries[:3])}"
                formatted_parts.append(
                    f"[{i}] Entity: {name} (type: {entity_type}){episode_info}\n"
                    f"   Source ID: {source_id}"
                )

            elif source_type == "relationship":
                from_entity = item.get("from_name", "?")
                to_entity = item.get("to_name", "?")
                rel_type = item.get("relationship_type", "RELATES_TO")
                formatted_parts.append(
                    f"[{i}] Relationship: {from_entity} --[{rel_type}]--> {to_entity}"
                )

            elif source_type == "episode":
                summary = item.get("summary", "No summary")
                timestamp = item.get("timestamp", "Unknown time")
                episode_type = item.get("episode_type", "event")
                formatted_parts.append(
                    f"[{i}] Event ({episode_type}): {summary}\n"
                    f"   When: {timestamp}\n"
                    f"   Source ID: {source_id}"
                )

            elif source_type == "claim":
                claim_text = item.get("claim_text", "No claim text")
                confidence = item.get("confidence", 0.0)
                formatted_parts.append(
                    f"[{i}] Claim: {claim_text}\n"
                    f"   Confidence: {confidence:.2f}\n"
                    f"   Source ID: {source_id}"
                )

            elif source_type == "semantic_match":
                name = item.get("name", "Unknown")
                score = item.get("score", 0.0)
                formatted_parts.append(
                    f"[{i}] Semantic Match: {name} (similarity: {score:.2f})\n"
                    f"   Source ID: {source_id}"
                )

            else:
                # Generic fallback
                formatted_parts.append(
                    f"[{i}] {source_type}: {json.dumps(item.get('data', item), default=str)[:200]}"
                )

        return "\n\n".join(formatted_parts)

    def _build_citations(
        self,
        evidence: List[Dict[str, Any]],
    ) -> List[Citation]:
        """Build Citation objects from evidence items.

        Args:
            evidence: List of evidence items

        Returns:
            List of Citation objects
        """
        citations = []

        for item in evidence:
            source_type = item.get("type", item.get("source_type", "unknown"))
            source_id = item.get("source_id", item.get("entity_id", ""))
            confidence = item.get("confidence", 0.5)

            # Build excerpt based on source type
            if source_type in ("entity", "person"):
                excerpt = f"Entity: {item.get('name', 'Unknown')} ({item.get('entity_type', 'unknown')})"
            elif source_type == "relationship":
                excerpt = f"{item.get('from_name', '?')} --[{item.get('relationship_type', 'RELATES_TO')}]--> {item.get('to_name', '?')}"
            elif source_type == "episode":
                excerpt = item.get("summary", "Event")
            elif source_type == "claim":
                excerpt = item.get("claim_text", "Claim")
            elif source_type == "semantic_match":
                excerpt = f"Similar: {item.get('name', 'Match')}"
            else:
                excerpt = str(item.get("data", item))[:200]

            citations.append(Citation(
                source_type=source_type,
                source_id=source_id,
                excerpt=excerpt,
                confidence=confidence,
            ))

        return citations

    async def who_is(
        self,
        user_id: Union[str, UUID],
        person_name: str,
    ) -> QueryResult:
        """Specialized query for "who is X" questions.

        Provides detailed information about a person including:
        - Basic entity information
        - Relationships to other entities
        - Recent episodes/events involving them

        Args:
            user_id: User ID for data isolation
            person_name: Name of the person to look up

        Returns:
            QueryResult with person information
        """
        user_id_str = str(user_id)

        # Ensure graph is connected
        if self.graph is None or not self.graph.is_connected:
            try:
                if self.graph:
                    await self.graph.connect()
            except Exception as e:
                logger.warning(f"Failed to connect to Neo4j: {e}")
                return QueryResult(
                    answer=f"Unable to look up information about {person_name}.",
                    citations=[],
                    entities_mentioned=[],
                    confidence=0.0,
                )

        if self.graph is None or not self.graph.is_connected:
            return QueryResult(
                answer="Graph service not available.",
                citations=[],
                entities_mentioned=[],
                confidence=0.0,
            )

        evidence: List[Dict[str, Any]] = []

        # Get the person entity with episodes
        entity_results = await self._lookup_entity_by_name(user_id_str, person_name)
        evidence.extend(entity_results)

        # Get relationships involving this person
        rel_results = await self._query_relationships(
            user_id_str, [person_name], []
        )
        evidence.extend(rel_results)

        # Get recent episodes involving this person
        episode_results = await self._query_episodes(user_id_str, [person_name])
        evidence.extend(episode_results)

        # Get any claims about this person
        claim_results = await self._query_semantic_knowledge(user_id_str, [person_name])
        evidence.extend(claim_results)

        # Generate response using the collected evidence
        return await self._generate_response(f"Who is {person_name}?", evidence)

    async def how_do_i_know(
        self,
        user_id: Union[str, UUID],
        person_name: str,
    ) -> QueryResult:
        """Specialized query for "How do I know X?" questions.

        Focuses on relationships and first interactions with a person.

        Args:
            user_id: User ID for data isolation
            person_name: Name of the person to look up

        Returns:
            QueryResult with relationship information
        """
        user_id_str = str(user_id)

        # Ensure graph is connected
        if self.graph is None or not self.graph.is_connected:
            try:
                if self.graph:
                    await self.graph.connect()
            except Exception as e:
                logger.warning(f"Failed to connect to Neo4j: {e}")
                return QueryResult(
                    answer=f"Unable to look up relationship information for {person_name}.",
                    citations=[],
                    entities_mentioned=[],
                    confidence=0.0,
                )

        if self.graph is None or not self.graph.is_connected:
            return QueryResult(
                answer="Graph service not available.",
                citations=[],
                entities_mentioned=[],
                confidence=0.0,
            )

        evidence: List[Dict[str, Any]] = []

        # Get the person entity
        entity_results = await self._lookup_entity_by_name(user_id_str, person_name)
        evidence.extend(entity_results)

        # Focus on relationships for this query
        rel_results = await self._query_relationships(
            user_id_str, [person_name], []
        )
        evidence.extend(rel_results)

        # Get episodes that might show how they met
        episode_results = await self._query_episodes(user_id_str, [person_name])
        evidence.extend(episode_results)

        # Generate response using the collected evidence
        return await self._generate_response(f"How do I know {person_name}?", evidence)
