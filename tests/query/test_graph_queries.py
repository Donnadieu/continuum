"""Tests for graph query functions.

Tests cover:
- Time context parsing (_parse_time_context)
- Episode queries with time filtering (query_episodes)
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.query.graph_queries import (
    _parse_time_context,
    query_episodes,
    lookup_entity_by_name,
    query_relationships,
    query_semantic_knowledge,
)


# ==============================================================================
# Time Context Parsing Tests
# ==============================================================================


class TestParseTimeContext:
    """Tests for _parse_time_context function."""

    def test_parse_none_returns_none(self):
        """None input returns (None, None)."""
        start, end = _parse_time_context(None)
        assert start is None
        assert end is None

    def test_parse_empty_string_returns_none(self):
        """Empty string returns (None, None)."""
        start, end = _parse_time_context("")
        assert start is None
        assert end is None

    def test_parse_today(self):
        """'today' returns today's date range."""
        start, end = _parse_time_context("today")
        today = datetime.now(timezone.utc).date()
        assert start == today.isoformat()
        assert end == (today + timedelta(days=1)).isoformat()

    def test_parse_today_case_insensitive(self):
        """'TODAY' and 'Today' work the same as 'today'."""
        start1, end1 = _parse_time_context("today")
        start2, end2 = _parse_time_context("TODAY")
        start3, end3 = _parse_time_context("Today")
        assert start1 == start2 == start3
        assert end1 == end2 == end3

    def test_parse_now(self):
        """'now' returns today's date range."""
        start, end = _parse_time_context("now")
        today = datetime.now(timezone.utc).date()
        assert start == today.isoformat()
        assert end == (today + timedelta(days=1)).isoformat()

    def test_parse_current(self):
        """'current' returns today's date range."""
        start, end = _parse_time_context("current")
        today = datetime.now(timezone.utc).date()
        assert start == today.isoformat()
        assert end == (today + timedelta(days=1)).isoformat()

    def test_parse_yesterday(self):
        """'yesterday' returns yesterday's date range."""
        start, end = _parse_time_context("yesterday")
        today = datetime.now(timezone.utc).date()
        assert start == (today - timedelta(days=1)).isoformat()
        assert end == today.isoformat()

    def test_parse_tomorrow(self):
        """'tomorrow' returns tomorrow's date range."""
        start, end = _parse_time_context("tomorrow")
        today = datetime.now(timezone.utc).date()
        assert start == (today + timedelta(days=1)).isoformat()
        assert end == (today + timedelta(days=2)).isoformat()

    def test_parse_this_week(self):
        """'this week' returns current week's date range (Monday-Sunday)."""
        start, end = _parse_time_context("this week")
        today = datetime.now(timezone.utc).date()
        start_of_week = today - timedelta(days=today.weekday())
        end_of_week = start_of_week + timedelta(days=7)
        assert start == start_of_week.isoformat()
        assert end == end_of_week.isoformat()

    def test_parse_week(self):
        """'week' returns current week's date range."""
        start1, end1 = _parse_time_context("this week")
        start2, end2 = _parse_time_context("week")
        assert start1 == start2
        assert end1 == end2

    def test_parse_next_week(self):
        """'next week' returns next week's date range."""
        start, end = _parse_time_context("next week")
        today = datetime.now(timezone.utc).date()
        start_of_week = today - timedelta(days=today.weekday())
        next_week_start = start_of_week + timedelta(days=7)
        next_week_end = next_week_start + timedelta(days=7)
        assert start == next_week_start.isoformat()
        assert end == next_week_end.isoformat()

    def test_parse_last_week(self):
        """'last week' returns previous week's date range."""
        start, end = _parse_time_context("last week")
        today = datetime.now(timezone.utc).date()
        start_of_week = today - timedelta(days=today.weekday())
        last_week_start = start_of_week - timedelta(days=7)
        assert start == last_week_start.isoformat()
        assert end == start_of_week.isoformat()

    def test_parse_past_week(self):
        """'past week' returns previous week's date range."""
        start1, end1 = _parse_time_context("last week")
        start2, end2 = _parse_time_context("past week")
        assert start1 == start2
        assert end1 == end2

    def test_parse_this_month(self):
        """'this month' returns current month's date range."""
        start, end = _parse_time_context("this month")
        today = datetime.now(timezone.utc).date()
        expected_start = today.replace(day=1).isoformat()
        if today.month == 12:
            expected_end = today.replace(year=today.year + 1, month=1, day=1).isoformat()
        else:
            expected_end = today.replace(month=today.month + 1, day=1).isoformat()
        assert start == expected_start
        assert end == expected_end

    def test_parse_month(self):
        """'month' returns current month's date range."""
        start1, end1 = _parse_time_context("this month")
        start2, end2 = _parse_time_context("month")
        assert start1 == start2
        assert end1 == end2

    def test_parse_unknown_returns_none(self):
        """Unknown time context returns (None, None)."""
        start, end = _parse_time_context("next year")
        assert start is None
        assert end is None

    def test_parse_whitespace_trimmed(self):
        """Leading/trailing whitespace is trimmed."""
        start, end = _parse_time_context("  today  ")
        today = datetime.now(timezone.utc).date()
        assert start == today.isoformat()


# ==============================================================================
# Episode Query Tests
# ==============================================================================


class TestQueryEpisodes:
    """Tests for query_episodes function."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.query = AsyncMock(return_value=[])
        return graph

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_not_connected(self, user_id):
        """Returns empty list when graph is not connected."""
        graph = MagicMock()
        graph.is_connected = False

        result = await query_episodes(graph, user_id, ["Alice"])
        assert result == []

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_is_none(self, user_id):
        """Returns empty list when graph is None."""
        result = await query_episodes(None, user_id, ["Alice"])
        assert result == []

    @pytest.mark.asyncio
    async def test_query_with_entities_no_time_filter(self, mock_graph, user_id):
        """Query with entities and no time filter."""
        mock_graph.query.return_value = [
            {"episode": {"id": "ep1", "summary": "Meeting", "occurred_at": "2024-01-15"}}
        ]

        result = await query_episodes(mock_graph, user_id, ["Alice"])

        mock_graph.query.assert_called_once()
        call_args = mock_graph.query.call_args
        cypher = call_args[0][0]
        params = call_args[0][1]

        # Should not have time filter
        assert "start_date" not in params
        assert "end_date" not in params
        assert "alice" in params["names"]

    @pytest.mark.asyncio
    async def test_cypher_uses_episode_record_label_with_entities(self, mock_graph, user_id):
        """Cypher query uses :EpisodeRecord label (not :Episode) when entities present."""
        mock_graph.query.return_value = []

        await query_episodes(mock_graph, user_id, ["Alice"])

        cypher = mock_graph.query.call_args[0][0]
        assert ":EpisodeRecord" in cypher
        assert ":Episode " not in cypher
        assert ":Episode)" not in cypher

    @pytest.mark.asyncio
    async def test_cypher_uses_episode_record_label_without_entities(self, mock_graph, user_id):
        """Cypher query uses :EpisodeRecord label (not :Episode) when no entities."""
        mock_graph.query.return_value = []

        await query_episodes(mock_graph, user_id, [])

        cypher = mock_graph.query.call_args[0][0]
        assert ":EpisodeRecord" in cypher
        assert ":Episode " not in cypher
        assert ":Episode)" not in cypher

    @pytest.mark.asyncio
    async def test_query_with_time_context_today(self, mock_graph, user_id):
        """Query with 'today' time context adds date filter."""
        mock_graph.query.return_value = []

        await query_episodes(mock_graph, user_id, ["Alice"], time_context="today")

        call_args = mock_graph.query.call_args
        cypher = call_args[0][0]
        params = call_args[0][1]

        # Should have time filter params
        assert "start_date" in params
        assert "end_date" in params
        today = datetime.now(timezone.utc).date()
        assert params["start_date"] == today.isoformat()
        assert params["end_date"] == (today + timedelta(days=1)).isoformat()

        # Cypher should include time filter
        assert "occurred_at >= $start_date" in cypher
        assert "occurred_at < $end_date" in cypher

    @pytest.mark.asyncio
    async def test_query_without_entities_uses_time_filter(self, mock_graph, user_id):
        """Query without entities but with time filter."""
        mock_graph.query.return_value = []

        await query_episodes(mock_graph, user_id, [], time_context="this week")

        call_args = mock_graph.query.call_args
        cypher = call_args[0][0]
        params = call_args[0][1]

        # Should have time filter params
        assert "start_date" in params
        assert "end_date" in params
        # Should not have names param
        assert "names" not in params

    @pytest.mark.asyncio
    async def test_formats_episode_evidence(self, mock_graph, user_id):
        """Episode results are formatted correctly as evidence."""
        mock_graph.query.return_value = [
            {
                "episode": {
                    "id": "ep-123",
                    "summary": "Team meeting with Alice",
                    "occurred_at": "2024-01-15T10:00:00Z",
                    "event_type": "meeting",
                }
            }
        ]

        result = await query_episodes(mock_graph, user_id, ["Alice"])

        assert len(result) == 1
        episode = result[0]
        assert episode["type"] == "episode"
        assert episode["source_type"] == "episode"
        assert episode["source_id"] == "ep-123"
        assert episode["summary"] == "Team meeting with Alice"
        assert episode["timestamp"] == "2024-01-15T10:00:00Z"
        assert episode["episode_type"] == "meeting"
        assert episode["confidence"] == 0.85


# ==============================================================================
# Entity Lookup Tests
# ==============================================================================


class TestLookupEntityByName:
    """Tests for lookup_entity_by_name function."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.query = AsyncMock(return_value=[])
        return graph

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_not_connected(self, user_id):
        """Returns empty list when graph is not connected."""
        graph = MagicMock()
        graph.is_connected = False

        result = await lookup_entity_by_name(graph, user_id, "Alice")
        assert result == []

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_is_none(self, user_id):
        """Returns empty list when graph is None."""
        result = await lookup_entity_by_name(None, user_id, "Alice")
        assert result == []

    @pytest.mark.asyncio
    async def test_formats_entity_evidence(self, mock_graph, user_id):
        """Entity results are formatted correctly as evidence."""
        mock_graph.query.return_value = [
            {
                "entity": {
                    "id": "person-123",
                    "canonical_name": "Alice Smith",
                    "entity_type": "person",
                    "confidence": 0.95,
                }
            }
        ]

        result = await lookup_entity_by_name(mock_graph, user_id, "Alice")

        assert len(result) == 1
        entity = result[0]
        assert entity["type"] == "entity"
        assert entity["source_type"] == "entity"
        assert entity["source_id"] == "person-123"
        assert entity["name"] == "Alice Smith"
        assert entity["entity_type"] == "person"
        assert entity["confidence"] == 0.95


# ==============================================================================
# Relationship Query Tests
# ==============================================================================


class TestQueryRelationships:
    """Tests for query_relationships function."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.query = AsyncMock(return_value=[])
        return graph

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_entities(self, mock_graph, user_id):
        """Returns empty list when entities list is empty."""
        result = await query_relationships(mock_graph, user_id, [], [])
        assert result == []

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_not_connected(self, user_id):
        """Returns empty list when graph is not connected."""
        graph = MagicMock()
        graph.is_connected = False

        result = await query_relationships(graph, user_id, ["Alice"], [])
        assert result == []

    @pytest.mark.asyncio
    async def test_formats_relationship_evidence(self, mock_graph, user_id):
        """Relationship results are formatted correctly as evidence."""
        mock_graph.query.return_value = [
            {
                "from_name": "User",
                "to_name": "Alice Smith",
                "relationship_type": "colleague",
                "relationship": {"id": "rel-123"},
                "from_id": "user-1",
                "to_id": "person-123",
                "is_verified": True,
                "user_provided": False,
            }
        ]

        result = await query_relationships(mock_graph, user_id, ["Alice"], [])

        assert len(result) == 1
        rel = result[0]
        assert rel["type"] == "relationship"
        assert rel["from_name"] == "User"
        assert rel["to_name"] == "Alice Smith"
        assert rel["relationship_type"] == "colleague"
        assert rel["is_verified"] is True
        assert rel["user_provided"] is False
        # Verified but not user_provided should have 0.95 confidence
        assert rel["confidence"] == 0.95

    @pytest.mark.asyncio
    async def test_user_provided_relationship_has_highest_confidence(self, mock_graph, user_id):
        """User-provided relationships have confidence 1.0."""
        mock_graph.query.return_value = [
            {
                "from_name": "User",
                "to_name": "Alice",
                "relationship_type": "wife",
                "relationship": {},
                "from_id": "user-1",
                "to_id": "person-123",
                "is_verified": True,
                "user_provided": True,
            }
        ]

        result = await query_relationships(mock_graph, user_id, ["Alice"], [])

        assert result[0]["confidence"] == 1.0


# ==============================================================================
# Semantic Knowledge Query Tests
# ==============================================================================


class TestQuerySemanticKnowledge:
    """Tests for query_semantic_knowledge function."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.query = AsyncMock(return_value=[])
        return graph

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_returns_empty_when_graph_not_connected(self, user_id):
        """Returns empty list when graph is not connected."""
        graph = MagicMock()
        graph.is_connected = False

        result = await query_semantic_knowledge(graph, user_id, ["Alice"])
        assert result == []

    @pytest.mark.asyncio
    async def test_formats_claim_evidence(self, mock_graph, user_id):
        """Claim results are formatted correctly as evidence."""
        mock_graph.query.return_value = [
            {
                "claim": {
                    "id": "claim-123",
                    "claim_text": "Alice works at Acme Corp",
                    "claim_type": "employment",
                    "confidence": 0.8,
                }
            }
        ]

        result = await query_semantic_knowledge(mock_graph, user_id, ["Alice"])

        assert len(result) == 1
        claim = result[0]
        assert claim["type"] == "claim"
        assert claim["source_type"] == "claim"
        assert claim["source_id"] == "claim-123"
        assert claim["claim_text"] == "Alice works at Acme Corp"
        assert claim["claim_type"] == "employment"
        assert claim["confidence"] == 0.8
