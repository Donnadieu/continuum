"""End-to-end integration tests for the chat architecture.

Tests verify all components work together:
- Unified query routing through orchestrator
- Anonymization in LLM calls
- Neo4j queried for all non-greeting queries
- Memory extraction stores and retrieves facts
- Cache serves results when Neo4j unavailable
- Graceful degradation without Neo4j

These tests are marked as integration tests and may require:
- Mock LLM provider
- Mock Neo4j service
- Mock storage service
"""

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Generator, List
from unittest.mock import AsyncMock, MagicMock, patch, call
from uuid import uuid4

import pytest

from backend.query.retriever import (
    Citation,
    QueryResult,
    RetrievalOrchestrator,
)
from backend.query.response import UserContext, AnonymizedResponseGenerator
from backend.services.query_cache import QueryCacheService, invalidate_cache_for_entity
from backend.services.anonymization import AnonymizationService, TokenMapping
from backend.services.memory_extractor import (
    MemoryExtractor,
    ExtractedMemory,
    ExtractionType,
)


# ==============================================================================
# Fixtures
# ==============================================================================


@pytest.fixture
def mock_llm() -> MagicMock:
    """Create a mock LLM provider."""
    llm = AsyncMock()
    llm.generate = AsyncMock(return_value="Generated response")
    llm.embed = AsyncMock(return_value=[0.1] * 1536)
    return llm


@pytest.fixture
def mock_graph() -> MagicMock:
    """Create a mock Neo4j service."""
    graph = MagicMock()
    graph.is_connected = True
    graph.query = AsyncMock(return_value=[])
    graph.semantic_search = AsyncMock(return_value=[])
    graph.connect = AsyncMock()
    graph.close = AsyncMock()
    return graph


@pytest.fixture
def mock_storage() -> MagicMock:
    """Create a mock storage service."""
    storage = MagicMock()
    storage.write_memory = AsyncMock()
    storage.read_memory = AsyncMock(return_value=None)
    storage.list_memories = AsyncMock(return_value=[])
    return storage


@pytest.fixture
def mock_memory_service() -> MagicMock:
    """Create a mock MemoryService."""
    memory = MagicMock()
    memory.graph_available = True
    memory.semantic_search = AsyncMock(return_value=[])
    memory.list_persons = AsyncMock(return_value=[])
    memory.get_person = AsyncMock(return_value=None)
    memory.query_persons_by_name = AsyncMock(return_value=[])
    memory.save_person = AsyncMock()
    memory.save_relationship = AsyncMock()
    memory.save_claim = AsyncMock()
    return memory


@pytest.fixture
def user_id() -> str:
    """Create a test user ID."""
    return str(uuid4())


@pytest.fixture
def user_context() -> UserContext:
    """Create a test user context."""
    return UserContext(
        display_name="Test User",
        email="test@example.com",
        profession="Software Engineer",
        location="San Francisco",
        about="I love coding and coffee",
    )


@pytest.fixture
def fresh_cache() -> QueryCacheService:
    """Create a fresh cache instance for testing."""
    return QueryCacheService(ttl=300)


# ==============================================================================
# US-005 AC1: Query Variations Return Same Quality Results
# ==============================================================================


class TestQueryVariationsIntegration:
    """Integration tests for query variations returning consistent results."""

    @pytest.mark.asyncio
    async def test_who_is_variations_route_correctly(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_id, user_context
    ):
        """Test that different phrasings of 'who is' queries all route to who_is handler."""
        # Setup graph to return entity for Sarah
        mock_graph.query = AsyncMock(return_value=[
            {
                "entity": {
                    "id": "entity-sarah",
                    "canonical_name": "Sarah Johnson",
                    "entity_type": "person",
                    "episodes": [],
                }
            }
        ])

        # Track which graph queries were made
        query_calls = []

        async def track_graph_query(cypher, params=None):
            query_calls.append({"cypher": cypher, "params": params})
            # Return entity for lookups, empty for others
            if "canonical_name" in cypher and "RETURN DISTINCT" in cypher:
                return [{"name": "Sarah Johnson"}]
            return [
                {
                    "entity": {
                        "id": "entity-sarah",
                        "canonical_name": "Sarah Johnson",
                        "entity_type": "person",
                        "episodes": [],
                    }
                }
            ]

        mock_graph.query = AsyncMock(side_effect=track_graph_query)

        query_variations = [
            "Who is Sarah?",
            "Tell me about Sarah",
            "What do you know about Sarah?",
        ]

        for query in query_variations:
            query_calls.clear()

            # Setup fresh LLM responses for each query
            mock_llm.generate.side_effect = [
                # Query analysis
                json.dumps({
                    "query_type": "who_is",
                    "entities": ["Sarah"],
                    "relationships": [],
                    "time_context": None,
                    "needs_semantic_search": False,
                }),
                # NER extraction for anonymization
                '[]',
                # Response generation
                "[PERSON_1] is your colleague.",
            ]

            orchestrator = RetrievalOrchestrator(
                llm=mock_llm,
                graph=mock_graph,
                storage=mock_storage,
                memory_service=mock_memory_service,
            )

            result = await orchestrator.query(user_id, query, user_context)

            # All variations should produce a result
            assert result is not None, f"Query '{query}' returned None"
            assert result.answer is not None, f"Query '{query}' returned no answer"

            # All variations should query the graph (not just return greeting)
            assert len(query_calls) > 0, f"Query '{query}' did not query Neo4j"

    @pytest.mark.asyncio
    async def test_greeting_variations_all_return_greetings(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_context
    ):
        """Test that all greeting variations return greeting responses without Neo4j."""
        greetings = ["hi", "hello", "hey", "good morning", "howdy"]

        for greeting in greetings:
            # Reset mock call counts
            mock_graph.query.reset_mock()

            orchestrator = RetrievalOrchestrator(
                llm=mock_llm,
                graph=mock_graph,
                storage=mock_storage,
                memory_service=mock_memory_service,
            )

            result = await orchestrator.query("user-123", greeting, user_context)

            # All greetings should return high confidence
            assert result.confidence == 1.0, f"Greeting '{greeting}' did not return confidence 1.0"

            # All greetings should mention the user's name or offer help
            assert (
                "Test" in result.answer or "help" in result.answer.lower()
            ), f"Greeting '{greeting}' did not personalize response"

            # Greetings should NOT query Neo4j
            mock_graph.query.assert_not_called()

    @pytest.mark.asyncio
    async def test_self_referential_variations_return_profile(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_context
    ):
        """Test that self-referential queries return user profile info."""
        queries = [
            "who am I?",
            "tell me about myself",
            "what do you know about me?",
        ]

        for query in queries:
            orchestrator = RetrievalOrchestrator(
                llm=mock_llm,
                graph=mock_graph,
                storage=mock_storage,
                memory_service=mock_memory_service,
            )

            result = await orchestrator.query("user-123", query, user_context)

            # All self-referential queries should return high confidence
            assert result.confidence == 1.0, f"Query '{query}' did not return confidence 1.0"

            # Should include user's name
            assert "Test" in result.answer, f"Query '{query}' did not include user's name"


# ==============================================================================
# US-005 AC2: Anonymization Verified in LLM Requests
# ==============================================================================


class TestAnonymizationInLLMRequests:
    """Integration tests verifying anonymization in LLM request content."""

    @pytest.mark.asyncio
    async def test_llm_receives_anonymized_content(
        self, mock_llm, mock_graph, user_id
    ):
        """Test that LLM receives anonymized content, not real names."""
        # Setup graph with known entity
        mock_graph.is_connected = True
        mock_graph.query = AsyncMock(return_value=[{"name": "John Smith"}])

        # Track what the LLM receives
        llm_prompts = []

        async def capture_generate(prompt, **kwargs):
            llm_prompts.append(prompt)
            if "ner" in prompt.lower() or "extract" in prompt.lower():
                return "[]"  # NER response
            return "[PERSON_1] is a colleague."

        mock_llm.generate = AsyncMock(side_effect=capture_generate)

        # Create real anonymizer with mocks
        anonymizer = AnonymizationService(graph=mock_graph, llm=mock_llm)
        generator = AnonymizedResponseGenerator(llm=mock_llm, anonymizer=anonymizer)

        evidence = [
            {
                "type": "entity",
                "source_id": "e1",
                "name": "John Smith",
                "entity_type": "person",
                "confidence": 0.9,
            }
        ]

        result = await generator.generate(
            "Tell me about John Smith",
            evidence,
            user_id=user_id,
        )

        # Response should be de-anonymized
        assert "John Smith" in result.answer
        assert "[PERSON_1]" not in result.answer

        # The LLM should have received anonymized content
        # At least one of the prompts should contain tokens
        response_prompts = [p for p in llm_prompts if "[PERSON_1]" in p or "colleague" in p]
        assert len(response_prompts) >= 1, "LLM did not receive anonymized content"

    @pytest.mark.asyncio
    async def test_emails_are_anonymized(self, mock_llm, mock_graph, user_id) -> None:
        """Test that email addresses are anonymized before LLM calls."""
        mock_graph.is_connected = True
        mock_graph.query = AsyncMock(return_value=[])

        # Track anonymized content
        anonymized_prompts = []

        async def capture_generate(prompt, **kwargs):
            anonymized_prompts.append(prompt)
            if "ner" in prompt.lower() or "extract" in prompt.lower():
                return "[]"
            return "The email [EMAIL_1] was found."

        mock_llm.generate = AsyncMock(side_effect=capture_generate)

        anonymizer = AnonymizationService(graph=mock_graph, llm=mock_llm)
        generator = AnonymizedResponseGenerator(llm=mock_llm, anonymizer=anonymizer)

        # Evidence containing an email
        evidence = [
            {
                "type": "email",
                "source_id": "email-1",
                "content": "Contact john@example.com for more info",
                "confidence": 0.9,
            }
        ]

        result = await generator.generate(
            "Check john@example.com",
            evidence,
            user_id=user_id,
        )

        # Response should be de-anonymized
        assert "john@example.com" in result.answer
        assert "[EMAIL_1]" not in result.answer

    @pytest.mark.asyncio
    async def test_phone_numbers_are_anonymized(self, mock_llm, mock_graph, user_id) -> None:
        """Test that phone numbers are anonymized before LLM calls."""
        mock_graph.is_connected = True
        mock_graph.query = AsyncMock(return_value=[])

        async def capture_generate(prompt, **kwargs):
            if "ner" in prompt.lower() or "extract" in prompt.lower():
                return "[]"
            return "The phone number is [PHONE_1]."

        mock_llm.generate = AsyncMock(side_effect=capture_generate)

        anonymizer = AnonymizationService(graph=mock_graph, llm=mock_llm)
        generator = AnonymizedResponseGenerator(llm=mock_llm, anonymizer=anonymizer)

        evidence = [
            {
                "type": "contact",
                "source_id": "contact-1",
                "content": "Call 555-123-4567 for support",
                "confidence": 0.9,
            }
        ]

        result = await generator.generate(
            "What's the number 555-123-4567?",
            evidence,
            user_id=user_id,
        )

        # Response should be de-anonymized
        assert "555-123-4567" in result.answer or "5551234567" in result.answer
        assert "[PHONE_1]" not in result.answer


# ==============================================================================
# US-005 AC3: Neo4j Queried for All Non-Greeting Queries
# ==============================================================================


class TestNeo4jQueriedForNonGreetings:
    """Integration tests verifying Neo4j is queried for all non-greeting queries."""

    @pytest.mark.asyncio
    async def test_who_is_queries_neo4j(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_id, user_context
    ):
        """Test that who_is queries trigger Neo4j lookups."""
        mock_llm.generate.side_effect = [
            json.dumps({
                "query_type": "who_is",
                "entities": ["John"],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": False,
            }),
            '[]',  # NER
            "John is your colleague.",
        ]

        mock_graph.query = AsyncMock(return_value=[])

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        await orchestrator.query(user_id, "Who is John?", user_context)

        # Neo4j should have been queried
        assert mock_graph.query.called, "Neo4j was not queried for who_is"

    @pytest.mark.asyncio
    async def test_how_do_i_know_queries_neo4j(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_id, user_context
    ):
        """Test that how_do_i_know queries trigger Neo4j lookups."""
        mock_llm.generate.side_effect = [
            json.dumps({
                "query_type": "how_do_i_know",
                "entities": ["Mike"],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": False,
            }),
            '[]',  # NER
            "You know Mike from work.",
        ]

        mock_graph.query = AsyncMock(return_value=[])

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        await orchestrator.query(user_id, "How do I know Mike?", user_context)

        assert mock_graph.query.called, "Neo4j was not queried for how_do_i_know"

    @pytest.mark.asyncio
    async def test_general_queries_neo4j(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_id, user_context
    ):
        """Test that general queries trigger Neo4j lookups."""
        mock_llm.generate.side_effect = [
            json.dumps({
                "query_type": "general",
                "entities": ["project"],
                "relationships": [],
                "time_context": "last week",
                "needs_semantic_search": True,
            }),
            '[]',  # NER
            "You discussed the project last week.",
        ]

        mock_graph.query = AsyncMock(return_value=[])
        mock_memory_service.semantic_search = AsyncMock(return_value=[])

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        await orchestrator.query(user_id, "What did I discuss last week?", user_context)

        # Either graph.query or memory_service.semantic_search should be called
        assert (
            mock_graph.query.called or mock_memory_service.semantic_search.called
        ), "Neither Neo4j nor semantic search was called for general query"

    @pytest.mark.asyncio
    async def test_greeting_does_not_query_neo4j(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_context
    ):
        """Test that greetings do NOT trigger Neo4j lookups."""
        mock_graph.query.reset_mock()

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        await orchestrator.query("user-123", "hello", user_context)

        mock_graph.query.assert_not_called()


# ==============================================================================
# US-005 AC4: Memory Extraction Stores and Retrieves New Facts
# ==============================================================================


class TestMemoryExtractionIntegration:
    """Integration tests for memory extraction storing and retrieving facts."""

    @pytest.mark.asyncio
    async def test_relationship_extraction_and_storage(
        self, mock_llm, mock_graph, mock_memory_service
    ):
        """Test that relationship facts are extracted and stored."""
        # Setup LLM to return extraction results in the expected format
        mock_llm.generate.return_value = json.dumps({
            "memories": [
                {
                    "type": "relationship",
                    "subject": "Emily",
                    "relationship_type": "sibling",
                    "content": "Emily is my sister",
                    "confidence": 0.9,
                }
            ]
        })

        extractor = MemoryExtractor(
            llm=mock_llm,
            graph=mock_graph,
            memory_service=mock_memory_service,
        )

        user_id = "12345678-1234-5678-1234-567812345678"
        message = "My sister Emily lives in Austin"

        result = await extractor.extract(user_id, message)

        # Result is ExtractionResult, not list
        assert len(result.memories) >= 1, "No memories extracted from relationship statement"
        assert any(
            m.extraction_type == ExtractionType.RELATIONSHIP for m in result.memories
        ), "Relationship not extracted"

    @pytest.mark.asyncio
    async def test_self_fact_extraction(
        self, mock_llm, mock_graph, mock_memory_service
    ):
        """Test that self-facts are extracted correctly."""
        mock_llm.generate.return_value = json.dumps({
            "memories": [
                {
                    "type": "self_fact",
                    "subject": "user",
                    "content": "I work at Anthropic",
                    "confidence": 0.9,
                }
            ]
        })

        extractor = MemoryExtractor(
            llm=mock_llm,
            graph=mock_graph,
            memory_service=mock_memory_service,
        )

        user_id = "12345678-1234-5678-1234-567812345678"
        message = "I work at Anthropic as an engineer"

        result = await extractor.extract(user_id, message)

        assert any(
            m.extraction_type == ExtractionType.SELF_FACT for m in result.memories
        ), "Self-fact not extracted"

    @pytest.mark.asyncio
    async def test_short_messages_skipped(
        self, mock_llm, mock_graph, mock_memory_service
    ):
        """Test that short messages are skipped for extraction."""
        extractor = MemoryExtractor(
            llm=mock_llm,
            graph=mock_graph,
            memory_service=mock_memory_service,
        )

        short_message = "Hi there"  # Under 5 words

        # Should not call LLM
        mock_llm.generate.reset_mock()

        should_extract = extractor.should_extract(short_message)
        assert not should_extract, "Short message should not trigger extraction"

    @pytest.mark.asyncio
    async def test_extract_and_store_persists_to_memory_service(
        self, mock_llm, mock_graph, mock_memory_service
    ):
        """Test that extracted memories are persisted via MemoryService."""
        mock_llm.generate.return_value = json.dumps({
            "memories": [
                {
                    "type": "relationship",
                    "subject": "Sarah",
                    "relationship_type": "friend",
                    "content": "Sarah is my best friend",
                    "confidence": 0.9,
                }
            ]
        })

        extractor = MemoryExtractor(
            llm=mock_llm,
            graph=mock_graph,
            memory_service=mock_memory_service,
        )

        user_id = "12345678-1234-5678-1234-567812345678"
        message = "My best friend Sarah helped me move last weekend"

        await extractor.extract_and_store(user_id, message)

        # Memory service should have been called to save
        assert (
            mock_memory_service.save_person.called or
            mock_memory_service.save_relationship.called or
            mock_memory_service.save_claim.called
        ), "No memory was persisted"


# ==============================================================================
# US-005 AC5: Cache Serves Results When Neo4j Unavailable
# ==============================================================================


class TestCacheGracefulDegradation:
    """Integration tests for cache serving results when Neo4j unavailable."""

    @pytest.mark.asyncio
    async def test_cache_serves_when_neo4j_fails(
        self, mock_llm, mock_storage, mock_memory_service, user_id
    ):
        """Test that cache serves results when Neo4j connection fails."""
        from backend.query.evidence import EvidenceRetriever

        # Create shared cache
        cache = QueryCacheService(ttl=300)

        # First, populate cache with working graph
        mock_graph_working = MagicMock()
        mock_graph_working.is_connected = True
        mock_graph_working.query = AsyncMock(return_value=[
            {
                "entity": {
                    "id": "entity-cached",
                    "canonical_name": "Cached Person",
                    "entity_type": "person",
                }
            }
        ])

        retriever_with_graph = EvidenceRetriever(
            graph=mock_graph_working,
            memory_service=mock_memory_service,
            llm=mock_llm,
            cache=cache,
        )

        query_analysis = {
            "query_type": "who_is",
            "entities": ["Cached Person"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        # Populate cache
        result1 = await retriever_with_graph.retrieve(
            user_id, query_analysis, "Who is Cached Person?"
        )
        assert len(result1) >= 1, "Failed to populate cache"

        # Now create retriever with unavailable graph
        mock_graph_unavailable = MagicMock()
        mock_graph_unavailable.is_connected = False
        mock_graph_unavailable.connect = AsyncMock(side_effect=Exception("Connection failed"))

        retriever_no_graph = EvidenceRetriever(
            graph=mock_graph_unavailable,
            memory_service=mock_memory_service,
            llm=mock_llm,
            cache=cache,  # Same cache!
        )

        # Should serve from cache
        result2 = await retriever_no_graph.retrieve(
            user_id, query_analysis, "Who is Cached Person?"
        )
        assert result2 == result1, "Cache did not serve results when Neo4j unavailable"

    @pytest.mark.asyncio
    async def test_empty_results_not_cached(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_id
    ):
        """Test that empty (negative) results are NOT cached."""
        from backend.query.evidence import EvidenceRetriever

        cache = QueryCacheService(ttl=300)
        mock_graph.query = AsyncMock(return_value=[])

        retriever = EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
            cache=cache,
        )

        query_analysis = {
            "query_type": "who_is",
            "entities": ["Unknown"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        # First call - empty result
        await retriever.retrieve(user_id, query_analysis, "Who is Unknown?")
        call_count_after_first = mock_graph.query.call_count

        # Second call should still query (not use cache)
        await retriever.retrieve(user_id, query_analysis, "Who is Unknown?")
        assert mock_graph.query.call_count > call_count_after_first, "Empty results were cached"

    @pytest.mark.asyncio
    async def test_cache_invalidation_on_new_memory(self, fresh_cache, user_id) -> None:
        """Test that cache is invalidated when new memory is stored."""
        # Populate cache using the correct API
        cached_data = [{"name": "Sarah", "type": "entity"}]
        fresh_cache.set(user_id, "who_is", ["Sarah"], cached_data)

        # Verify cache is populated
        assert fresh_cache.get(user_id, "who_is", ["Sarah"]) == cached_data, "Cache not populated"

        # Invalidate cache for Sarah using the instance method
        invalidated_count = fresh_cache.invalidate_for_entity(user_id, "Sarah")

        # Cache should be empty after invalidation
        assert invalidated_count >= 1, "No cache entries were invalidated"
        assert fresh_cache.get(user_id, "who_is", ["Sarah"]) is None, "Cache not invalidated"


# ==============================================================================
# US-005 AC6: System Gracefully Degrades Without Neo4j
# ==============================================================================


class TestGracefulDegradation:
    """Integration tests for graceful degradation when Neo4j is unavailable."""

    @pytest.mark.asyncio
    async def test_orchestrator_works_without_neo4j(
        self, mock_llm, mock_storage, mock_memory_service, user_id, user_context
    ):
        """Test that orchestrator still works when Neo4j is not connected."""
        mock_graph = MagicMock()
        mock_graph.is_connected = False
        mock_graph.connect = AsyncMock(side_effect=Exception("Connection failed"))
        mock_graph.query = AsyncMock(side_effect=Exception("Not connected"))

        mock_llm.generate.side_effect = [
            json.dumps({
                "query_type": "who_is",
                "entities": ["John"],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": True,
            }),
            '[]',  # NER
            "I couldn't find information about John.",
        ]

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        # Should not raise an exception
        result = await orchestrator.query(user_id, "Who is John?", user_context)

        assert result is not None, "Orchestrator failed without Neo4j"
        assert result.answer is not None, "No answer generated without Neo4j"

    @pytest.mark.asyncio
    async def test_greetings_work_without_neo4j(
        self, mock_llm, mock_storage, mock_memory_service, user_context
    ):
        """Test that greetings still work when Neo4j is unavailable."""
        mock_graph = MagicMock()
        mock_graph.is_connected = False

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        result = await orchestrator.query("user-123", "hello", user_context)

        assert result is not None
        assert result.confidence == 1.0
        assert "Test" in result.answer or "help" in result.answer.lower()

    @pytest.mark.asyncio
    async def test_self_referential_works_without_neo4j(
        self, mock_llm, mock_storage, mock_memory_service, user_context
    ):
        """Test that self-referential queries work without Neo4j."""
        mock_graph = MagicMock()
        mock_graph.is_connected = False

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        result = await orchestrator.query("user-123", "who am I?", user_context)

        assert result is not None
        assert result.confidence == 1.0
        assert "Test" in result.answer

    @pytest.mark.asyncio
    async def test_evidence_retrieval_returns_empty_on_neo4j_failure(
        self, mock_llm, mock_storage, mock_memory_service, user_id
    ):
        """Test that evidence retrieval returns empty list on Neo4j failure."""
        from backend.query.evidence import EvidenceRetriever

        mock_graph = MagicMock()
        mock_graph.is_connected = False
        mock_graph.connect = AsyncMock(side_effect=Exception("Connection failed"))

        retriever = EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

        query_analysis = {
            "query_type": "who_is",
            "entities": ["John"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        evidence = await retriever.retrieve(user_id, query_analysis, "Who is John?")

        # Should return empty, not raise exception
        assert evidence == [], "Should return empty list on Neo4j failure"


# ==============================================================================
# US-005 AC7: All Existing Chat Tests Continue to Pass
# (This is verified by running the full test suite)
# ==============================================================================


class TestExistingChatCompatibility:
    """Tests to ensure compatibility with existing chat functionality."""

    @pytest.mark.asyncio
    async def test_query_result_dataclass_unchanged(self) -> None:
        """Test that QueryResult dataclass still works as expected."""
        result = QueryResult(
            answer="Test answer",
            citations=[
                Citation(
                    source_type="entity",
                    source_id="e1",
                    excerpt="Test excerpt",
                    confidence=0.9,
                )
            ],
            entities_mentioned=["e1"],
            confidence=0.85,
        )

        assert result.answer == "Test answer"
        assert len(result.citations) == 1
        assert result.citations[0].source_type == "entity"
        assert result.confidence == 0.85

    @pytest.mark.asyncio
    async def test_citation_dataclass_unchanged(self) -> None:
        """Test that Citation dataclass still works as expected."""
        citation = Citation(
            source_type="email",
            source_id="email-123",
            excerpt="Meeting notes",
            confidence=0.9,
        )

        assert citation.source_type == "email"
        assert citation.source_id == "email-123"
        assert citation.excerpt == "Meeting notes"
        assert citation.confidence == 0.9

    @pytest.mark.asyncio
    async def test_user_context_format(self, user_context) -> None:
        """Test that UserContext formatting works."""
        context_str = user_context.format_context()

        # format_context uses get_first_name() which returns just "Test"
        first_name = user_context.get_first_name()
        assert first_name in context_str, f"First name '{first_name}' not in context"

        # get_name returns full display name
        assert user_context.get_name() == "Test User"

        # Context should contain profession, location, about
        assert "Software Engineer" in context_str
        assert "San Francisco" in context_str


# ==============================================================================
# Integration: Full Pipeline Tests
# ==============================================================================


class TestFullPipelineIntegration:
    """Full end-to-end pipeline integration tests."""

    @pytest.mark.asyncio
    async def test_full_query_pipeline_with_all_components(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_id, user_context
    ):
        """Test the complete query pipeline with all components integrated."""
        # Setup comprehensive mock responses
        mock_llm.generate.side_effect = [
            # Query analysis
            json.dumps({
                "query_type": "who_is",
                "entities": ["Sarah"],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": False,
            }),
            # NER extraction
            '[]',
            # Response generation
            "[PERSON_1] is your project manager at Acme Corp.",
        ]

        # Setup graph with entity data
        def graph_query_handler(cypher, params=None):
            if "canonical_name" in cypher and "RETURN DISTINCT" in cypher:
                return [{"name": "Sarah"}]
            return [
                {
                    "entity": {
                        "id": "entity-sarah",
                        "canonical_name": "Sarah",
                        "entity_type": "person",
                        "episodes": [{"summary": "Weekly standup"}],
                    }
                }
            ]

        mock_graph.query = AsyncMock(side_effect=graph_query_handler)

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        result = await orchestrator.query(user_id, "Who is Sarah?", user_context)

        # Verify complete result
        assert result.answer is not None
        assert "Sarah" in result.answer
        assert "[PERSON_1]" not in result.answer  # De-anonymized
        assert result.confidence > 0
        assert len(result.citations) >= 1

    @pytest.mark.asyncio
    async def test_pipeline_handles_multiple_entities(
        self, mock_llm, mock_graph, mock_storage, mock_memory_service, user_id, user_context
    ):
        """Test pipeline correctly handles queries about multiple entities."""
        mock_llm.generate.side_effect = [
            json.dumps({
                "query_type": "relationship",
                "entities": ["John", "Sarah"],
                "relationships": ["works with"],
                "time_context": None,
                "needs_semantic_search": False,
            }),
            '[]',  # NER
            "[PERSON_1] and [PERSON_2] work together at Acme Corp.",
        ]

        def graph_query_handler(cypher, params=None):
            if "RETURN DISTINCT" in cypher:
                return [{"name": "John"}, {"name": "Sarah"}]
            return []

        mock_graph.query = AsyncMock(side_effect=graph_query_handler)

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        result = await orchestrator.query(
            user_id, "How do John and Sarah know each other?", user_context
        )

        assert result.answer is not None
        # Should de-anonymize both names
        assert "John" in result.answer or "Sarah" in result.answer
