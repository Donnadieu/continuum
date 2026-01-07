"""Tests for Neo4j graph database service.

Tests cover:
- Neo4jService initialization
- Connection management
- Index setup (node and vector indexes)
- index_record method
- create_relationship method
- query execution
- semantic_search (vector search)
- rebuild_from_storage
- Graceful degradation when Neo4j not configured
"""

import json
from datetime import datetime
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest

from backend.graph.service import Neo4jService


# ==============================================================================
# Fixtures
# ==============================================================================

@pytest.fixture
def mock_settings():
    """Create mock settings with Neo4j configuration."""
    settings = MagicMock()
    settings.neo4j_uri = "bolt://localhost:7687"
    settings.neo4j_username = "neo4j"
    settings.neo4j_password = "password"
    return settings


@pytest.fixture
def mock_settings_no_neo4j():
    """Create mock settings without Neo4j configuration."""
    settings = MagicMock()
    settings.neo4j_uri = None
    settings.neo4j_username = None
    settings.neo4j_password = None
    return settings


@pytest.fixture
def mock_driver():
    """Create a mock Neo4j async driver."""
    driver = AsyncMock()
    driver.verify_connectivity = AsyncMock()
    driver.close = AsyncMock()
    return driver


@pytest.fixture
def mock_session():
    """Create a mock Neo4j async session."""
    session = AsyncMock()
    session.run = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)
    return session


@pytest.fixture
def mock_result():
    """Create a mock Neo4j result."""
    result = AsyncMock()
    result.data = AsyncMock(return_value=[])
    return result


@pytest.fixture
def user_id() -> str:
    """Create a test user ID."""
    return str(uuid4())


# ==============================================================================
# Initialization Tests
# ==============================================================================

class TestNeo4jServiceInit:
    """Tests for Neo4jService initialization."""

    def test_init_with_explicit_params(self):
        """Test initialization with explicit parameters."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = MagicMock(
                neo4j_uri=None,
                neo4j_username=None,
                neo4j_password=None,
            )

            service = Neo4jService(
                uri="bolt://custom:7687",
                username="custom_user",
                password="custom_pass",
            )

            assert service._uri == "bolt://custom:7687"
            assert service._username == "custom_user"
            assert service._password == "custom_pass"
            assert service._driver is None

    def test_init_from_settings(self, mock_settings):
        """Test initialization from settings."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()

            assert service._uri == "bolt://localhost:7687"
            assert service._username == "neo4j"
            assert service._password == "password"

    def test_is_connected_initially_false(self, mock_settings):
        """Test that service is not connected initially."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()

            assert service.is_connected is False


# ==============================================================================
# Connection Tests
# ==============================================================================

class TestNeo4jServiceConnection:
    """Tests for Neo4jService connection management."""

    @pytest.mark.asyncio
    async def test_connect_success(self, mock_settings, mock_driver):
        """Test successful connection to Neo4j."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver

                service = Neo4jService()
                await service.connect()

                assert service.is_connected is True
                mock_driver.verify_connectivity.assert_called_once()

    @pytest.mark.asyncio
    async def test_connect_without_uri_skips(self, mock_settings_no_neo4j):
        """Test that connect skips when URI not configured."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings_no_neo4j

            service = Neo4jService()
            await service.connect()

            assert service.is_connected is False

    @pytest.mark.asyncio
    async def test_connect_without_password_skips(self):
        """Test that connect skips when password not configured."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            settings = MagicMock()
            settings.neo4j_uri = "bolt://localhost:7687"
            settings.neo4j_username = "neo4j"
            settings.neo4j_password = None
            mock_get_settings.return_value = settings

            service = Neo4jService()
            await service.connect()

            assert service.is_connected is False

    @pytest.mark.asyncio
    async def test_connect_service_unavailable_raises(self, mock_settings, mock_driver):
        """Test that ServiceUnavailable exception is raised on connection failure."""
        from neo4j.exceptions import ServiceUnavailable

        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_driver.verify_connectivity = AsyncMock(
                    side_effect=ServiceUnavailable("Connection refused")
                )
                mock_adb.driver.return_value = mock_driver

                service = Neo4jService()

                with pytest.raises(ServiceUnavailable):
                    await service.connect()

                assert service.is_connected is False

    @pytest.mark.asyncio
    async def test_connect_auth_error_raises(self, mock_settings, mock_driver):
        """Test that AuthError exception is raised on authentication failure."""
        from neo4j.exceptions import AuthError

        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_driver.verify_connectivity = AsyncMock(
                    side_effect=AuthError("Invalid credentials")
                )
                mock_adb.driver.return_value = mock_driver

                service = Neo4jService()

                with pytest.raises(AuthError):
                    await service.connect()

                assert service.is_connected is False

    @pytest.mark.asyncio
    async def test_close_connection(self, mock_settings, mock_driver):
        """Test closing Neo4j connection."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver

                service = Neo4jService()
                await service.connect()
                await service.close()

                assert service.is_connected is False
                mock_driver.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_close_when_not_connected(self, mock_settings):
        """Test closing when not connected is a no-op."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()
            await service.close()

            assert service.is_connected is False


# ==============================================================================
# Index Setup Tests
# ==============================================================================

class TestNeo4jServiceIndexSetup:
    """Tests for Neo4jService index setup."""

    @pytest.mark.asyncio
    async def test_setup_indexes_creates_constraints_and_indexes(
        self, mock_settings, mock_driver, mock_session
    ):
        """Test that setup_indexes creates all expected indexes."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()
                await service.setup_indexes()

                # Should have run multiple index creation queries
                assert mock_session.run.call_count >= 8  # At least 8 index queries

    @pytest.mark.asyncio
    async def test_setup_indexes_not_connected_skips(self, mock_settings):
        """Test that setup_indexes skips when not connected."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()
            await service.setup_indexes()

            # Should not raise, just skip

    @pytest.mark.asyncio
    async def test_setup_indexes_handles_existing_indexes(
        self, mock_settings, mock_driver, mock_session
    ):
        """Test that setup_indexes handles existing indexes gracefully."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                # Simulate some indexes already existing
                mock_session.run = AsyncMock(
                    side_effect=[Exception("Index already exists")] * 4 + [None] * 4
                )

                service = Neo4jService()
                await service.connect()
                # Should not raise
                await service.setup_indexes()

    @pytest.mark.asyncio
    async def test_setup_vector_index(
        self, mock_settings, mock_driver, mock_session
    ):
        """Test vector index creation."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()
                await service.setup_vector_index(
                    index_name="test_embeddings",
                    dimensions=768,
                    similarity_function="euclidean",
                )

                mock_session.run.assert_called()
                call_args = mock_session.run.call_args[0][0]
                assert "CREATE VECTOR INDEX" in call_args
                assert "test_embeddings" in call_args
                assert "768" in call_args
                assert "euclidean" in call_args

    @pytest.mark.asyncio
    async def test_setup_vector_index_not_connected_skips(self, mock_settings):
        """Test that vector index setup skips when not connected."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()
            await service.setup_vector_index()

            # Should not raise


# ==============================================================================
# Index Record Tests
# ==============================================================================

class TestNeo4jServiceIndexRecord:
    """Tests for Neo4jService index_record method."""

    @pytest.mark.asyncio
    async def test_index_record_success(
        self, mock_settings, mock_driver, mock_session, user_id
    ):
        """Test successful record indexing."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()
                await service.index_record(
                    record_id="record-123",
                    record_type="Entity",
                    user_id=user_id,
                    properties={"name": "Test Entity", "type": "person"},
                )

                mock_session.run.assert_called()
                call_args = mock_session.run.call_args
                assert "MERGE" in call_args[0][0]
                assert "Entity" in call_args[0][0]

    @pytest.mark.asyncio
    async def test_index_record_with_embedding(
        self, mock_settings, mock_driver, mock_session, user_id
    ):
        """Test indexing record with embedding vector."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()

                embedding = [0.1] * 1536  # OpenAI embedding dimensions
                await service.index_record(
                    record_id="record-123",
                    record_type="Entity",
                    user_id=user_id,
                    properties={"name": "Test"},
                    embedding=embedding,
                )

                # Verify embedding was included in properties
                call_kwargs = mock_session.run.call_args[1]
                assert "embedding" in call_kwargs["properties"]

    @pytest.mark.asyncio
    async def test_index_record_sanitizes_uuid(
        self, mock_settings, mock_driver, mock_session, user_id
    ):
        """Test that UUIDs are converted to strings."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()

                uuid_value = uuid4()
                await service.index_record(
                    record_id="record-123",
                    record_type="Entity",
                    user_id=user_id,
                    properties={"ref_id": uuid_value},
                )

                call_kwargs = mock_session.run.call_args[1]
                assert call_kwargs["properties"]["ref_id"] == str(uuid_value)

    @pytest.mark.asyncio
    async def test_index_record_sanitizes_complex_types(
        self, mock_settings, mock_driver, mock_session, user_id
    ):
        """Test that dicts and lists are JSON serialized."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()

                await service.index_record(
                    record_id="record-123",
                    record_type="Entity",
                    user_id=user_id,
                    properties={
                        "metadata": {"key": "value"},
                        "tags": ["tag1", "tag2"],
                    },
                )

                call_kwargs = mock_session.run.call_args[1]
                # Dict and list should be JSON strings
                assert isinstance(call_kwargs["properties"]["metadata"], str)
                assert isinstance(call_kwargs["properties"]["tags"], str)

    @pytest.mark.asyncio
    async def test_index_record_filters_none_values(
        self, mock_settings, mock_driver, mock_session, user_id
    ):
        """Test that None values are filtered out."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()

                await service.index_record(
                    record_id="record-123",
                    record_type="Entity",
                    user_id=user_id,
                    properties={"name": "Test", "optional": None},
                )

                call_kwargs = mock_session.run.call_args[1]
                assert "optional" not in call_kwargs["properties"]

    @pytest.mark.asyncio
    async def test_index_record_not_connected_skips(self, mock_settings, user_id):
        """Test that index_record skips when not connected."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()
            # Should not raise
            await service.index_record(
                record_id="record-123",
                record_type="Entity",
                user_id=user_id,
                properties={"name": "Test"},
            )


# ==============================================================================
# Create Relationship Tests
# ==============================================================================

class TestNeo4jServiceCreateRelationship:
    """Tests for Neo4jService create_relationship method."""

    @pytest.mark.asyncio
    async def test_create_relationship_success(
        self, mock_settings, mock_driver, mock_session
    ):
        """Test successful relationship creation."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()
                await service.create_relationship(
                    from_id="entity-1",
                    from_type="Entity",
                    to_id="entity-2",
                    to_type="Entity",
                    relationship_type="RELATES_TO",
                )

                mock_session.run.assert_called()
                call_args = mock_session.run.call_args[0][0]
                assert "MATCH" in call_args
                assert "MERGE" in call_args
                assert "RELATES_TO" in call_args

    @pytest.mark.asyncio
    async def test_create_relationship_with_properties(
        self, mock_settings, mock_driver, mock_session
    ):
        """Test relationship creation with properties."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()
                await service.create_relationship(
                    from_id="entity-1",
                    from_type="Entity",
                    to_id="episode-1",
                    to_type="Episode",
                    relationship_type="PARTICIPATED_IN",
                    properties={"role": "attendee", "confidence": 0.9},
                )

                call_kwargs = mock_session.run.call_args[1]
                assert call_kwargs["properties"]["role"] == "attendee"
                assert call_kwargs["properties"]["confidence"] == 0.9

    @pytest.mark.asyncio
    async def test_create_relationship_sanitizes_uuid_properties(
        self, mock_settings, mock_driver, mock_session
    ):
        """Test that UUID properties are converted to strings."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()

                uuid_value = uuid4()
                await service.create_relationship(
                    from_id="entity-1",
                    from_type="Entity",
                    to_id="entity-2",
                    to_type="Entity",
                    relationship_type="RELATES_TO",
                    properties={"ref": uuid_value},
                )

                call_kwargs = mock_session.run.call_args[1]
                assert call_kwargs["properties"]["ref"] == str(uuid_value)

    @pytest.mark.asyncio
    async def test_create_relationship_not_connected_skips(self, mock_settings):
        """Test that create_relationship skips when not connected."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()
            # Should not raise
            await service.create_relationship(
                from_id="entity-1",
                from_type="Entity",
                to_id="entity-2",
                to_type="Entity",
                relationship_type="RELATES_TO",
            )


# ==============================================================================
# Query Tests
# ==============================================================================

class TestNeo4jServiceQuery:
    """Tests for Neo4jService query method."""

    @pytest.mark.asyncio
    async def test_query_success(
        self, mock_settings, mock_driver, mock_session, mock_result
    ):
        """Test successful query execution."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                mock_session.run.return_value = mock_result
                mock_result.data.return_value = [
                    {"n": {"id": "1", "name": "Entity 1"}},
                    {"n": {"id": "2", "name": "Entity 2"}},
                ]

                service = Neo4jService()
                await service.connect()
                results = await service.query("MATCH (n) RETURN n LIMIT 10")

                assert len(results) == 2
                assert results[0]["n"]["id"] == "1"

    @pytest.mark.asyncio
    async def test_query_with_parameters(
        self, mock_settings, mock_driver, mock_session, mock_result
    ):
        """Test query with parameters."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                mock_session.run.return_value = mock_result
                mock_result.data.return_value = []

                service = Neo4jService()
                await service.connect()
                await service.query(
                    "MATCH (n {id: $id}) RETURN n",
                    {"id": "test-id"},
                )

                mock_session.run.assert_called_with(
                    "MATCH (n {id: $id}) RETURN n",
                    {"id": "test-id"},
                )

    @pytest.mark.asyncio
    async def test_query_not_connected_returns_empty(self, mock_settings):
        """Test that query returns empty list when not connected."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()
            results = await service.query("MATCH (n) RETURN n")

            assert results == []


# ==============================================================================
# Semantic Search Tests
# ==============================================================================

class TestNeo4jServiceSemanticSearch:
    """Tests for Neo4jService semantic_search (vector search) method."""

    @pytest.mark.asyncio
    async def test_semantic_search_success(
        self, mock_settings, mock_driver, mock_session, mock_result, user_id
    ):
        """Test successful semantic search."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                mock_session.run.return_value = mock_result
                mock_result.data.return_value = [
                    {"result": {"id": "1", "name": "Entity 1", "score": 0.95}},
                    {"result": {"id": "2", "name": "Entity 2", "score": 0.82}},
                ]

                service = Neo4jService()
                await service.connect()

                embedding = [0.1] * 1536
                results = await service.semantic_search(
                    embedding=embedding,
                    user_id=user_id,
                    limit=10,
                    score_threshold=0.7,
                )

                assert len(results) == 2
                assert results[0]["score"] == 0.95

    @pytest.mark.asyncio
    async def test_semantic_search_custom_parameters(
        self, mock_settings, mock_driver, mock_session, mock_result, user_id
    ):
        """Test semantic search with custom parameters."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                mock_session.run.return_value = mock_result
                mock_result.data.return_value = []

                service = Neo4jService()
                await service.connect()

                embedding = [0.1] * 768
                await service.semantic_search(
                    embedding=embedding,
                    user_id=user_id,
                    node_type="Episode",
                    limit=5,
                    score_threshold=0.9,
                    index_name="custom_index",
                )

                call_kwargs = mock_session.run.call_args[1]
                assert call_kwargs["index_name"] == "custom_index"
                assert call_kwargs["limit"] == 5
                assert call_kwargs["threshold"] == 0.9

    @pytest.mark.asyncio
    async def test_semantic_search_not_connected_returns_empty(
        self, mock_settings, user_id
    ):
        """Test that semantic_search returns empty list when not connected."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()
            results = await service.semantic_search(
                embedding=[0.1] * 1536,
                user_id=user_id,
            )

            assert results == []


# ==============================================================================
# Rebuild From Storage Tests
# ==============================================================================

class TestNeo4jServiceRebuildFromStorage:
    """Tests for Neo4jService rebuild_from_storage method."""

    @pytest.mark.asyncio
    async def test_rebuild_from_storage_success(
        self, mock_settings, mock_driver, mock_session, user_id
    ):
        """Test successful rebuild from storage."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()

                canonical_records = [
                    {
                        "id": "record-1",
                        "type": "Entity",
                        "properties": {"name": "Entity 1"},
                    },
                    {
                        "id": "record-2",
                        "type": "Episode",
                        "properties": {"title": "Episode 1"},
                        "relationships": [
                            {
                                "to_id": "record-1",
                                "to_type": "Entity",
                                "type": "PARTICIPATED_IN",
                            }
                        ],
                    },
                ]

                count = await service.rebuild_from_storage(canonical_records, user_id)

                assert count == 2
                # Should have run: 1 clear + 2 index + 1 relationship = 4 queries
                assert mock_session.run.call_count >= 4

    @pytest.mark.asyncio
    async def test_rebuild_from_storage_clears_existing_data(
        self, mock_settings, mock_driver, mock_session, user_id
    ):
        """Test that rebuild clears existing user data."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()

                await service.rebuild_from_storage([], user_id)

                # First call should be the clear query
                first_call = mock_session.run.call_args_list[0]
                assert "DETACH DELETE" in first_call[0][0]
                assert first_call[1]["user_id"] == str(user_id)

    @pytest.mark.asyncio
    async def test_rebuild_from_storage_with_embeddings(
        self, mock_settings, mock_driver, mock_session, user_id
    ):
        """Test rebuild includes embeddings."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session

                service = Neo4jService()
                await service.connect()

                embedding = [0.1] * 1536
                canonical_records = [
                    {
                        "id": "record-1",
                        "type": "Entity",
                        "properties": {"name": "Entity 1"},
                        "embedding": embedding,
                    },
                ]

                count = await service.rebuild_from_storage(canonical_records, user_id)

                assert count == 1

    @pytest.mark.asyncio
    async def test_rebuild_from_storage_not_connected_returns_zero(
        self, mock_settings, user_id
    ):
        """Test that rebuild returns 0 when not connected."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()
            count = await service.rebuild_from_storage(
                [{"id": "1", "type": "Entity", "properties": {}}],
                user_id,
            )

            assert count == 0


# ==============================================================================
# Entity With Episodes Tests
# ==============================================================================

class TestNeo4jServiceGetEntityWithEpisodes:
    """Tests for Neo4jService get_entity_with_episodes method."""

    @pytest.mark.asyncio
    async def test_get_entity_with_episodes_found(
        self, mock_settings, mock_driver, mock_session, mock_result, user_id
    ):
        """Test successful entity retrieval with episodes."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                mock_session.run.return_value = mock_result
                mock_result.data.return_value = [
                    {
                        "entity": {
                            "id": "entity-1",
                            "name": "John Doe",
                            "episodes": [
                                {"id": "ep-1", "title": "Meeting"},
                                {"id": "ep-2", "title": "Conference"},
                            ],
                        }
                    }
                ]

                service = Neo4jService()
                await service.connect()

                entity = await service.get_entity_with_episodes(
                    entity_id="entity-1",
                    user_id=user_id,
                    episode_limit=10,
                )

                assert entity is not None
                assert entity["id"] == "entity-1"
                assert len(entity["episodes"]) == 2

    @pytest.mark.asyncio
    async def test_get_entity_with_episodes_not_found(
        self, mock_settings, mock_driver, mock_session, mock_result, user_id
    ):
        """Test entity retrieval when not found."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                mock_session.run.return_value = mock_result
                mock_result.data.return_value = []

                service = Neo4jService()
                await service.connect()

                entity = await service.get_entity_with_episodes(
                    entity_id="nonexistent",
                    user_id=user_id,
                )

                assert entity is None


# ==============================================================================
# Path Finding Tests
# ==============================================================================

class TestNeo4jServiceFindPath:
    """Tests for Neo4jService find_path_between_entities method."""

    @pytest.mark.asyncio
    async def test_find_path_success(
        self, mock_settings, mock_driver, mock_session, mock_result, user_id
    ):
        """Test successful path finding between entities."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                mock_session.run.return_value = mock_result
                mock_result.data.return_value = [
                    {
                        "nodes": [
                            {"id": "entity-1", "name": "Alice"},
                            {"id": "entity-2", "name": "Bob"},
                        ],
                        "relationship_types": ["KNOWS"],
                    }
                ]

                service = Neo4jService()
                await service.connect()

                paths = await service.find_path_between_entities(
                    from_entity_id="entity-1",
                    to_entity_id="entity-2",
                    user_id=user_id,
                    max_depth=4,
                )

                assert len(paths) == 1
                assert len(paths[0]["nodes"]) == 2
                assert paths[0]["relationship_types"] == ["KNOWS"]

    @pytest.mark.asyncio
    async def test_find_path_no_path_exists(
        self, mock_settings, mock_driver, mock_session, mock_result, user_id
    ):
        """Test path finding when no path exists."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            with patch("backend.graph.service.AsyncGraphDatabase") as mock_adb:
                mock_adb.driver.return_value = mock_driver
                mock_driver.session.return_value = mock_session
                mock_session.run.return_value = mock_result
                mock_result.data.return_value = []

                service = Neo4jService()
                await service.connect()

                paths = await service.find_path_between_entities(
                    from_entity_id="entity-1",
                    to_entity_id="entity-3",
                    user_id=user_id,
                )

                assert paths == []


# ==============================================================================
# Graceful Degradation Tests
# ==============================================================================

class TestNeo4jServiceGracefulDegradation:
    """Tests for graceful degradation when Neo4j is not configured."""

    @pytest.mark.asyncio
    async def test_all_methods_handle_no_connection(self, mock_settings_no_neo4j):
        """Test that all methods handle missing Neo4j gracefully."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings_no_neo4j

            service = Neo4jService()

            # None of these should raise
            await service.connect()
            assert service.is_connected is False

            await service.setup_indexes()
            await service.setup_vector_index()

            await service.index_record(
                record_id="test",
                record_type="Entity",
                user_id="user-1",
                properties={"name": "Test"},
            )

            await service.create_relationship(
                from_id="a",
                from_type="Entity",
                to_id="b",
                to_type="Entity",
                relationship_type="RELATES_TO",
            )

            results = await service.query("MATCH (n) RETURN n")
            assert results == []

            search_results = await service.semantic_search(
                embedding=[0.1] * 10,
                user_id="user-1",
            )
            assert search_results == []

            count = await service.rebuild_from_storage([], "user-1")
            assert count == 0

            await service.close()

    @pytest.mark.asyncio
    async def test_get_session_raises_when_not_connected(self, mock_settings):
        """Test that _get_session raises RuntimeError when not connected."""
        with patch("backend.graph.service.get_settings") as mock_get_settings:
            mock_get_settings.return_value = mock_settings

            service = Neo4jService()

            with pytest.raises(RuntimeError) as exc_info:
                await service._get_session()

            assert "not connected" in str(exc_info.value).lower()
