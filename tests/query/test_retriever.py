"""Tests for the RetrievalOrchestrator.

Tests cover:
- Query analysis
- Evidence retrieval (with MemoryService integration)
- Response generation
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
    async def test_analyze_query_success(self, orchestrator, mock_llm):
        """Test successful query analysis."""
        mock_llm.generate.return_value = json.dumps({
            "query_type": "who_is",
            "entities": ["John Doe"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        })

        analysis = await orchestrator._analyze_query("Who is John Doe?")

        assert analysis["query_type"] == "who_is"
        assert "John Doe" in analysis["entities"]
        assert analysis["needs_semantic_search"] is False

    @pytest.mark.asyncio
    async def test_analyze_query_with_markdown_code_block(self, orchestrator, mock_llm):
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

        analysis = await orchestrator._analyze_query("How do Alice and Bob know each other?")

        assert analysis["query_type"] == "relationship"
        assert "Alice" in analysis["entities"]
        assert "Bob" in analysis["entities"]

    @pytest.mark.asyncio
    async def test_analyze_query_invalid_json(self, orchestrator, mock_llm):
        """Test query analysis with invalid JSON response."""
        mock_llm.generate.return_value = "This is not valid JSON"

        analysis = await orchestrator._analyze_query("Random query")

        # Should return default analysis
        assert analysis["query_type"] == "general"
        assert analysis["entities"] == []
        assert analysis["needs_semantic_search"] is True

    @pytest.mark.asyncio
    async def test_analyze_query_exception(self, orchestrator, mock_llm):
        """Test query analysis when LLM raises exception."""
        mock_llm.generate.side_effect = Exception("LLM error")

        analysis = await orchestrator._analyze_query("Query")

        # Should return default analysis
        assert analysis["query_type"] == "general"
        assert analysis["entities"] == []


# ==============================================================================
# Evidence Retrieval Tests
# ==============================================================================


class TestEvidenceRetrieval:
    """Tests for evidence retrieval functionality."""

    @pytest.mark.asyncio
    async def test_retrieve_evidence_entity_lookup(self, orchestrator, mock_graph, user_id):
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

        evidence = await orchestrator._retrieve_evidence(
            user_id, query_analysis, "Who is John Doe?"
        )

        assert len(evidence) >= 1
        entity_evidence = [e for e in evidence if e.get("type") == "entity"]
        assert len(entity_evidence) >= 1
        assert entity_evidence[0]["name"] == "John Doe"

    @pytest.mark.asyncio
    async def test_retrieve_evidence_relationship_query(self, orchestrator, mock_graph, user_id):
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

        evidence = await orchestrator._retrieve_evidence(
            user_id, query_analysis, "Who does John work with?"
        )

        rel_evidence = [e for e in evidence if e.get("type") == "relationship"]
        assert len(rel_evidence) >= 1

    @pytest.mark.asyncio
    async def test_retrieve_evidence_episode_query(self, orchestrator, mock_graph, user_id):
        """Test episode query during evidence retrieval."""
        # For event query type without entities, the flow is:
        # 1. Entity lookup skipped (no entities)
        # 2. Relationship query skipped (no query_type == relationship)
        # 3. Episode query (query_type == event)
        # 4. No semantic search (needs_semantic_search = False)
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

        evidence = await orchestrator._retrieve_evidence(
            user_id, query_analysis, "What meetings did I have?"
        )

        episode_evidence = [e for e in evidence if e.get("type") == "episode"]
        assert len(episode_evidence) >= 1
        assert episode_evidence[0]["summary"] == "Team meeting"

    @pytest.mark.asyncio
    async def test_retrieve_evidence_semantic_search_fallback(
        self, orchestrator, mock_graph, mock_llm, mock_memory_service, user_id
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

        evidence = await orchestrator._retrieve_evidence(
            user_id, query_analysis, "Something vague"
        )

        semantic_evidence = [e for e in evidence if e.get("type") == "semantic_match"]
        assert len(semantic_evidence) >= 1
        mock_llm.embed.assert_called()
        mock_memory_service.semantic_search.assert_called()

    @pytest.mark.asyncio
    async def test_retrieve_evidence_graph_not_connected(self, orchestrator, mock_graph, user_id):
        """Test evidence retrieval when graph is not connected."""
        mock_graph.is_connected = False
        mock_graph.connect.side_effect = Exception("Connection failed")

        query_analysis = {
            "query_type": "who_is",
            "entities": ["John"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": True,
        }

        evidence = await orchestrator._retrieve_evidence(
            user_id, query_analysis, "Who is John?"
        )

        assert evidence == []

    @pytest.mark.asyncio
    async def test_retrieve_evidence_deduplication(self, orchestrator, mock_graph, user_id):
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

        evidence = await orchestrator._retrieve_evidence(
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
    async def test_generate_response_with_evidence(self, orchestrator, mock_llm):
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

        result = await orchestrator._generate_response("Who is John Doe?", evidence)

        assert result.answer == "John Doe is a software engineer at Acme Corp."
        assert len(result.citations) == 1
        assert result.citations[0].source_type == "entity"
        assert result.confidence == 0.9

    @pytest.mark.asyncio
    async def test_generate_response_no_evidence(self, orchestrator):
        """Test response generation with no evidence."""
        result = await orchestrator._generate_response("Who is Jane?", [])

        assert "don't have enough information" in result.answer
        assert result.citations == []
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_generate_response_llm_error(self, orchestrator, mock_llm):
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

        result = await orchestrator._generate_response("Who is John?", evidence)

        assert "error" in result.answer.lower()
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_generate_response_extracts_entities_mentioned(self, orchestrator, mock_llm):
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

        result = await orchestrator._generate_response("Tell me about John", evidence)

        # Should only include entity type, not episode
        assert "entity-john" in result.entities_mentioned
        assert "ep-1" not in result.entities_mentioned


# ==============================================================================
# Format Evidence Tests
# ==============================================================================


class TestFormatEvidence:
    """Tests for evidence formatting."""

    def test_format_entity_evidence(self, orchestrator):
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

        formatted = orchestrator._format_evidence_for_prompt(evidence)

        assert "John Doe" in formatted
        assert "person" in formatted
        assert "Team meeting" in formatted

    def test_format_relationship_evidence(self, orchestrator):
        """Test formatting relationship evidence."""
        evidence = [
            {
                "type": "relationship",
                "from_name": "John",
                "to_name": "Jane",
                "relationship_type": "WORKS_WITH",
            }
        ]

        formatted = orchestrator._format_evidence_for_prompt(evidence)

        assert "John" in formatted
        assert "Jane" in formatted
        assert "WORKS_WITH" in formatted

    def test_format_episode_evidence(self, orchestrator):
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

        formatted = orchestrator._format_evidence_for_prompt(evidence)

        assert "Important meeting" in formatted
        assert "2024-01-15" in formatted
        assert "meeting" in formatted

    def test_format_claim_evidence(self, orchestrator):
        """Test formatting claim evidence."""
        evidence = [
            {
                "type": "claim",
                "source_id": "c1",
                "claim_text": "John is the CTO",
                "confidence": 0.85,
            }
        ]

        formatted = orchestrator._format_evidence_for_prompt(evidence)

        assert "John is the CTO" in formatted
        assert "0.85" in formatted

    def test_format_semantic_match_evidence(self, orchestrator):
        """Test formatting semantic match evidence."""
        evidence = [
            {
                "type": "semantic_match",
                "source_id": "sm-1",
                "name": "Similar Entity",
                "score": 0.92,
            }
        ]

        formatted = orchestrator._format_evidence_for_prompt(evidence)

        assert "Similar Entity" in formatted
        assert "0.92" in formatted


# ==============================================================================
# Build Citations Tests
# ==============================================================================


class TestBuildCitations:
    """Tests for citation building."""

    def test_build_entity_citation(self, orchestrator):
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

        citations = orchestrator._build_citations(evidence)

        assert len(citations) == 1
        assert citations[0].source_type == "entity"
        assert citations[0].source_id == "e1"
        assert "John Doe" in citations[0].excerpt
        assert citations[0].confidence == 0.9

    def test_build_relationship_citation(self, orchestrator):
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

        citations = orchestrator._build_citations(evidence)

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
        """Test who_is query when person not found."""
        mock_graph.query.return_value = []

        result = await orchestrator.who_is(user_id, "Unknown Person")

        assert "don't have enough information" in result.answer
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
        mock_llm.generate.side_effect = [
            # Query analysis response
            json.dumps({
                "query_type": "who_is",
                "entities": ["John Doe"],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": False,
            }),
            # Response generation
            "John Doe is your colleague from the engineering team.",
        ]

        # Setup mock for evidence retrieval
        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "entity-john",
                    "canonical_name": "John Doe",
                    "entity_type": "person",
                    "episodes": [],
                }
            }
        ]

        result = await orchestrator.query(user_id, "Who is John Doe?")

        assert result.answer == "John Doe is your colleague from the engineering team."
        assert len(result.citations) >= 1
        assert result.confidence > 0

    @pytest.mark.asyncio
    async def test_query_with_no_results(self, orchestrator, mock_graph, mock_llm, user_id):
        """Test query when no results are found."""
        mock_llm.generate.return_value = json.dumps({
            "query_type": "who_is",
            "entities": ["Unknown Person"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": True,
        })

        mock_graph.query.return_value = []
        mock_graph.semantic_search.return_value = []

        result = await orchestrator.query(user_id, "Who is Unknown Person?")

        assert "don't have enough information" in result.answer
        assert result.confidence == 0.0


# ==============================================================================
# Helper Method Tests
# ==============================================================================


class TestHelperMethods:
    """Tests for helper methods."""

    @pytest.mark.asyncio
    async def test_lookup_entity_by_name(self, orchestrator, mock_graph, user_id):
        """Test _lookup_entity_by_name method."""
        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "e1",
                    "canonical_name": "John",
                    "entity_type": "person",
                }
            }
        ]

        results = await orchestrator._lookup_entity_by_name(user_id, "John")

        assert len(results) == 1
        assert results[0]["name"] == "John"
        assert results[0]["type"] == "entity"

    @pytest.mark.asyncio
    async def test_query_relationships(self, orchestrator, mock_graph, user_id):
        """Test _query_relationships method."""
        mock_graph.query.return_value = [
            {
                "from_name": "John",
                "to_name": "Jane",
                "relationship_type": "WORKS_WITH",
                "from_id": "e1",
                "to_id": "e2",
            }
        ]

        results = await orchestrator._query_relationships(user_id, ["John"], [])

        assert len(results) == 1
        assert results[0]["from_name"] == "John"
        assert results[0]["to_name"] == "Jane"

    @pytest.mark.asyncio
    async def test_query_episodes(self, orchestrator, mock_graph, user_id):
        """Test _query_episodes method."""
        mock_graph.query.return_value = [
            {
                "episode": {
                    "id": "ep1",
                    "summary": "Team meeting",
                    "occurred_at": "2024-01-15",
                }
            }
        ]

        results = await orchestrator._query_episodes(user_id, ["John"])

        assert len(results) == 1
        assert results[0]["summary"] == "Team meeting"

    @pytest.mark.asyncio
    async def test_query_semantic_knowledge(self, orchestrator, mock_graph, user_id):
        """Test _query_semantic_knowledge method."""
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

        results = await orchestrator._query_semantic_knowledge(user_id, ["John"])

        assert len(results) == 1
        assert results[0]["claim_text"] == "John is the CTO"

    @pytest.mark.asyncio
    async def test_semantic_search(self, orchestrator, mock_memory_service, mock_llm, user_id):
        """Test _semantic_search method using MemoryService."""
        mock_memory_service.semantic_search.return_value = [
            {
                "id": "e1",
                "canonical_name": "Similar Entity",
                "score": 0.85,
            }
        ]

        results = await orchestrator._semantic_search(user_id, "test query")

        assert len(results) == 1
        assert results[0]["name"] == "Similar Entity"
        assert results[0]["score"] == 0.85
        mock_llm.embed.assert_called_with("test query")
        mock_memory_service.semantic_search.assert_called_once()

    @pytest.mark.asyncio
    async def test_semantic_search_failure(self, orchestrator, mock_memory_service, mock_llm, user_id):
        """Test _semantic_search handles failures gracefully."""
        mock_llm.embed.side_effect = Exception("Embedding failed")

        results = await orchestrator._semantic_search(user_id, "test query")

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

        orchestrator = RetrievalOrchestrator(
            llm=mock_llm,
            storage=mock_storage,
            memory_service=mock_memory_no_graph,
        )

        results = await orchestrator._semantic_search(user_id, "test query")

        # Should return empty results (graceful degradation)
        assert results == []
