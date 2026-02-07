"""Tests for Neo4j index setup.

Tests cover:
- Index definitions use correct node labels (EpisodeRecord, not Episode)
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.graph.setup import Neo4jConnection, Neo4jIndexSetup


class TestNeo4jIndexSetupLabels:
    """Tests that index/constraint definitions use correct node labels."""

    @pytest.fixture
    def mock_connection(self):
        """Create a mock Neo4j connection."""
        conn = MagicMock(spec=Neo4jConnection)
        conn.is_connected = True
        mock_session = AsyncMock()
        mock_session.run = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        conn.get_session = AsyncMock(return_value=mock_session)
        return conn

    @pytest.mark.asyncio
    async def test_episode_indexes_use_episode_record_label(self, mock_connection):
        """Episode indexes and constraints use :EpisodeRecord label, not :Episode."""
        setup = Neo4jIndexSetup(mock_connection)
        await setup.setup_indexes()

        mock_session = mock_connection.get_session.return_value
        all_queries = [
            call.args[0] for call in mock_session.run.call_args_list
        ]
        all_queries_text = " ".join(all_queries)

        # Should use EpisodeRecord
        assert "EpisodeRecord" in all_queries_text

        # Should NOT use bare Episode label (check each query individually)
        for query in all_queries:
            if "episode" in query.lower() or "Episode" in query:
                assert "EpisodeRecord" in query, (
                    f"Query uses Episode instead of EpisodeRecord: {query.strip()}"
                )

    @pytest.mark.asyncio
    async def test_skips_setup_when_not_connected(self):
        """Skips index setup when Neo4j is not connected."""
        conn = MagicMock(spec=Neo4jConnection)
        conn.is_connected = False

        setup = Neo4jIndexSetup(conn)
        await setup.setup_indexes()

        conn.get_session.assert_not_called()
