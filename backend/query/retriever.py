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

import asyncio
import structlog
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.graph.service import Neo4jService
from backend.memory.service import MemoryService, get_memory_service
from backend.storage.interface import StorageService, get_storage_service

from backend.query.analysis import QueryAnalyzer, is_self_referential_query, is_greeting
from backend.query.evidence import EvidenceRetriever
from backend.query.response import (
    Citation,
    QueryResult,
    ResponseGenerator,
    AnonymizedResponseGenerator,
    UserContext,
)
from backend.services.anonymization import AnonymizationService

logger = structlog.get_logger(__name__)


# Re-export data classes and functions for backward compatibility
__all__ = [
    "Citation",
    "QueryResult",
    "RetrievalOrchestrator",
    "UserContext",
    "is_self_referential_query",
    "is_greeting",
    "AnonymizedResponseGenerator",
]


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
        enable_anonymization: bool = True,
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
            enable_anonymization: If True, enable PII anonymization for LLM calls.
                                  Default True for privacy protection.
        """
        self._llm = llm
        self._graph = graph
        self._storage = storage
        self._memory_service = memory_service
        self._enable_anonymization = enable_anonymization
        self._analyzer: Optional[QueryAnalyzer] = None
        self._evidence_retriever: Optional[EvidenceRetriever] = None
        self._response_generator: Optional[ResponseGenerator] = None
        self._anonymizer: Optional[AnonymizationService] = None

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
    def anonymizer(self) -> AnonymizationService:
        """Get the anonymization service, initializing if needed."""
        if self._anonymizer is None:
            self._anonymizer = AnonymizationService(
                graph=self.graph,
                llm=self.llm,
            )
        return self._anonymizer

    @property
    def response_generator(self) -> ResponseGenerator:
        """Get the response generator, initializing if needed.

        Returns AnonymizedResponseGenerator if anonymization is enabled,
        otherwise returns a standard ResponseGenerator.
        """
        if self._response_generator is None:
            if self._enable_anonymization:
                self._response_generator = AnonymizedResponseGenerator(
                    llm=self.llm,
                    anonymizer=self.anonymizer,
                )
                logger.debug("anonymized_response_generator_initialized")
            else:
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

        Routes queries based on analyzed intent:
        - greeting: Returns a friendly greeting
        - self_referential: Returns user profile information
        - who_is: Retrieves person information with relationships and episodes
        - how_do_i_know: Focuses on relationship information
        - general/other: Standard evidence retrieval and response generation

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
        query_type = query_analysis.get("query_type", "general")
        logger.debug("query_analysis_complete", analysis=query_analysis, query_type=query_type)

        # Step 2: Route based on query type
        if query_type == "greeting":
            return self._handle_greeting(user_context)

        if query_type == "self_referential":
            # Use user_context to build response
            return await self.who_am_i(
                display_name=user_context.display_name if user_context else None,
                email=user_context.email if user_context else None,
                profession=user_context.profession if user_context else None,
                location=user_context.location if user_context else None,
                about=user_context.about if user_context else None,
            )

        if query_type == "who_is":
            # Extract person name from entities
            entities = query_analysis.get("entities", [])
            if entities:
                person_name = entities[0]  # Use first entity as the person
                return await self.who_is(user_id_str, person_name, user_context)

        if query_type == "how_do_i_know":
            # Extract person name from entities
            entities = query_analysis.get("entities", [])
            if entities:
                person_name = entities[0]  # Use first entity as the person
                return await self.how_do_i_know(user_id_str, person_name, user_context)

        # Step 3: For general queries, retrieve evidence from the graph
        evidence = await self.evidence_retriever.retrieve(
            user_id_str, query_analysis, query
        )
        logger.debug("evidence_retrieved", count=len(evidence))

        # Step 4: Generate response with citations, including user context for personalization
        # Pass user_id for anonymization when using AnonymizedResponseGenerator
        if isinstance(self.response_generator, AnonymizedResponseGenerator):
            result = await self.response_generator.generate(
                query, evidence, user_context, user_id=user_id_str
            )
        else:
            result = await self.response_generator.generate(query, evidence, user_context)

        return result

    def _handle_greeting(self, user_context: Optional[UserContext] = None) -> QueryResult:
        """Handle greeting queries with a friendly response.

        Args:
            user_context: Optional user context for personalized greeting

        Returns:
            QueryResult with greeting response
        """
        if user_context and user_context.display_name:
            first_name = user_context.display_name.split()[0]
            greeting = f"Hey {first_name}! How can I help you today?"
        else:
            greeting = "Hey! How can I help you today?"

        return QueryResult(
            answer=greeting,
            citations=[],
            entities_mentioned=[],
            confidence=1.0,
        )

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

        # Run all queries in parallel for better performance
        entity_task = self.evidence_retriever.lookup_entity_by_name(user_id_str, person_name)
        rel_task = self.evidence_retriever.query_relationships(user_id_str, [person_name], [])
        episode_task = self.evidence_retriever.query_episodes(user_id_str, [person_name])
        claim_task = self.evidence_retriever.query_semantic_knowledge(user_id_str, [person_name])

        entity_results, rel_results, episode_results, claim_results = await asyncio.gather(
            entity_task, rel_task, episode_task, claim_task
        )

        evidence: List[Dict[str, Any]] = []
        evidence.extend(entity_results)
        evidence.extend(rel_results)
        evidence.extend(episode_results)
        evidence.extend(claim_results)

        # Generate response using the collected evidence, with personalization
        # Pass user_id for anonymization when using AnonymizedResponseGenerator
        if isinstance(self.response_generator, AnonymizedResponseGenerator):
            return await self.response_generator.generate(
                f"Who is {person_name}?", evidence, user_context, user_id=user_id_str
            )
        else:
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

        # Run all queries in parallel for better performance
        entity_task = self.evidence_retriever.lookup_entity_by_name(user_id_str, person_name)
        rel_task = self.evidence_retriever.query_relationships(user_id_str, [person_name], [])
        episode_task = self.evidence_retriever.query_episodes(user_id_str, [person_name])

        entity_results, rel_results, episode_results = await asyncio.gather(
            entity_task, rel_task, episode_task
        )

        evidence: List[Dict[str, Any]] = []
        evidence.extend(entity_results)
        evidence.extend(rel_results)
        evidence.extend(episode_results)

        # Generate response using the collected evidence, with personalization
        # Pass user_id for anonymization when using AnonymizedResponseGenerator
        if isinstance(self.response_generator, AnonymizedResponseGenerator):
            return await self.response_generator.generate(
                f"How do I know {person_name}?", evidence, user_context, user_id=user_id_str
            )
        else:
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
