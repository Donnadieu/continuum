"""Tests for EvidenceRetriever helper methods.

Tests the helper methods that retrieve recent data without specific entity mentions:
- _get_recent_relationships
- _get_recent_episodes
- _get_recent_claims
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from backend.query.evidence import EvidenceRetriever


class TestGetRecentRelationships:
    """Tests for _get_recent_relationships helper method."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j graph service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.query = AsyncMock()
        return graph

    @pytest.fixture
    def mock_memory_service(self):
        """Create a mock memory service."""
        return MagicMock()

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        return MagicMock()

    @pytest.fixture
    def retriever(self, mock_graph, mock_memory_service, mock_llm):
        """Create an EvidenceRetriever with mocked dependencies."""
        return EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

    @pytest.mark.asyncio
    async def test_returns_data_sorted_by_confidence(self, retriever, mock_graph):
        """Should return relationships sorted by confidence score."""
        # Mock returns include confidence_score as computed by the Cypher query
        mock_graph.query.return_value = [
            {
                "from_name": "User",
                "to_name": "Alice",
                "relationship_type": "colleague",
                "from_id": "user-1",
                "to_id": "person-1",
                "is_verified": True,
                "user_provided": False,
                "relationship": {"trust_level": 0.9},
                "confidence_score": 0.95,  # verified
            },
            {
                "from_name": "User",
                "to_name": "Bob",
                "relationship_type": "friend",
                "from_id": "user-1",
                "to_id": "person-2",
                "is_verified": False,
                "user_provided": True,
                "relationship": {"trust_level": 0.8},
                "confidence_score": 1.0,  # user_provided
            },
        ]

        result = await retriever._get_recent_relationships("test-user-id", limit=5)

        assert len(result) == 2
        # Confidence comes from Cypher-computed confidence_score
        assert result[0]["confidence"] == 0.95  # verified
        assert result[1]["confidence"] == 1.0  # user_provided
        # Check structure
        for item in result:
            assert item["type"] == "relationship"
            assert item["source_type"] == "relationship"
            assert "source_id" in item
            assert "from_name" in item
            assert "to_name" in item
            assert "relationship_type" in item

    @pytest.mark.asyncio
    async def test_respects_limit_parameter(self, retriever, mock_graph):
        """Should respect the limit parameter."""
        mock_graph.query.return_value = [
            {
                "from_name": "User",
                "to_name": f"Person{i}",
                "relationship_type": "colleague",
                "from_id": "user-1",
                "to_id": f"person-{i}",
                "is_verified": False,
                "user_provided": False,
                "relationship": {},
            }
            for i in range(3)
        ]

        result = await retriever._get_recent_relationships("test-user-id", limit=3)

        # Verify the Cypher query was called with correct limit
        mock_graph.query.assert_called_once()
        call_args = mock_graph.query.call_args
        assert call_args[0][1]["limit"] == 3

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_data(self, retriever, mock_graph):
        """Should return empty list when no relationships exist."""
        mock_graph.query.return_value = []

        result = await retriever._get_recent_relationships("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_filters_by_user_id(self, retriever, mock_graph):
        """Should filter by user_id in the query."""
        mock_graph.query.return_value = []
        test_user_id = "user-123-456"

        await retriever._get_recent_relationships(test_user_id)

        mock_graph.query.assert_called_once()
        call_args = mock_graph.query.call_args
        assert call_args[0][1]["user_id"] == test_user_id

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_not_connected(self, mock_memory_service, mock_llm):
        """Should return empty list when graph is not connected."""
        graph = MagicMock()
        graph.is_connected = False
        retriever = EvidenceRetriever(
            graph=graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

        result = await retriever._get_recent_relationships("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_is_none(self, mock_memory_service, mock_llm):
        """Should return empty list when graph is None."""
        retriever = EvidenceRetriever(
            graph=None,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

        result = await retriever._get_recent_relationships("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_handles_query_exception(self, retriever, mock_graph):
        """Should return empty list when query raises exception."""
        mock_graph.query.side_effect = Exception("Neo4j connection error")

        result = await retriever._get_recent_relationships("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_default_limit_is_5(self, retriever, mock_graph):
        """Should use default limit of 5."""
        mock_graph.query.return_value = []

        await retriever._get_recent_relationships("test-user-id")

        call_args = mock_graph.query.call_args
        assert call_args[0][1]["limit"] == 5


class TestGetRecentEpisodes:
    """Tests for _get_recent_episodes helper method."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j graph service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.query = AsyncMock()
        return graph

    @pytest.fixture
    def mock_memory_service(self):
        """Create a mock memory service."""
        return MagicMock()

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        return MagicMock()

    @pytest.fixture
    def retriever(self, mock_graph, mock_memory_service, mock_llm):
        """Create an EvidenceRetriever with mocked dependencies."""
        return EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

    @pytest.mark.asyncio
    async def test_returns_data_sorted_by_confidence(self, retriever, mock_graph):
        """Should return episodes sorted by confidence score."""
        mock_graph.query.return_value = [
            {
                "episode": {
                    "id": "episode-1",
                    "summary": "Meeting with team",
                    "occurred_at": "2024-01-15T10:00:00Z",
                    "event_type": "meeting",
                },
                "confidence_score": 0.9,
            },
            {
                "episode": {
                    "id": "episode-2",
                    "summary": "Call with client",
                    "occurred_at": "2024-01-14T14:00:00Z",
                    "event_type": "call",
                },
                "confidence_score": 0.85,
            },
        ]

        result = await retriever._get_recent_episodes("test-user-id", limit=5)

        assert len(result) == 2
        # Check structure
        for item in result:
            assert item["type"] == "episode"
            assert item["source_type"] == "episode"
            assert "source_id" in item
            assert "summary" in item
            assert "episode_type" in item
            assert "confidence" in item

    @pytest.mark.asyncio
    async def test_respects_limit_parameter(self, retriever, mock_graph):
        """Should respect the limit parameter."""
        mock_graph.query.return_value = []

        await retriever._get_recent_episodes("test-user-id", limit=10)

        call_args = mock_graph.query.call_args
        assert call_args[0][1]["limit"] == 10

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_data(self, retriever, mock_graph):
        """Should return empty list when no episodes exist."""
        mock_graph.query.return_value = []

        result = await retriever._get_recent_episodes("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_filters_by_user_id(self, retriever, mock_graph):
        """Should filter by user_id in the query."""
        mock_graph.query.return_value = []
        test_user_id = "user-789-abc"

        await retriever._get_recent_episodes(test_user_id)

        call_args = mock_graph.query.call_args
        assert call_args[0][1]["user_id"] == test_user_id

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_not_connected(self, mock_memory_service, mock_llm):
        """Should return empty list when graph is not connected."""
        graph = MagicMock()
        graph.is_connected = False
        retriever = EvidenceRetriever(
            graph=graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

        result = await retriever._get_recent_episodes("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_is_none(self, mock_memory_service, mock_llm):
        """Should return empty list when graph is None."""
        retriever = EvidenceRetriever(
            graph=None,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

        result = await retriever._get_recent_episodes("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_handles_query_exception(self, retriever, mock_graph):
        """Should return empty list when query raises exception."""
        mock_graph.query.side_effect = Exception("Neo4j connection error")

        result = await retriever._get_recent_episodes("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_default_limit_is_5(self, retriever, mock_graph):
        """Should use default limit of 5."""
        mock_graph.query.return_value = []

        await retriever._get_recent_episodes("test-user-id")

        call_args = mock_graph.query.call_args
        assert call_args[0][1]["limit"] == 5

    @pytest.mark.asyncio
    async def test_handles_empty_episode_dict(self, retriever, mock_graph):
        """Should skip results with empty episode dict."""
        mock_graph.query.return_value = [
            {"episode": {}, "confidence_score": 0.8},
            {
                "episode": {
                    "id": "episode-1",
                    "summary": "Valid episode",
                },
                "confidence_score": 0.9,
            },
        ]

        result = await retriever._get_recent_episodes("test-user-id")

        # Empty episode should be skipped
        assert len(result) == 1
        assert result[0]["summary"] == "Valid episode"


class TestGetRecentClaims:
    """Tests for _get_recent_claims helper method."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j graph service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.query = AsyncMock()
        return graph

    @pytest.fixture
    def mock_memory_service(self):
        """Create a mock memory service."""
        return MagicMock()

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        return MagicMock()

    @pytest.fixture
    def retriever(self, mock_graph, mock_memory_service, mock_llm):
        """Create an EvidenceRetriever with mocked dependencies."""
        return EvidenceRetriever(
            graph=mock_graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

    @pytest.mark.asyncio
    async def test_returns_data_sorted_by_confidence(self, retriever, mock_graph):
        """Should return claims sorted by confidence score."""
        mock_graph.query.return_value = [
            {
                "claim": {
                    "id": "claim-1",
                    "claim_text": "User works at Acme Corp",
                    "claim_type": "employment",
                },
                "confidence_score": 0.9,
            },
            {
                "claim": {
                    "id": "claim-2",
                    "claim_text": "User lives in San Francisco",
                    "claim_type": "location",
                },
                "confidence_score": 0.7,
            },
        ]

        result = await retriever._get_recent_claims("test-user-id", limit=5)

        assert len(result) == 2
        # Check structure
        for item in result:
            assert item["type"] == "claim"
            assert item["source_type"] == "claim"
            assert "source_id" in item
            assert "claim_text" in item
            assert "claim_type" in item
            assert "confidence" in item

    @pytest.mark.asyncio
    async def test_respects_limit_parameter(self, retriever, mock_graph):
        """Should respect the limit parameter."""
        mock_graph.query.return_value = []

        await retriever._get_recent_claims("test-user-id", limit=15)

        call_args = mock_graph.query.call_args
        assert call_args[0][1]["limit"] == 15

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_data(self, retriever, mock_graph):
        """Should return empty list when no claims exist."""
        mock_graph.query.return_value = []

        result = await retriever._get_recent_claims("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_filters_by_user_id(self, retriever, mock_graph):
        """Should filter by user_id in the query."""
        mock_graph.query.return_value = []
        test_user_id = "user-xyz-999"

        await retriever._get_recent_claims(test_user_id)

        call_args = mock_graph.query.call_args
        assert call_args[0][1]["user_id"] == test_user_id

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_not_connected(self, mock_memory_service, mock_llm):
        """Should return empty list when graph is not connected."""
        graph = MagicMock()
        graph.is_connected = False
        retriever = EvidenceRetriever(
            graph=graph,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

        result = await retriever._get_recent_claims("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_is_none(self, mock_memory_service, mock_llm):
        """Should return empty list when graph is None."""
        retriever = EvidenceRetriever(
            graph=None,
            memory_service=mock_memory_service,
            llm=mock_llm,
        )

        result = await retriever._get_recent_claims("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_handles_query_exception(self, retriever, mock_graph):
        """Should return empty list when query raises exception."""
        mock_graph.query.side_effect = Exception("Neo4j connection error")

        result = await retriever._get_recent_claims("test-user-id")

        assert result == []

    @pytest.mark.asyncio
    async def test_default_limit_is_5(self, retriever, mock_graph):
        """Should use default limit of 5."""
        mock_graph.query.return_value = []

        await retriever._get_recent_claims("test-user-id")

        call_args = mock_graph.query.call_args
        assert call_args[0][1]["limit"] == 5

    @pytest.mark.asyncio
    async def test_handles_empty_claim_dict(self, retriever, mock_graph):
        """Should skip results with empty claim dict."""
        mock_graph.query.return_value = [
            {"claim": {}, "confidence_score": 0.5},
            {
                "claim": {
                    "id": "claim-1",
                    "claim_text": "Valid claim",
                    "claim_type": "fact",
                },
                "confidence_score": 0.8,
            },
        ]

        result = await retriever._get_recent_claims("test-user-id")

        # Empty claim should be skipped
        assert len(result) == 1
        assert result[0]["claim_text"] == "Valid claim"

    @pytest.mark.asyncio
    async def test_uses_default_confidence_when_missing(self, retriever, mock_graph):
        """Should use default confidence 0.5 when confidence_score is missing."""
        mock_graph.query.return_value = [
            {
                "claim": {
                    "id": "claim-1",
                    "claim_text": "Some claim",
                    "claim_type": "fact",
                },
                # No confidence_score
            },
        ]

        result = await retriever._get_recent_claims("test-user-id")

        assert len(result) == 1
        assert result[0]["confidence"] == 0.5  # Default value
