"""Tests for the RetrievalOrchestrator and query module components.

Tests cover:
- Query analysis (QueryAnalyzer)
- Evidence retrieval (EvidenceRetriever)
- Response generation (ResponseGenerator)
- Orchestrator integration (RetrievalOrchestrator)
- who_is specialized query
- Empty results handling
- Graceful degradation when Neo4j unavailable
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest

from backend.query.retriever import (
    Citation,
    QueryResult,
    RetrievalOrchestrator,
)
from backend.query.analysis import QueryAnalyzer
from backend.query.evidence import EvidenceRetriever
from backend.query.response import ResponseGenerator, AnonymizedResponseGenerator, UserContext
from backend.services.query_cache import QueryCacheService
from backend.services.anonymization import AnonymizationService, TokenMapping

# ==============================================================================
# Fixtures
# ==============================================================================


@pytest.fixture
def mock_llm():
    """Create a mock LLM provider."""
    llm = AsyncMock()
    llm.generate = AsyncMock(return_value="Generated response")
    llm.embed = AsyncMock(return_value=[0.1] * 1536)
    return llm


@pytest.fixture
def mock_graph():
    """Create a mock Neo4j service."""
    graph = MagicMock()
    graph.is_connected = True
    graph.query = AsyncMock(return_value=[])
    graph.semantic_search = AsyncMock(return_value=[])
    graph.connect = AsyncMock()
    return graph


@pytest.fixture
def mock_storage():
    """Create a mock storage service."""
    storage = MagicMock()
    return storage


@pytest.fixture
def mock_memory_service():
    """Create a mock MemoryService."""
    memory = MagicMock()
    memory.graph_available = True
    memory.semantic_search = AsyncMock(return_value=[])
    memory.list_persons = AsyncMock(return_value=[])
    memory.get_person = AsyncMock(return_value=None)
    memory.query_persons_by_name = AsyncMock(return_value=[])
    return memory


@pytest.fixture
def user_id() -> str:
    """Create a test user ID."""
    return str(uuid4())


@pytest.fixture
def orchestrator(mock_llm, mock_graph, mock_storage, mock_memory_service):
    """Create a RetrievalOrchestrator with mocked dependencies."""
    return RetrievalOrchestrator(
        llm=mock_llm,
        graph=mock_graph,
        storage=mock_storage,
        memory_service=mock_memory_service,
    )


@pytest.fixture
def query_analyzer(mock_llm):
    """Create a QueryAnalyzer with mocked LLM."""
    return QueryAnalyzer(mock_llm)


@pytest.fixture
def mock_cache():
    """Create a fresh cache instance for testing."""
    return QueryCacheService(ttl=300)


@pytest.fixture
def evidence_retriever(mock_graph, mock_memory_service, mock_llm, mock_cache):
    """Create an EvidenceRetriever with mocked dependencies."""
    return EvidenceRetriever(
        graph=mock_graph,
        memory_service=mock_memory_service,
        llm=mock_llm,
        cache=mock_cache,
    )


@pytest.fixture
def response_generator(mock_llm):
    """Create a ResponseGenerator with mocked LLM."""
    return ResponseGenerator(mock_llm)


# ==============================================================================
# Data Class Tests
# ==============================================================================


class TestCitation:
    """Tests for the Citation dataclass."""

    def test_citation_creation(self):
        """Test creating a Citation."""
        citation = Citation(
            source_type="entity",
            source_id="urn:continuum:entity:user1:abc123",
            excerpt="John Doe is a software engineer",
            confidence=0.9,
        )

        assert citation.source_type == "entity"
        assert citation.source_id == "urn:continuum:entity:user1:abc123"
        assert citation.excerpt == "John Doe is a software engineer"
        assert citation.confidence == 0.9

    def test_citation_default_confidence(self):
        """Test Citation default confidence."""
        citation = Citation(
            source_type="episode",
            source_id="ep-123",
            excerpt="Meeting notes",
        )

        assert citation.confidence == 0.0


class TestQueryResult:
    """Tests for the QueryResult dataclass."""

    def test_query_result_creation(self):
        """Test creating a QueryResult."""
        citations = [
            Citation(source_type="entity", source_id="e1", excerpt="Test", confidence=0.8)
        ]
        result = QueryResult(
            answer="Test answer",
            citations=citations,
            entities_mentioned=["e1", "e2"],
            confidence=0.85,
        )

        assert result.answer == "Test answer"
        assert len(result.citations) == 1
        assert result.entities_mentioned == ["e1", "e2"]
        assert result.confidence == 0.85

    def test_query_result_defaults(self):
        """Test QueryResult default values."""
        result = QueryResult(answer="Simple answer")

        assert result.answer == "Simple answer"
        assert result.citations == []
        assert result.entities_mentioned == []
        assert result.confidence == 0.0


# ==============================================================================
# Initialization Tests
# ==============================================================================


class TestRetrievalOrchestratorInit:
    """Tests for RetrievalOrchestrator initialization."""

    def test_init_with_explicit_dependencies(self, mock_llm, mock_graph, mock_storage, mock_memory_service):
        """Test initialization with explicit dependencies."""
        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
        )

        assert orchestrator.llm == mock_llm
        assert orchestrator.graph == mock_graph
        assert orchestrator.storage == mock_storage
        assert orchestrator.memory_service == mock_memory_service

    def test_lazy_initialization_llm(self):
        """Test lazy initialization of LLM provider."""
        with patch("backend.query.retriever.get_llm_provider") as mock_get_llm:
            mock_provider = MagicMock()
            mock_get_llm.return_value = mock_provider

            orchestrator = RetrievalOrchestrator()

            # LLM should not be initialized yet
            mock_get_llm.assert_not_called()

            # Access llm property to trigger lazy init
            _ = orchestrator.llm

            mock_get_llm.assert_called_once()

    def test_lazy_initialization_graph(self):
        """Test lazy initialization of graph service."""
        with patch("backend.query.retriever.Neo4jService") as mock_neo4j:
            mock_service = MagicMock()
            mock_neo4j.return_value = mock_service

            orchestrator = RetrievalOrchestrator()

            # Graph should not be initialized yet
            mock_neo4j.assert_not_called()

            # Access graph property to trigger lazy init
            _ = orchestrator.graph

            mock_neo4j.assert_called_once()

    def test_lazy_initialization_memory_service(self, mock_storage, mock_graph):
        """Test lazy initialization of memory service."""
        with patch("backend.query.retriever.get_memory_service") as mock_get_memory:
            mock_service = MagicMock()
            mock_get_memory.return_value = mock_service

            orchestrator = RetrievalOrchestrator(
                storage=mock_storage,
                graph=mock_graph,
            )

            # Memory service should not be initialized yet
            mock_get_memory.assert_not_called()

            # Access memory_service property to trigger lazy init
            _ = orchestrator.memory_service

            mock_get_memory.assert_called_once_with(
                storage=mock_storage,
                graph=mock_graph,
            )


# ==============================================================================
# Query Analysis Tests
# ==============================================================================


class TestQueryAnalysis:
    """Tests for query analysis functionality."""

    @pytest.mark.asyncio
    async def test_analyze_query_success(self, query_analyzer, mock_llm):
        """Test successful query analysis."""
        mock_llm.generate.return_value = json.dumps({
            "query_type": "who_is",
            "entities": ["John Doe"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        })

        analysis = await query_analyzer.analyze("Who is John Doe?")

        assert analysis["query_type"] == "who_is"
        assert "John Doe" in analysis["entities"]
        assert analysis["needs_semantic_search"] is False

    @pytest.mark.asyncio
    async def test_analyze_query_with_markdown_code_block(self, query_analyzer, mock_llm):
        """Test query analysis with markdown code blocks in response."""
        mock_llm.generate.return_value = """```json
{
  "query_type": "relationship",
  "entities": ["Alice", "Bob"],
  "relationships": ["works with"],
  "time_context": null,
  "needs_semantic_search": true
}
```"""

        analysis = await query_analyzer.analyze("How do Alice and Bob know each other?")

        assert analysis["query_type"] == "relationship"
        assert "Alice" in analysis["entities"]
        assert "Bob" in analysis["entities"]

    @pytest.mark.asyncio
    async def test_analyze_query_invalid_json(self, query_analyzer, mock_llm):
        """Test query analysis with invalid JSON response."""
        mock_llm.generate.return_value = "This is not valid JSON"

        analysis = await query_analyzer.analyze("Random query")

        # Should return default analysis
        assert analysis["query_type"] == "general"
        assert analysis["entities"] == []
        assert analysis["needs_semantic_search"] is True

    @pytest.mark.asyncio
    async def test_analyze_query_exception(self, query_analyzer, mock_llm):
        """Test query analysis when LLM raises exception."""
        mock_llm.generate.side_effect = Exception("LLM error")

        analysis = await query_analyzer.analyze("Query")

        # Should return default analysis
        assert analysis["query_type"] == "general"
        assert analysis["entities"] == []


# ==============================================================================
# Evidence Retrieval Tests
# ==============================================================================


class TestEvidenceRetrieval:
    """Tests for evidence retrieval functionality."""

    @pytest.mark.asyncio
    async def test_retrieve_evidence_entity_lookup(self, evidence_retriever, mock_graph, user_id):
        """Test entity lookup during evidence retrieval."""
        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "entity-1",
                    "canonical_name": "John Doe",
                    "entity_type": "person",
                    "episodes": [],
                }
            }
        ]

        query_analysis = {
            "query_type": "who_is",
            "entities": ["John Doe"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        evidence = await evidence_retriever.retrieve(
            user_id, query_analysis, "Who is John Doe?"
        )

        assert len(evidence) >= 1
        entity_evidence = [e for e in evidence if e.get("type") == "entity"]
        assert len(entity_evidence) >= 1
        assert entity_evidence[0]["name"] == "John Doe"

    @pytest.mark.asyncio
    async def test_retrieve_evidence_relationship_query(self, evidence_retriever, mock_graph, user_id):
        """Test relationship query during evidence retrieval."""
        # First call returns entity, second returns relationships
        mock_graph.query.side_effect = [
            [],  # Entity lookup
            [
                {
                    "from_name": "John",
                    "to_name": "Jane",
                    "relationship_type": "WORKS_WITH",
                    "relationship": {},
                    "from_id": "e1",
                    "to_id": "e2",
                }
            ],  # Relationship query
            [],  # Episodes
            [],  # Claims
        ]

        query_analysis = {
            "query_type": "relationship",
            "entities": ["John"],
            "relationships": ["works with"],
            "time_context": None,
            "needs_semantic_search": False,
        }

        evidence = await evidence_retriever.retrieve(
            user_id, query_analysis, "Who does John work with?"
        )

        rel_evidence = [e for e in evidence if e.get("type") == "relationship"]
        assert len(rel_evidence) >= 1

    @pytest.mark.asyncio
    async def test_retrieve_evidence_episode_query(self, evidence_retriever, mock_graph, user_id):
        """Test episode query during evidence retrieval."""
        mock_graph.query.return_value = [
            {
                "episode": {
                    "id": "ep-1",
                    "summary": "Team meeting",
                    "occurred_at": "2024-01-15T10:00:00Z",
                    "event_type": "meeting",
                }
            }
        ]

        query_analysis = {
            "query_type": "event",
            "entities": [],
            "relationships": [],
            "time_context": "last week",
            "needs_semantic_search": False,
        }

        evidence = await evidence_retriever.retrieve(
            user_id, query_analysis, "What meetings did I have?"
        )

        episode_evidence = [e for e in evidence if e.get("type") == "episode"]
        assert len(episode_evidence) >= 1
        assert episode_evidence[0]["summary"] == "Team meeting"

    @pytest.mark.asyncio
    async def test_retrieve_evidence_semantic_search_fallback(
        self, evidence_retriever, mock_graph, mock_llm, mock_memory_service, user_id
    ):
        """Test semantic search fallback when no direct matches."""
        mock_graph.query.return_value = []
        # Configure memory_service.semantic_search to return results
        mock_memory_service.semantic_search.return_value = [
            {
                "id": "entity-semantic",
                "canonical_name": "Related Entity",
                "score": 0.85,
            }
        ]

        query_analysis = {
            "query_type": "general",
            "entities": [],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": True,
        }

        evidence = await evidence_retriever.retrieve(
            user_id, query_analysis, "Something vague"
        )

        semantic_evidence = [e for e in evidence if e.get("type") == "semantic_match"]
        assert len(semantic_evidence) >= 1
        mock_llm.embed.assert_called()
        mock_memory_service.semantic_search.assert_called()

    @pytest.mark.asyncio
    async def test_retrieve_evidence_graph_not_connected(self, mock_memory_service, mock_llm, user_id):
        """Test evidence retrieval when graph is not connected."""
        mock_graph = MagicMock()
        mock_graph.is_connected = False
        mock_graph.connect.side_effect = Exception("Connection failed")

        evidence_retriever = EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

        query_analysis = {
            "query_type": "who_is",
            "entities": ["John"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": True,
        }

        evidence = await evidence_retriever.retrieve(
            user_id, query_analysis, "Who is John?"
        )

        assert evidence == []

    @pytest.mark.asyncio
    async def test_retrieve_evidence_deduplication(self, evidence_retriever, mock_graph, user_id):
        """Test that duplicate evidence is removed."""
        # Return the same entity twice
        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "entity-1",
                    "canonical_name": "John",
                    "entity_type": "person",
                }
            },
            {
                "entity": {
                    "id": "entity-1",  # Same ID
                    "canonical_name": "John",
                    "entity_type": "person",
                }
            },
        ]

        query_analysis = {
            "query_type": "who_is",
            "entities": ["John"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        evidence = await evidence_retriever.retrieve(
            user_id, query_analysis, "Who is John?"
        )

        # Should only have one entity evidence item
        entity_evidence = [e for e in evidence if e.get("type") == "entity"]
        assert len(entity_evidence) == 1


# ==============================================================================
# Response Generation Tests
# ==============================================================================


class TestResponseGeneration:
    """Tests for response generation functionality."""

    @pytest.mark.asyncio
    async def test_generate_response_with_evidence(self, response_generator, mock_llm):
        """Test response generation with evidence."""
        mock_llm.generate.return_value = "John Doe is a software engineer at Acme Corp."

        evidence = [
            {
                "type": "entity",
                "source_id": "entity-1",
                "name": "John Doe",
                "entity_type": "person",
                "confidence": 0.9,
                "data": {},
            }
        ]

        result = await response_generator.generate("Who is John Doe?", evidence)

        assert result.answer == "John Doe is a software engineer at Acme Corp."
        assert len(result.citations) == 1
        assert result.citations[0].source_type == "entity"
        assert result.confidence == 0.9

    @pytest.mark.asyncio
    async def test_generate_response_no_evidence(self, response_generator, mock_llm):
        """Test response generation with no evidence uses conversational response."""
        # When no evidence is found, the generator uses CONVERSATIONAL_PROMPT
        mock_llm.generate.return_value = "I don't have much info on Jane, but I'm happy to help if you can tell me more!"

        result = await response_generator.generate("Who is Jane?", [])

        # Should have called LLM with conversational prompt
        mock_llm.generate.assert_called()
        assert result.citations == []
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_generate_response_llm_error(self, response_generator, mock_llm):
        """Test response generation when LLM fails."""
        mock_llm.generate.side_effect = Exception("LLM error")

        evidence = [
            {
                "type": "entity",
                "source_id": "entity-1",
                "name": "John",
                "confidence": 0.8,
            }
        ]

        result = await response_generator.generate("Who is John?", evidence)

        assert "error" in result.answer.lower()
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_generate_response_extracts_entities_mentioned(self, response_generator, mock_llm):
        """Test that entities_mentioned is populated correctly."""
        mock_llm.generate.return_value = "Response about John and the meeting"

        evidence = [
            {
                "type": "entity",
                "source_id": "entity-john",
                "name": "John",
                "entity_type": "person",
                "confidence": 0.9,
            },
            {
                "type": "episode",
                "source_id": "ep-1",
                "summary": "Team meeting",
                "confidence": 0.8,
            },
        ]

        result = await response_generator.generate("Tell me about John", evidence)

        # Should only include entity type, not episode
        assert "entity-john" in result.entities_mentioned
        assert "ep-1" not in result.entities_mentioned


# ==============================================================================
# Format Evidence Tests
# ==============================================================================


class TestFormatEvidence:
    """Tests for evidence formatting."""

    def test_format_entity_evidence(self, response_generator):
        """Test formatting entity evidence."""
        evidence = [
            {
                "type": "entity",
                "source_id": "e1",
                "name": "John Doe",
                "entity_type": "person",
                "data": {
                    "episodes": [
                        {"summary": "Team meeting"},
                        {"summary": "Project kickoff"},
                    ]
                },
            }
        ]

        formatted = response_generator._format_evidence_for_prompt(evidence)

        assert "John Doe" in formatted
        assert "person" in formatted
        assert "Team meeting" in formatted

    def test_format_relationship_evidence(self, response_generator):
        """Test formatting relationship evidence."""
        evidence = [
            {
                "type": "relationship",
                "from_name": "John",
                "to_name": "Jane",
                "relationship_type": "WORKS_WITH",
            }
        ]

        formatted = response_generator._format_evidence_for_prompt(evidence)

        assert "John" in formatted
        assert "Jane" in formatted
        assert "WORKS_WITH" in formatted

    def test_format_episode_evidence(self, response_generator):
        """Test formatting episode evidence."""
        evidence = [
            {
                "type": "episode",
                "source_id": "ep-1",
                "summary": "Important meeting",
                "timestamp": "2024-01-15",
                "episode_type": "meeting",
            }
        ]

        formatted = response_generator._format_evidence_for_prompt(evidence)

        assert "Important meeting" in formatted
        assert "2024-01-15" in formatted
        assert "meeting" in formatted

    def test_format_claim_evidence(self, response_generator):
        """Test formatting claim evidence."""
        evidence = [
            {
                "type": "claim",
                "source_id": "c1",
                "claim_text": "John is the CTO",
                "confidence": 0.85,
            }
        ]

        formatted = response_generator._format_evidence_for_prompt(evidence)

        assert "John is the CTO" in formatted
        assert "0.85" in formatted

    def test_format_semantic_match_evidence(self, response_generator):
        """Test formatting semantic match evidence."""
        evidence = [
            {
                "type": "semantic_match",
                "source_id": "sm-1",
                "name": "Similar Entity",
                "score": 0.92,
            }
        ]

        formatted = response_generator._format_evidence_for_prompt(evidence)

        assert "Similar Entity" in formatted
        assert "0.92" in formatted


# ==============================================================================
# Build Citations Tests
# ==============================================================================


class TestBuildCitations:
    """Tests for citation building."""

    def test_build_entity_citation(self, response_generator):
        """Test building citation from entity evidence."""
        evidence = [
            {
                "type": "entity",
                "source_id": "e1",
                "name": "John Doe",
                "entity_type": "person",
                "confidence": 0.9,
            }
        ]

        citations = response_generator._build_citations(evidence)

        assert len(citations) == 1
        assert citations[0].source_type == "entity"
        assert citations[0].source_id == "e1"
        assert "John Doe" in citations[0].excerpt
        assert citations[0].confidence == 0.9

    def test_build_relationship_citation(self, response_generator):
        """Test building citation from relationship evidence."""
        evidence = [
            {
                "type": "relationship",
                "source_id": "r1",
                "from_name": "John",
                "to_name": "Jane",
                "relationship_type": "KNOWS",
                "confidence": 0.8,
            }
        ]

        citations = response_generator._build_citations(evidence)

        assert len(citations) == 1
        assert citations[0].source_type == "relationship"
        assert "John" in citations[0].excerpt
        assert "Jane" in citations[0].excerpt
        assert "KNOWS" in citations[0].excerpt


# ==============================================================================
# Who Is Query Tests
# ==============================================================================


class TestWhoIsQuery:
    """Tests for the who_is specialized query."""

    @pytest.mark.asyncio
    async def test_who_is_success(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test successful who_is query."""
        # Setup mock responses
        mock_graph.query.side_effect = [
            # Entity lookup
            [
                {
                    "entity": {
                        "id": "entity-john",
                        "canonical_name": "John Doe",
                        "entity_type": "person",
                        "episodes": [],
                    }
                }
            ],
            # Relationships
            [],
            # Episodes
            [],
            # Claims
            [],
        ]

        mock_llm.generate.return_value = "John Doe is a software engineer."

        result = await orchestrator.who_is(user_id, "John Doe")

        assert result.answer == "John Doe is a software engineer."
        assert len(result.citations) >= 1

    @pytest.mark.asyncio
    async def test_who_is_not_found(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test who_is query when person not found uses conversational response."""
        mock_graph.query.return_value = []
        # When no evidence is found, the generator uses CONVERSATIONAL_PROMPT
        mock_llm.generate.return_value = "I don't have any information about Unknown Person in my records."

        result = await orchestrator.who_is(user_id, "Unknown Person")

        # Should have called LLM for conversational response
        mock_llm.generate.assert_called()
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_who_is_graph_not_connected(self, mock_llm, mock_storage, user_id):
        """Test who_is when graph is not connected."""
        mock_graph = MagicMock()
        mock_graph.is_connected = False
        mock_graph.connect.side_effect = Exception("Connection failed")

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
        )

        result = await orchestrator.who_is(user_id, "John")

        assert "Unable to look up" in result.answer or "Graph service not available" in result.answer
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_who_is_with_uuid(self, orchestrator, mock_graph, mock_llm):
        """Test who_is with UUID user_id."""

        user_uuid = UUID("12345678-1234-5678-1234-567812345678")

        mock_graph.query.return_value = []
        mock_llm.generate.return_value = "No information available."

        result = await orchestrator.who_is(user_uuid, "John")

        # Should work without raising an exception
        assert result is not None


# ==============================================================================
# How Do I Know Query Tests
# ==============================================================================


class TestHowDoIKnowQuery:
    """Tests for the how_do_i_know specialized query."""

    @pytest.mark.asyncio
    async def test_how_do_i_know_success(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test successful how_do_i_know query."""
        mock_graph.query.side_effect = [
            # Entity lookup
            [
                {
                    "entity": {
                        "id": "entity-john",
                        "canonical_name": "John Doe",
                        "entity_type": "person",
                    }
                }
            ],
            # Relationships
            [
                {
                    "from_name": "John",
                    "to_name": "Me",
                    "relationship_type": "COWORKER",
                    "from_id": "e1",
                    "to_id": "e2",
                }
            ],
            # Episodes
            [],
        ]

        mock_llm.generate.return_value = "You know John through work."

        result = await orchestrator.how_do_i_know(user_id, "John")

        assert "John" in result.answer or "know" in result.answer.lower()

    @pytest.mark.asyncio
    async def test_how_do_i_know_not_found(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test how_do_i_know when person not found."""
        mock_graph.query.return_value = []

        result = await orchestrator.how_do_i_know(user_id, "Unknown Person")

        assert result.confidence == 0.0


# ==============================================================================
# Full Query Pipeline Tests
# ==============================================================================


class TestFullQueryPipeline:
    """Tests for the full query pipeline."""

    @pytest.mark.asyncio
    async def test_full_query_pipeline(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test the complete query pipeline."""
        # Setup mock for query analysis
        # Note: With anonymization enabled (default), we need an extra call for NER extraction
        mock_llm.generate.side_effect = [
            # Query analysis response
            json.dumps({
                "query_type": "who_is",
                "entities": ["John Doe"],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": False,
            }),
            # NER extraction (for anonymization)
            '[]',
            # Response generation (with token that gets de-anonymized)
            "[PERSON_1] is your colleague from the engineering team.",
        ]

        # Setup mock for graph queries - handles both evidence retrieval and anonymization lookups
        def graph_query_handler(cypher, params=None):
            # Check if this is the anonymization query for known entity names
            if "canonical_name" in cypher and "RETURN DISTINCT" in cypher:
                return [{"name": "John Doe"}]
            # Evidence retrieval query
            return [
                {
                    "entity": {
                        "id": "entity-john",
                        "canonical_name": "John Doe",
                        "entity_type": "person",
                        "episodes": [],
                    }
                }
            ]

        mock_graph.query = AsyncMock(side_effect=graph_query_handler)

        result = await orchestrator.query(user_id, "Who is John Doe?")

        # Response is de-anonymized, so should contain real name
        assert "John Doe" in result.answer
        assert "engineering team" in result.answer
        assert len(result.citations) >= 1
        assert result.confidence > 0

    @pytest.mark.asyncio
    async def test_query_with_no_results(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test query when no results are found uses conversational response."""
        # Note: With anonymization enabled, we need NER call too
        mock_llm.generate.side_effect = [
            # Query analysis
            json.dumps({
                "query_type": "who_is",
                "entities": ["Unknown Person"],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": True,
            }),
            # NER extraction (for anonymization)
            '[]',
            # Conversational response when no evidence
            "I couldn't find any information about Unknown Person. Would you like me to help with something else?",
        ]

        mock_graph.query.return_value = []
        mock_graph.semantic_search.return_value = []

        result = await orchestrator.query(user_id, "Who is Unknown Person?")

        # Should have called LLM for conversational response since no evidence
        assert mock_llm.generate.call_count >= 2
        assert result.confidence == 0.0


# ==============================================================================
# Helper Method Tests
# ==============================================================================


class TestHelperMethods:
    """Tests for helper methods."""

    @pytest.mark.asyncio
    async def test_lookup_entity_by_name(self, evidence_retriever, mock_graph, user_id):
        """Test lookup_entity_by_name method."""
        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "e1",
                    "canonical_name": "John",
                    "entity_type": "person",
                }
            }
        ]

        results = await evidence_retriever.lookup_entity_by_name(user_id, "John")

        assert len(results) == 1
        assert results[0]["name"] == "John"
        assert results[0]["type"] == "entity"

    @pytest.mark.asyncio
    async def test_query_relationships(self, evidence_retriever, mock_graph, user_id):
        """Test query_relationships method."""
        mock_graph.query.return_value = [
            {
                "from_name": "John",
                "to_name": "Jane",
                "relationship_type": "WORKS_WITH",
                "from_id": "e1",
                "to_id": "e2",
            }
        ]

        results = await evidence_retriever.query_relationships(user_id, ["John"], [])

        assert len(results) == 1
        assert results[0]["from_name"] == "John"
        assert results[0]["to_name"] == "Jane"

    @pytest.mark.asyncio
    async def test_query_episodes(self, evidence_retriever, mock_graph, user_id):
        """Test query_episodes method."""
        mock_graph.query.return_value = [
            {
                "episode": {
                    "id": "ep1",
                    "summary": "Team meeting",
                    "occurred_at": "2024-01-15",
                }
            }
        ]

        results = await evidence_retriever.query_episodes(user_id, ["John"])

        assert len(results) == 1
        assert results[0]["summary"] == "Team meeting"

    @pytest.mark.asyncio
    async def test_query_semantic_knowledge(self, evidence_retriever, mock_graph, user_id):
        """Test query_semantic_knowledge method."""
        mock_graph.query.return_value = [
            {
                "claim": {
                    "id": "c1",
                    "claim_text": "John is the CTO",
                    "claim_type": "role",
                    "confidence": 0.9,
                }
            }
        ]

        results = await evidence_retriever.query_semantic_knowledge(user_id, ["John"])

        assert len(results) == 1
        assert results[0]["claim_text"] == "John is the CTO"

    @pytest.mark.asyncio
    async def test_semantic_search(self, evidence_retriever, mock_memory_service, mock_llm, user_id):
        """Test semantic_search method using MemoryService."""
        mock_memory_service.semantic_search.return_value = [
            {
                "id": "e1",
                "canonical_name": "Similar Entity",
                "score": 0.85,
            }
        ]

        results = await evidence_retriever.semantic_search(user_id, "test query")

        assert len(results) == 1
        assert results[0]["name"] == "Similar Entity"
        assert results[0]["score"] == 0.85
        mock_llm.embed.assert_called_with("test query")
        mock_memory_service.semantic_search.assert_called_once()

    @pytest.mark.asyncio
    async def test_semantic_search_failure(self, evidence_retriever, mock_memory_service, mock_llm, user_id):
        """Test semantic_search handles failures gracefully."""
        mock_llm.embed.side_effect = Exception("Embedding failed")

        results = await evidence_retriever.semantic_search(user_id, "test query")

        assert results == []

    @pytest.mark.asyncio
    async def test_semantic_search_graceful_degradation(
        self, mock_llm, mock_storage, user_id
    ):
        """Test semantic search returns empty when Neo4j unavailable via MemoryService."""
        # Create memory service with no graph available
        mock_memory_no_graph = MagicMock()
        mock_memory_no_graph.graph_available = False
        mock_memory_no_graph.semantic_search = AsyncMock(return_value=[])

        mock_graph = MagicMock()
        mock_graph.is_connected = True

        evidence_retriever = EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_no_graph,
            llm=mock_llm,
        )

        results = await evidence_retriever.semantic_search(user_id, "test query")

        # Should return empty results (graceful degradation)
        assert results == []


# ==============================================================================
# Unified Query Routing Tests
# ==============================================================================


class TestUnifiedQueryRouting:
    """Tests for the unified query() method with intent-based routing."""

    @pytest.mark.asyncio
    async def test_greeting_query_returns_greeting(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test that greeting queries return greeting response without Neo4j."""
        from backend.query.response import UserContext

        user_context = UserContext(
            display_name="Test User",
            email="test@example.com",
            profession="Engineer",
            location="San Francisco",
            about="Test bio",
        )

        result = await orchestrator.query(user_id, "hello", user_context)

        assert result.answer is not None
        assert "Test" in result.answer  # Should include user's name
        assert result.confidence == 1.0
        # Greetings don't need LLM or graph queries
        mock_graph.query.assert_not_called()

    @pytest.mark.asyncio
    async def test_self_referential_query_returns_profile(self, orchestrator, mock_llm, user_id):
        """Test that self-referential queries return user profile info."""
        from backend.query.response import UserContext

        user_context = UserContext(
            display_name="John Doe",
            email="john@example.com",
            profession="Software Engineer",
            location="Seattle",
            about="I love coding",
        )

        result = await orchestrator.query(user_id, "who am I?", user_context)

        assert "John" in result.answer
        assert result.confidence == 1.0

    @pytest.mark.asyncio
    async def test_who_is_query_routes_to_who_is(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test that 'who is X' queries route to who_is handler."""
        from backend.query.response import UserContext

        # Setup mock for LLM query analysis
        mock_llm.generate.side_effect = [
            # First call: query analysis
            '{"query_type": "who_is", "entities": ["Sarah"], "relationships": [], "time_context": null, "needs_semantic_search": false}',
            # Second call: response generation (if needed)
            "Sarah is your colleague.",
        ]

        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "entity-sarah",
                    "canonical_name": "Sarah",
                    "entity_type": "person",
                }
            }
        ]

        user_context = UserContext(
            display_name="Test User",
            email="test@example.com",
        )

        result = await orchestrator.query(user_id, "Who is Sarah?", user_context)

        # Should have called graph queries for who_is
        assert mock_graph.query.called

    @pytest.mark.asyncio
    async def test_how_do_i_know_query_routes_to_how_do_i_know(
        self, orchestrator, mock_graph, mock_llm, user_id
    ):
        """Test that 'how do I know X' queries route to how_do_i_know handler."""
        from backend.query.response import UserContext

        # Setup mock for LLM query analysis
        mock_llm.generate.side_effect = [
            # First call: query analysis
            '{"query_type": "how_do_i_know", "entities": ["Mike"], "relationships": [], "time_context": null, "needs_semantic_search": false}',
            # Second call: response generation (if needed)
            "You know Mike from work.",
        ]

        mock_graph.query.return_value = []

        user_context = UserContext(
            display_name="Test User",
            email="test@example.com",
        )

        result = await orchestrator.query(user_id, "How do I know Mike?", user_context)

        # Should have called graph queries for relationship info
        assert mock_graph.query.called

    @pytest.mark.asyncio
    async def test_tell_me_about_x_routes_to_who_is(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test that 'tell me about X' queries are classified as who_is."""
        from backend.query.response import UserContext

        mock_llm.generate.side_effect = [
            '{"query_type": "who_is", "entities": ["Emily"], "relationships": [], "time_context": null, "needs_semantic_search": false}',
            "Emily is your friend.",
        ]

        mock_graph.query.return_value = []

        user_context = UserContext(display_name="Test User")

        result = await orchestrator.query(user_id, "Tell me about Emily", user_context)

        # Should trigger graph queries (who_is handler)
        assert mock_graph.query.called

    @pytest.mark.asyncio
    async def test_general_query_uses_evidence_retrieval(
        self, orchestrator, mock_graph, mock_llm, user_id
    ):
        """Test that general queries use the standard evidence retrieval path."""
        from backend.query.response import UserContext

        mock_llm.generate.side_effect = [
            '{"query_type": "general", "entities": ["Acme Corp"], "relationships": [], "time_context": "last week", "needs_semantic_search": true}',
            "You discussed the project timeline with Acme Corp.",
        ]

        mock_graph.query.return_value = []

        user_context = UserContext(display_name="Test User")

        result = await orchestrator.query(
            user_id, "What did I discuss with Acme Corp last week?", user_context
        )

        # General queries should use the evidence retrieval path
        assert result is not None


class TestQueryVariationsIntegration:
    """Integration tests for various query phrasings producing consistent results."""

    @pytest.mark.asyncio
    async def test_greeting_variations_all_return_greetings(self, mock_llm, mock_graph, mock_storage, mock_memory_service):
        """Test that all greeting variations return greeting responses."""
        from backend.query.response import UserContext

        user_context = UserContext(display_name="Test User")

        greetings = ["hi", "hello", "hey", "good morning", "howdy"]

        for greeting in greetings:
            orchestrator = RetrievalOrchestrator(
                llm=mock_llm,
                graph=mock_graph,
                storage=mock_storage,
                memory_service=mock_memory_service,
            )
            result = await orchestrator.query("user-123", greeting, user_context)

            assert result.confidence == 1.0, f"Failed for greeting: {greeting}"
            assert "help" in result.answer.lower() or "test" in result.answer.lower(), f"Failed for greeting: {greeting}"

    @pytest.mark.asyncio
    async def test_self_referential_variations_all_return_profile(self, mock_llm, mock_graph, mock_storage, mock_memory_service):
        """Test that all self-referential variations return profile info."""
        from backend.query.response import UserContext

        user_context = UserContext(
            display_name="Jane Smith",
            profession="Data Scientist",
        )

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

            assert result.confidence == 1.0, f"Failed for query: {query}"
            assert "Jane" in result.answer, f"Failed for query: {query}"


# ==============================================================================
# Cache Integration Tests
# ==============================================================================


class TestEvidenceRetrieverCache:
    """Tests for caching behavior in EvidenceRetriever."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache for each test."""
        return QueryCacheService(ttl=300)

    @pytest.fixture
    def retriever(self, mock_graph, mock_memory_service, mock_llm, cache):
        """Create EvidenceRetriever with fresh cache."""
        return EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
            cache=cache,
        )

    @pytest.mark.asyncio
    async def test_who_is_query_caches_results(self, retriever, mock_graph, cache, user_id):
        """Test that who_is queries cache their results."""
        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "entity-sarah",
                    "canonical_name": "Sarah",
                    "entity_type": "person",
                }
            }
        ]

        query_analysis = {
            "query_type": "who_is",
            "entities": ["Sarah"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        # First call should query the graph
        result1 = await retriever.retrieve(user_id, query_analysis, "Who is Sarah?")
        assert len(result1) >= 1
        call_count_after_first = mock_graph.query.call_count

        # Second call should serve from cache
        result2 = await retriever.retrieve(user_id, query_analysis, "Who is Sarah?")
        assert result2 == result1  # Same results
        assert mock_graph.query.call_count == call_count_after_first  # No new graph calls

    @pytest.mark.asyncio
    async def test_how_do_i_know_query_caches_results(self, retriever, mock_graph, cache, user_id):
        """Test that how_do_i_know queries cache their results."""
        mock_graph.query.return_value = [
            {
                "from_name": "User",
                "to_name": "John",
                "relationship_type": "colleague",
                "relationship": {},
                "from_id": "user",
                "to_id": "john",
            }
        ]

        query_analysis = {
            "query_type": "how_do_i_know",
            "entities": ["John"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        # First call queries graph
        result1 = await retriever.retrieve(user_id, query_analysis, "How do I know John?")
        call_count_after_first = mock_graph.query.call_count

        # Second call serves from cache
        result2 = await retriever.retrieve(user_id, query_analysis, "How do I know John?")
        assert mock_graph.query.call_count == call_count_after_first

    @pytest.mark.asyncio
    async def test_empty_results_not_cached(self, retriever, mock_graph, cache, user_id):
        """Test that empty results (negative results) are NOT cached."""
        mock_graph.query.return_value = []

        query_analysis = {
            "query_type": "who_is",
            "entities": ["Unknown"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        # First call returns empty (no data found)
        result1 = await retriever.retrieve(user_id, query_analysis, "Who is Unknown?")
        call_count_after_first = mock_graph.query.call_count

        # Second call should ALSO query graph (empty not cached)
        result2 = await retriever.retrieve(user_id, query_analysis, "Who is Unknown?")
        assert mock_graph.query.call_count > call_count_after_first

    @pytest.mark.asyncio
    async def test_cache_serves_during_neo4j_unavailable(self, cache, mock_memory_service, mock_llm, user_id):
        """Test graceful degradation: serve from cache when Neo4j unavailable."""
        # First, create a retriever with working graph and populate cache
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
        result1 = await retriever_with_graph.retrieve(user_id, query_analysis, "Who is Cached Person?")
        assert len(result1) >= 1

        # Now create retriever with unavailable graph
        mock_graph_unavailable = MagicMock()
        mock_graph_unavailable.is_connected = False
        mock_graph_unavailable.connect = AsyncMock(side_effect=Exception("Connection failed"))

        retriever_no_graph = EvidenceRetriever(
            graph=mock_graph_unavailable,
            memory_service=mock_memory_service,
            llm=mock_llm,
            cache=cache,  # Same cache instance!
        )

        # Should serve from cache even though graph is unavailable
        result2 = await retriever_no_graph.retrieve(user_id, query_analysis, "Who is Cached Person?")
        assert result2 == result1  # Same cached results

    @pytest.mark.asyncio
    async def test_general_queries_not_cached(self, retriever, mock_graph, cache, mock_memory_service, user_id):
        """Test that general queries are NOT cached (only structured queries)."""
        mock_graph.query.return_value = []
        mock_memory_service.semantic_search.return_value = [
            {"id": "sem-1", "canonical_name": "General Result", "score": 0.8}
        ]

        query_analysis = {
            "query_type": "general",
            "entities": [],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": True,
        }

        # First call
        result1 = await retriever.retrieve(user_id, query_analysis, "What happened today?")
        assert cache.size == 0  # General queries not cached


class TestIntentBasedQueryStrategy:
    """Tests for intent-based Neo4j query strategy matrix."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache for each test."""
        return QueryCacheService(ttl=300)

    @pytest.fixture
    def retriever(self, mock_graph, mock_memory_service, mock_llm, cache):
        """Create EvidenceRetriever with fresh cache."""
        return EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
            cache=cache,
        )

    @pytest.mark.asyncio
    async def test_who_is_queries_entity_relationships_episodes_semantic(
        self, retriever, mock_graph, user_id
    ):
        """Test who_is intent queries: entity + relationships + episodes + semantic."""
        mock_graph.query.return_value = []

        query_analysis = {
            "query_type": "who_is",
            "entities": ["Sarah"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        await retriever.retrieve(user_id, query_analysis, "Who is Sarah?")

        # Should have made multiple graph queries for different data types
        call_count = mock_graph.query.call_count
        assert call_count >= 3  # At least entity, relationships, episodes

    @pytest.mark.asyncio
    async def test_how_do_i_know_queries_entity_relationships_episodes(
        self, retriever, mock_graph, user_id
    ):
        """Test how_do_i_know intent queries: entity + relationships + episodes."""
        mock_graph.query.return_value = []

        query_analysis = {
            "query_type": "how_do_i_know",
            "entities": ["John"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        await retriever.retrieve(user_id, query_analysis, "How do I know John?")

        # Should query entity, relationships, and episodes
        call_count = mock_graph.query.call_count
        assert call_count >= 3

    @pytest.mark.asyncio
    async def test_event_queries_episodes(self, retriever, mock_graph, user_id):
        """Test event/when intent queries episodes."""
        mock_graph.query.return_value = []

        query_analysis = {
            "query_type": "event",
            "entities": ["Meeting"],
            "relationships": [],
            "time_context": "last week",
            "needs_semantic_search": False,
        }

        await retriever.retrieve(user_id, query_analysis, "What meetings did I have?")

        # Should query episodes
        assert mock_graph.query.called

    @pytest.mark.asyncio
    async def test_relationship_queries_relationships(self, retriever, mock_graph, user_id):
        """Test relationship intent queries relationships."""
        mock_graph.query.return_value = []

        query_analysis = {
            "query_type": "relationship",
            "entities": ["Alice", "Bob"],
            "relationships": ["works with"],
            "time_context": None,
            "needs_semantic_search": False,
        }

        await retriever.retrieve(user_id, query_analysis, "How do Alice and Bob know each other?")

        # Should query relationships
        assert mock_graph.query.called

    @pytest.mark.asyncio
    async def test_time_context_triggers_episode_query_for_general_intent(
        self, retriever, mock_graph, user_id
    ):
        """Test that time_context triggers episode queries even for general query type."""
        mock_graph.query.return_value = []

        query_analysis = {
            "query_type": "general",
            "entities": ["Acme"],
            "relationships": [],
            "time_context": "last week",
            "needs_semantic_search": False,
        }

        await retriever._retrieve_by_strategy(
            user_id, query_analysis, "What happened with Acme last week?"
        )

        # Collect all Cypher queries executed
        cypher_queries = [
            call.args[0] for call in mock_graph.query.call_args_list
        ]
        cypher_all = " ".join(cypher_queries)

        # Should have queried episodes due to time_context
        assert "EpisodeRecord" in cypher_all or "episode" in cypher_all.lower()

    @pytest.mark.asyncio
    async def test_no_time_context_skips_episode_query_for_general_intent(
        self, retriever, mock_graph, user_id
    ):
        """Test that without time_context, general queries skip episode queries."""
        mock_graph.query.return_value = []

        query_analysis = {
            "query_type": "general",
            "entities": ["Acme"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }

        await retriever._retrieve_by_strategy(
            user_id, query_analysis, "Tell me about Acme"
        )

        # Collect all Cypher queries
        cypher_queries = [
            call.args[0] for call in mock_graph.query.call_args_list
        ]
        cypher_all = " ".join(cypher_queries)

        # Should NOT have queried episodes (general intent, no time_context)
        assert "EpisodeRecord" not in cypher_all


# ==============================================================================
# Anonymized Response Generator Tests
# ==============================================================================


class TestAnonymizedResponseGenerator:
    """Tests for anonymization in response generation."""

    @pytest.fixture
    def mock_anonymizer(self):
        """Create a mock anonymization service."""
        anonymizer = MagicMock(spec=AnonymizationService)
        # Default behavior: return text unchanged with empty mapping
        mapping = TokenMapping()
        anonymizer.anonymize = AsyncMock(return_value=("anonymized text", mapping))
        anonymizer.deanonymize = MagicMock(side_effect=lambda text, m: text)
        return anonymizer

    @pytest.fixture
    def anon_generator(self, mock_llm, mock_anonymizer):
        """Create an AnonymizedResponseGenerator with mocked dependencies."""
        return AnonymizedResponseGenerator(
            llm=mock_llm,
            anonymizer=mock_anonymizer,
        )

    @pytest.mark.asyncio
    async def test_anonymized_generator_calls_anonymizer(
        self, anon_generator, mock_llm, mock_anonymizer, user_id
    ):
        """Test that the anonymized generator calls the anonymization service."""
        mock_llm.generate.return_value = "Response about [PERSON_1]"
        mapping = TokenMapping()
        mapping.add_person("Sarah")
        mock_anonymizer.anonymize.return_value = ("Query about [PERSON_1]", mapping)
        mock_anonymizer.deanonymize.return_value = "Response about Sarah"

        evidence = [
            {
                "type": "entity",
                "source_id": "e1",
                "name": "Sarah",
                "entity_type": "person",
                "confidence": 0.9,
            }
        ]

        result = await anon_generator.generate(
            "Tell me about Sarah",
            evidence,
            user_id="user-123",
        )

        # Anonymizer should be called
        mock_anonymizer.anonymize.assert_called_once()

        # Deanonymize should be called for response
        mock_anonymizer.deanonymize.assert_called()

    @pytest.mark.asyncio
    async def test_anonymized_generator_deanonymizes_response(
        self, anon_generator, mock_llm, mock_anonymizer
    ):
        """Test that the response is de-anonymized before returning."""
        # Setup: LLM returns response with tokens
        mock_llm.generate.return_value = "[PERSON_1] is your friend."

        # Setup: Anonymizer mapping
        mapping = TokenMapping()
        mapping.add_person("Sarah")
        mock_anonymizer.anonymize.return_value = ("Query about [PERSON_1]", mapping)

        # Override the side_effect with a proper implementation
        def deanonymize_impl(text, m):
            return text.replace("[PERSON_1]", "Sarah")

        mock_anonymizer.deanonymize.side_effect = deanonymize_impl

        result = await anon_generator.generate(
            "Tell me about Sarah",
            [],
            user_id="user-123",
        )

        # Response should be de-anonymized
        assert result.answer == "Sarah is your friend."

    @pytest.mark.asyncio
    async def test_anonymized_generator_deanonymizes_citations(
        self, anon_generator, mock_llm, mock_anonymizer
    ):
        """Test that citation excerpts are de-anonymized."""
        mock_llm.generate.return_value = "Response"

        # Setup mapping
        mapping = TokenMapping()
        mapping.add_person("Sarah")
        mapping.add_email("sarah@example.com")
        mock_anonymizer.anonymize.return_value = ("anonymized", mapping)

        # Deanonymize should restore tokens in citations
        def deanonymize_impl(text, m):
            return text.replace("[PERSON_1]", "Sarah").replace("[EMAIL_1]", "sarah@example.com")

        mock_anonymizer.deanonymize.side_effect = deanonymize_impl

        evidence = [
            {
                "type": "entity",
                "source_id": "e1",
                "name": "[PERSON_1]",  # Would be anonymized
                "entity_type": "person",
                "confidence": 0.9,
                "evidence_content": [{"text": "[PERSON_1] sent an email", "source": "email"}],
            }
        ]

        result = await anon_generator.generate(
            "Tell me about Sarah",
            evidence,
            user_id="user-123",
        )

        # Check that deanonymize was called for citations
        assert mock_anonymizer.deanonymize.call_count >= 2  # Answer + citations

    @pytest.mark.asyncio
    async def test_anonymized_generator_without_user_id_falls_back(
        self, anon_generator, mock_llm, mock_anonymizer
    ):
        """Test that without user_id, generator falls back to non-anonymized."""
        mock_llm.generate.return_value = "Direct response"

        result = await anon_generator.generate(
            "Hello",
            [],
            user_id=None,  # No user_id
        )

        # Should not call anonymizer
        mock_anonymizer.anonymize.assert_not_called()

    @pytest.mark.asyncio
    async def test_anonymized_generator_anonymizes_evidence(
        self, anon_generator, mock_llm, mock_anonymizer
    ):
        """Test that evidence is anonymized before being sent to LLM."""
        mock_llm.generate.return_value = "Response"

        mapping = TokenMapping()
        mapping.add_person("Sarah")
        mock_anonymizer.anonymize.return_value = ("Query about [PERSON_1]", mapping)
        mock_anonymizer.deanonymize.return_value = "Response"

        evidence = [
            {
                "type": "entity",
                "source_id": "e1",
                "name": "Sarah",  # Should be anonymized to [PERSON_1]
                "entity_type": "person",
                "confidence": 0.9,
            }
        ]

        await anon_generator.generate(
            "Tell me about Sarah",
            evidence,
            user_id="user-123",
        )

        # LLM should receive anonymized content
        call_args = mock_llm.generate.call_args
        prompt = call_args.kwargs.get("prompt", call_args.args[0] if call_args.args else "")
        # Note: The actual anonymization happens in _anonymize_evidence
        # We verify the flow was called
        mock_anonymizer.anonymize.assert_called_once()


class TestRetrievalOrchestratorAnonymization:
    """Tests for anonymization in the orchestrator."""

    @pytest.fixture
    def orchestrator_with_anon(self, mock_llm, mock_graph, mock_storage, mock_memory_service):
        """Create an orchestrator with anonymization enabled (default)."""
        return RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
            enable_anonymization=True,
        )

    @pytest.fixture
    def orchestrator_no_anon(self, mock_llm, mock_graph, mock_storage, mock_memory_service):
        """Create an orchestrator with anonymization disabled."""
        return RetrievalOrchestrator(
            llm=mock_llm,
            graph=mock_graph,
            storage=mock_storage,
            memory_service=mock_memory_service,
            enable_anonymization=False,
        )

    def test_orchestrator_creates_anonymized_generator_by_default(
        self, orchestrator_with_anon
    ):
        """Test that orchestrator creates AnonymizedResponseGenerator by default."""
        generator = orchestrator_with_anon.response_generator
        assert isinstance(generator, AnonymizedResponseGenerator)

    def test_orchestrator_creates_standard_generator_when_disabled(
        self, orchestrator_no_anon
    ):
        """Test that orchestrator creates standard ResponseGenerator when disabled."""
        generator = orchestrator_no_anon.response_generator
        assert isinstance(generator, ResponseGenerator)
        assert not isinstance(generator, AnonymizedResponseGenerator)

    def test_orchestrator_has_anonymizer_property(self, orchestrator_with_anon):
        """Test that orchestrator has an anonymizer property."""
        anonymizer = orchestrator_with_anon.anonymizer
        assert isinstance(anonymizer, AnonymizationService)

    @pytest.mark.asyncio
    async def test_orchestrator_passes_user_id_to_generator(
        self, orchestrator_with_anon, mock_llm, mock_graph, user_id
    ):
        """Test that orchestrator passes user_id when calling generate."""
        mock_llm.generate.side_effect = [
            # Query analysis
            '{"query_type": "who_is", "entities": ["Sarah"], "relationships": [], "time_context": null, "needs_semantic_search": false}',
            # NER extraction (for anonymizer)
            '[]',
            # Response generation
            "Sarah is a friend.",
        ]

        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "e1",
                    "canonical_name": "Sarah",
                    "entity_type": "person",
                }
            }
        ]

        result = await orchestrator_with_anon.query(user_id, "Who is Sarah?")

        # Should complete without error (user_id passed correctly)
        assert result is not None


class TestAnonymizationEndToEnd:
    """End-to-end tests for the full anonymization flow."""

    @pytest.mark.asyncio
    async def test_full_flow_anonymizes_and_deanonymizes(self, mock_llm, mock_graph):
        """Test complete flow: query -> anonymize -> LLM -> deanonymize."""
        # Setup graph to return known entity
        mock_graph.is_connected = True
        # AnonymizationService uses 'query' method, not 'execute_query'
        mock_graph.query = AsyncMock(return_value=[{"name": "Sarah Johnson"}])

        # Setup LLM responses
        mock_llm.generate.side_effect = [
            # NER extraction (no new names beyond known)
            '[]',
            # Response generation with token
            "[PERSON_1] is your colleague at Acme Corp.",
        ]

        # Create real anonymizer with mock graph
        anonymizer = AnonymizationService(graph=mock_graph, llm=mock_llm)

        # Create generator
        generator = AnonymizedResponseGenerator(llm=mock_llm, anonymizer=anonymizer)

        # Test data
        evidence = [
            {
                "type": "entity",
                "source_id": "e1",
                "name": "Sarah Johnson",
                "entity_type": "person",
                "confidence": 0.9,
            }
        ]

        result = await generator.generate(
            "Tell me about Sarah Johnson",
            evidence,
            user_id="user-123",
        )

        # Response should be de-anonymized back to real name
        assert "Sarah Johnson" in result.answer
        assert "[PERSON_1]" not in result.answer
