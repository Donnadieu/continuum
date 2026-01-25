"""Retrieval orchestrator for evidence-backed query responses.

Provides the RetrievalOrchestrator class for:
- Analyzing user queries to understand intent
- Retrieving relevant evidence from Neo4j graph via MemoryService
- Generating responses with proper citations
- Specialized queries like "who is X" and "who am I"

This module serves as the main orchestrator, delegating to:
- analysis.py: Query understanding and intent extraction
- evidence.py: Evidence retrieval from the knowledge graph
- response.py: Response generation with citations
"""

import re
import structlog
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.graph.service import Neo4jService
from backend.memory.service import MemoryService, get_memory_service
from backend.storage.interface import StorageService, get_storage_service

from backend.query.analysis import QueryAnalyzer
from backend.query.evidence import EvidenceRetriever
from backend.query.response import Citation, QueryResult, ResponseGenerator, UserContext

logger = structlog.get_logger(__name__)


# Re-export data classes for backward compatibility
__all__ = ["Citation", "QueryResult", "RetrievalOrchestrator", "UserContext", "is_self_referential_query"]


# ==============================================================================
# Self-Referential Query Detection
# ==============================================================================

# Patterns that indicate the user is asking about themselves
# Pre-compiled at module load time for performance
_SELF_REFERENTIAL_PATTERNS = [
    r"^\s*who\s+am\s+i\s*\??$",
    r"^\s*tell\s+me\s+about\s+myself\s*\??$",
    r"^\s*what\s+do\s+you\s+know\s+about\s+me\s*\??$",
    r"^\s*what\s+do\s+you\s+know\s+about\s+myself\s*\??$",
    r"^\s*describe\s+me\s*\??$",
    r"^\s*who\s+do\s+you\s+think\s+i\s+am\s*\??$",
    r"^\s*what\s+can\s+you\s+tell\s+me\s+about\s+myself\s*\??$",
    r"^\s*what\s+information\s+do\s+you\s+have\s+about\s+me\s*\??$",
    r"^\s*what\s+am\s+i\s+like\s*\??$",
    r"^\s*summarize\s+what\s+you\s+know\s+about\s+me\s*\??$",
]

# Pre-compile patterns at module load time for better performance
SELF_REFERENTIAL_COMPILED = [re.compile(p) for p in _SELF_REFERENTIAL_PATTERNS]


def is_self_referential_query(query: str) -> bool:
    """Check if a query is asking about the user themselves.

    Detects patterns like:
    - "who am I?"
    - "tell me about myself"
    - "what do you know about me?"

    Args:
        query: The user's query string

    Returns:
        True if the query is self-referential, False otherwise
    """
    query_lower = query.lower().strip()
    for pattern in SELF_REFERENTIAL_COMPILED:
        if pattern.match(query_lower):
            return True
    return False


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
        self._analyzer: Optional[QueryAnalyzer] = None
        self._evidence_retriever: Optional[EvidenceRetriever] = None
        self._response_generator: Optional[ResponseGenerator] = None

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

    @property
    def analyzer(self) -> QueryAnalyzer:
        """Get the query analyzer, initializing if needed."""
        if self._analyzer is None:
            self._analyzer = QueryAnalyzer(self.llm)
        return self._analyzer

    @property
    def evidence_retriever(self) -> EvidenceRetriever:
        """Get the evidence retriever, initializing if needed."""
        if self._evidence_retriever is None:
            self._evidence_retriever = EvidenceRetriever(
                graph=self.graph,
                memory_service=self.memory_service,
                llm=self.llm,
            )
        return self._evidence_retriever

    @property
    def response_generator(self) -> ResponseGenerator:
        """Get the response generator, initializing if needed."""
        if self._response_generator is None:
            self._response_generator = ResponseGenerator(self.llm)
        return self._response_generator

    async def _ensure_graph_connected(self, context: str) -> QueryResult | None:
        """Ensure graph is connected, returning error result if not.

        Args:
            context: Description of what was being looked up (for error message)

        Returns:
            None if graph is connected, QueryResult with error if not
        """
        if self.graph is None or not self.graph.is_connected:
            try:
                if self.graph:
                    await self.graph.connect()
            except Exception as e:
                logger.warning("failed_to_connect_to_neo4j", error=str(e))
                return QueryResult(
                    answer=f"Unable to look up {context}.",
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
        return None

    async def query(
        self,
        user_id: Union[str, UUID],
        query: str,
        user_context: Optional[UserContext] = None,
    ) -> QueryResult:
        """Process a user query and return an evidence-backed response.

        Args:
            user_id: The user's ID for data isolation
            query: The natural language query from the user
            user_context: Optional user context for personalized responses

        Returns:
            QueryResult with answer, citations, and confidence
        """
        user_id_str = str(user_id)

        # Step 1: Analyze the query to understand intent
        query_analysis = await self.analyzer.analyze(query)
        logger.debug("query_analysis_complete", analysis=query_analysis)

        # Step 2: Retrieve relevant evidence from the graph
        evidence = await self.evidence_retriever.retrieve(
            user_id_str, query_analysis, query
        )
        logger.debug("evidence_retrieved", count=len(evidence))

        # Step 3: Generate response with citations, including user context for personalization
        result = await self.response_generator.generate(query, evidence, user_context)

        return result

    async def who_is(
        self,
        user_id: Union[str, UUID],
        person_name: str,
        user_context: Optional[UserContext] = None,
    ) -> QueryResult:
        """Specialized query for "who is X" questions.

        Provides detailed information about a person including:
        - Basic entity information
        - Relationships to other entities
        - Recent episodes/events involving them

        Args:
            user_id: User ID for data isolation
            person_name: Name of the person to look up
            user_context: Optional user context for personalized responses

        Returns:
            QueryResult with person information
        """
        user_id_str = str(user_id)

        error_result = await self._ensure_graph_connected(f"information about {person_name}")
        if error_result:
            return error_result

        evidence: List[Dict[str, Any]] = []

        # Get the person entity with episodes
        entity_results = await self.evidence_retriever.lookup_entity_by_name(
            user_id_str, person_name
        )
        evidence.extend(entity_results)

        # Get relationships involving this person
        rel_results = await self.evidence_retriever.query_relationships(
            user_id_str, [person_name], []
        )
        evidence.extend(rel_results)

        # Get recent episodes involving this person
        episode_results = await self.evidence_retriever.query_episodes(
            user_id_str, [person_name]
        )
        evidence.extend(episode_results)

        # Get any claims about this person
        claim_results = await self.evidence_retriever.query_semantic_knowledge(
            user_id_str, [person_name]
        )
        evidence.extend(claim_results)

        # Generate response using the collected evidence, with personalization
        return await self.response_generator.generate(
            f"Who is {person_name}?", evidence, user_context
        )

    async def how_do_i_know(
        self,
        user_id: Union[str, UUID],
        person_name: str,
        user_context: Optional[UserContext] = None,
    ) -> QueryResult:
        """Specialized query for "How do I know X?" questions.

        Focuses on relationships and first interactions with a person.

        Args:
            user_id: User ID for data isolation
            person_name: Name of the person to look up
            user_context: Optional user context for personalized responses

        Returns:
            QueryResult with relationship information
        """
        user_id_str = str(user_id)

        error_result = await self._ensure_graph_connected(f"relationship information for {person_name}")
        if error_result:
            return error_result

        evidence: List[Dict[str, Any]] = []

        # Get the person entity
        entity_results = await self.evidence_retriever.lookup_entity_by_name(
            user_id_str, person_name
        )
        evidence.extend(entity_results)

        # Focus on relationships for this query
        rel_results = await self.evidence_retriever.query_relationships(
            user_id_str, [person_name], []
        )
        evidence.extend(rel_results)

        # Get episodes that might show how they met
        episode_results = await self.evidence_retriever.query_episodes(
            user_id_str, [person_name]
        )
        evidence.extend(episode_results)

        # Generate response using the collected evidence, with personalization
        return await self.response_generator.generate(
            f"How do I know {person_name}?", evidence, user_context
        )

    async def who_am_i(
        self,
        display_name: Optional[str] = None,
        email: Optional[str] = None,
        profession: Optional[str] = None,
        location: Optional[str] = None,
        about: Optional[str] = None,
    ) -> QueryResult:
        """Specialized query for self-referential questions like "who am I?"

        Returns personalized information about the current user based on their
        profile data stored in the database.

        Args:
            display_name: User's display name
            email: User's email address
            profession: User's profession/job title
            location: User's location
            about: User's about/bio text

        Returns:
            QueryResult with personalized user information
        """
        # Build user profile context
        profile_parts = []
        if display_name:
            profile_parts.append(f"Your name is {display_name}.")
        if profession:
            profile_parts.append(f"You work as {profession}.")
        if location:
            profile_parts.append(f"You're located in {location}.")
        if about:
            profile_parts.append(f"About you: {about}")
        if email:
            profile_parts.append(f"Your email is {email}.")

        if not profile_parts:
            # No profile data available
            return QueryResult(
                answer="I don't have much information about you yet. "
                       "You can add more details in your profile settings, "
                       "or connect more data sources so I can learn more about you.",
                citations=[],
                entities_mentioned=[],
                confidence=0.5,
            )

        # Build a personalized greeting response
        if display_name:
            first_name = display_name.split()[0]
            greeting = f"Hey {first_name}!"
        else:
            greeting = "Hey!"
        profile_text = " ".join(profile_parts)

        response = f"{greeting} Here's what I know about you:\n\n{profile_text}"

        # Return the response with high confidence (this is verified profile data)
        return QueryResult(
            answer=response,
            citations=[],  # No citations needed for profile data
            entities_mentioned=[],
            confidence=1.0,  # Profile data is user-verified
        )
