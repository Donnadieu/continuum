"""Tests for the RelationshipExtractor."""

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.extractors.relationship import RelationshipExtractor


class TestRelationshipExtractor:
    """Tests for RelationshipExtractor class."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        llm = MagicMock()
        llm.generate = AsyncMock()
        return llm

    @pytest.fixture
    def mock_storage(self):
        """Create a mock storage service."""
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path/to/memory.json")
        storage.read_memory = AsyncMock(return_value=None)
        return storage

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.connect = AsyncMock()
        graph.query = AsyncMock(return_value=[])
        graph.create_relationship = AsyncMock()
        return graph

    @pytest.fixture
    def extractor(self, mock_llm, mock_storage, mock_graph):
        """Create a RelationshipExtractor with mocks."""
        return RelationshipExtractor(
            llm=mock_llm,
            storage=mock_storage,
            graph=mock_graph,
        )

    @pytest.fixture
    def test_user_id(self):
        """Generate a test user ID."""
        return str(uuid4())

    @pytest.fixture
    def sample_llm_response(self):
        """Sample LLM response with extracted relationships."""
        return json.dumps([
            {
                "person_name": "John Smith",
                "relationship_type": "colleague",
                "relationship_subtype": "team lead",
                "trust_level": "high",
                "emotional_valence": "positive",
                "how_met": "Work project",
                "context": "Works closely with user on engineering projects",
                "confidence": 0.85,
            },
            {
                "person_name": "Jane Doe",
                "relationship_type": "friend",
                "relationship_subtype": None,
                "trust_level": "medium",
                "emotional_valence": "positive",
                "how_met": "Conference",
                "context": "Met at a tech conference, keep in touch",
                "confidence": 0.7,
            },
        ])

    @pytest.mark.asyncio
    async def test_extract_from_raw_success(
        self, extractor, mock_llm, sample_llm_response
    ):
        """Test successful extraction from raw content."""
        mock_llm.generate.return_value = sample_llm_response

        content = "Email from John Smith about the project meeting next week."
        known_people = [{"id": "person-1", "name": "John Smith"}]

        relationships = await extractor.extract_from_raw(
            content=content,
            known_people=known_people,
        )

        assert len(relationships) == 2
        assert relationships[0]["person_name"] == "John Smith"
        assert relationships[0]["relationship_type"] == "colleague"
        assert relationships[0]["confidence"] == 0.85
        assert relationships[1]["person_name"] == "Jane Doe"
        assert relationships[1]["relationship_type"] == "friend"

        # Verify LLM was called
        mock_llm.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_extract_from_raw_empty_content(self, extractor, mock_llm):
        """Test extraction with empty content returns empty list."""
        relationships = await extractor.extract_from_raw(
            content="",
            known_people=[],
        )

        assert relationships == []
        mock_llm.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_extract_from_raw_whitespace_content(self, extractor, mock_llm):
        """Test extraction with whitespace-only content."""
        relationships = await extractor.extract_from_raw(
            content="   \n\t  ",
            known_people=[],
        )

        assert relationships == []
        mock_llm.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_extract_from_raw_no_known_people(
        self, extractor, mock_llm, sample_llm_response
    ):
        """Test extraction without known people context."""
        mock_llm.generate.return_value = sample_llm_response

        relationships = await extractor.extract_from_raw(
            content="Meeting notes from yesterday",
            known_people=[],
        )

        assert len(relationships) == 2
        # Check that "None" is used for known_people in prompt
        call_args = mock_llm.generate.call_args
        assert "None" in call_args[1]["prompt"]

    @pytest.mark.asyncio
    async def test_extract_from_raw_llm_error(self, extractor, mock_llm):
        """Test handling of LLM errors."""
        mock_llm.generate.side_effect = Exception("LLM API error")

        relationships = await extractor.extract_from_raw(
            content="Some content",
            known_people=[],
        )

        assert relationships == []

    @pytest.mark.asyncio
    async def test_extract_from_raw_invalid_json_response(
        self, extractor, mock_llm
    ):
        """Test handling of invalid JSON in LLM response."""
        mock_llm.generate.return_value = "This is not valid JSON"

        relationships = await extractor.extract_from_raw(
            content="Some content",
            known_people=[],
        )

        assert relationships == []

    @pytest.mark.asyncio
    async def test_extract_from_raw_json_in_markdown(self, extractor, mock_llm):
        """Test parsing JSON from markdown code block."""
        json_data = [{"person_name": "Bob", "relationship_type": "colleague"}]
        mock_llm.generate.return_value = f"```json\n{json.dumps(json_data)}\n```"

        relationships = await extractor.extract_from_raw(
            content="Some content",
            known_people=[],
        )

        assert len(relationships) == 1
        assert relationships[0]["person_name"] == "Bob"

    @pytest.mark.asyncio
    async def test_validate_relationships_normalization(self, extractor, mock_llm):
        """Test that relationship data is normalized."""
        mock_llm.generate.return_value = json.dumps([
            {
                "person_name": "Test Person",
                "relationship_type": "INVALID_TYPE",  # Should become acquaintance
                "trust_level": "INVALID",  # Should become unknown
                "emotional_valence": "INVALID",  # Should become neutral
                "confidence": 1.5,  # Should be clamped to 1.0
            },
        ])

        relationships = await extractor.extract_from_raw(
            content="Some content",
            known_people=[],
        )

        assert len(relationships) == 1
        assert relationships[0]["relationship_type"] == "acquaintance"
        assert relationships[0]["trust_level"] == "unknown"
        assert relationships[0]["emotional_valence"] == "neutral"
        assert relationships[0]["confidence"] == 1.0

    @pytest.mark.asyncio
    async def test_validate_relationships_missing_name(self, extractor, mock_llm):
        """Test that relationships without names are filtered out."""
        mock_llm.generate.return_value = json.dumps([
            {
                "person_name": "",
                "relationship_type": "colleague",
            },
            {
                "person_name": "Valid Person",
                "relationship_type": "friend",
            },
        ])

        relationships = await extractor.extract_from_raw(
            content="Some content",
            known_people=[],
        )

        assert len(relationships) == 1
        assert relationships[0]["person_name"] == "Valid Person"


class TestRelationshipExtractorWithProvenance:
    """Tests for relationship extraction with provenance tracking."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        llm = MagicMock()
        llm.generate = AsyncMock()
        return llm

    @pytest.fixture
    def mock_storage(self):
        """Create a mock storage service."""
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path/to/memory.json")
        return storage

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.connect = AsyncMock()
        graph.query = AsyncMock(return_value=[])
        graph.create_relationship = AsyncMock()
        return graph

    @pytest.fixture
    def mock_memory_service(self):
        """Create a mock MemoryService."""
        service = MagicMock()
        service.save_evidence = AsyncMock(return_value="evidence-id")
        service.save_relationship = AsyncMock(return_value="relationship-id")
        service.save_person = AsyncMock(return_value="person-id")
        service.get_person = AsyncMock(return_value=None)
        service.list_persons = AsyncMock(return_value=[])
        return service

    @pytest.fixture
    def extractor(self, mock_llm, mock_storage, mock_graph, mock_memory_service):
        """Create a RelationshipExtractor with mocks."""
        return RelationshipExtractor(
            llm=mock_llm,
            storage=mock_storage,
            graph=mock_graph,
            memory_service=mock_memory_service,
        )

    @pytest.fixture
    def test_user_id(self):
        """Generate a test user ID."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_create_relationship_with_provenance(
        self, extractor, mock_memory_service, test_user_id
    ):
        """Test creating relationship with evidence records."""
        relationship = {
            "person_name": "John Smith",
            "relationship_type": "colleague",
            "relationship_subtype": "manager",
            "trust_level": "high",
            "emotional_valence": "positive",
            "how_met": "work",
            "context": "Works on same team",
            "confidence": 0.9,
        }

        rel_record, evidence = await extractor._create_relationship_with_provenance(
            user_id=test_user_id,
            relationship=relationship,
            source_type="email",
            source_integration="gmail",
            source_artifact_id="artifact-123",
            extracted_text="John Smith mentioned in email",
        )

        assert rel_record is not None
        assert evidence is not None
        # RelationshipRecord is returned, not ClaimRecord
        assert rel_record.type_name == "RelationshipRecord"
        assert evidence.source_type == "email"
        assert evidence.source_integration == "gmail"

        # Verify MemoryService was called (evidence + relationship)
        mock_memory_service.save_evidence.assert_called_once()
        mock_memory_service.save_relationship.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_relationship_with_provenance_storage_error(
        self, extractor, mock_memory_service, test_user_id
    ):
        """Test handling storage errors during provenance creation."""
        mock_memory_service.save_evidence.side_effect = Exception("Storage error")

        relationship = {
            "person_name": "John Smith",
            "relationship_type": "colleague",
            "confidence": 0.8,
        }

        rel_record, evidence = await extractor._create_relationship_with_provenance(
            user_id=test_user_id,
            relationship=relationship,
            source_type="email",
            source_integration="gmail",
            source_artifact_id="artifact-123",
            extracted_text="Some text",
        )

        assert rel_record is None
        assert evidence is None


class TestRelationshipExtractorGraphOperations:
    """Tests for graph operations in relationship extraction."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        llm = MagicMock()
        llm.generate = AsyncMock()
        return llm

    @pytest.fixture
    def mock_storage(self):
        """Create a mock storage service."""
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path/to/memory.json")
        return storage

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.connect = AsyncMock()
        graph.query = AsyncMock(return_value=[])
        graph.create_relationship = AsyncMock()
        return graph

    @pytest.fixture
    def extractor(self, mock_llm, mock_storage, mock_graph):
        """Create a RelationshipExtractor with mocks."""
        return RelationshipExtractor(
            llm=mock_llm,
            storage=mock_storage,
            graph=mock_graph,
        )

    @pytest.fixture
    def test_user_id(self):
        """Generate a test user ID."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_lookup_person_node_found(
        self, extractor, mock_graph, test_user_id
    ):
        """Test successful person node lookup."""
        mock_graph.query.return_value = [
            {"person": {"id": "person-123", "canonical_name": "John Smith"}}
        ]

        result = await extractor._graph_ops.lookup_person_node(
            user_id=test_user_id,
            person_name="John Smith",
        )

        assert result is not None
        assert result["id"] == "person-123"
        mock_graph.query.assert_called_once()

    @pytest.mark.asyncio
    async def test_lookup_person_node_not_found(
        self, extractor, mock_graph, test_user_id
    ):
        """Test person node not found."""
        mock_graph.query.return_value = []

        result = await extractor._graph_ops.lookup_person_node(
            user_id=test_user_id,
            person_name="Unknown Person",
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_lookup_person_node_graph_not_connected(
        self, extractor, mock_graph, test_user_id
    ):
        """Test lookup when graph is not connected."""
        mock_graph.is_connected = False
        mock_graph.connect = AsyncMock()  # Connect fails silently

        result = await extractor._graph_ops.lookup_person_node(
            user_id=test_user_id,
            person_name="John Smith",
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_create_knows_edge_success(
        self, extractor, mock_graph, test_user_id
    ):
        """Test successful KNOWS edge creation."""
        relationship = {
            "relationship_type": "colleague",
            "relationship_subtype": "team lead",
            "trust_level": "high",
            "emotional_valence": "positive",
            "how_met": "work",
            "confidence": 0.9,
        }

        result = await extractor._graph_ops.create_knows_edge(
            user_id=test_user_id,
            user_entity_id="user-entity-123",
            person_entity_id="person-entity-456",
            relationship=relationship,
        )

        assert result is True
        mock_graph.create_relationship.assert_called_once()

        # Verify relationship properties
        call_args = mock_graph.create_relationship.call_args
        assert call_args[1]["from_id"] == "user-entity-123"
        assert call_args[1]["to_id"] == "person-entity-456"
        assert call_args[1]["relationship_type"] == "KNOWS"
        assert call_args[1]["properties"]["trust_level"] == "high"

    @pytest.mark.asyncio
    async def test_create_knows_edge_graph_error(
        self, extractor, mock_graph, test_user_id
    ):
        """Test handling graph errors during edge creation."""
        mock_graph.create_relationship.side_effect = Exception("Graph error")

        relationship = {
            "relationship_type": "friend",
            "trust_level": "medium",
            "emotional_valence": "positive",
            "confidence": 0.7,
        }

        result = await extractor._graph_ops.create_knows_edge(
            user_id=test_user_id,
            user_entity_id="user-123",
            person_entity_id="person-456",
            relationship=relationship,
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_get_known_people_from_graph(
        self, extractor, mock_graph, test_user_id
    ):
        """Test getting known people from graph."""
        mock_graph.query.return_value = [
            {"id": "person-1", "name": "John Smith"},
            {"id": "person-2", "name": "Jane Doe"},
        ]

        result = await extractor._graph_ops.get_known_people(test_user_id)

        assert len(result) == 2
        assert result[0]["name"] == "John Smith"
        assert result[1]["name"] == "Jane Doe"

    @pytest.mark.asyncio
    async def test_get_user_entity_id(self, extractor, mock_graph, test_user_id):
        """Test getting user's entity ID."""
        mock_graph.query.return_value = [{"id": "user-entity-123"}]

        result = await extractor._graph_ops.get_user_entity_id(test_user_id)

        assert result == "user-entity-123"


class TestRelationshipEdgeUpdate:
    """Tests for updating existing relationship edges."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        llm = MagicMock()
        llm.generate = AsyncMock()
        return llm

    @pytest.fixture
    def mock_storage(self):
        """Create a mock storage service."""
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path/to/memory.json")
        return storage

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.connect = AsyncMock()
        graph.query = AsyncMock(return_value=[])
        graph.create_relationship = AsyncMock()
        return graph

    @pytest.fixture
    def extractor(self, mock_llm, mock_storage, mock_graph):
        """Create a RelationshipExtractor with mocks."""
        return RelationshipExtractor(
            llm=mock_llm,
            storage=mock_storage,
            graph=mock_graph,
        )

    @pytest.fixture
    def test_user_id(self):
        """Generate a test user ID."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_create_knows_edge_updates_properties(
        self, extractor, mock_graph, test_user_id
    ):
        """Test that KNOWS edge creation includes all relationship properties."""
        relationship = {
            "person_name": "John Smith",
            "relationship_type": "colleague",
            "relationship_subtype": "manager",
            "trust_level": "high",
            "emotional_valence": "positive",
            "how_met": "work project",
            "confidence": 0.95,
        }

        result = await extractor._graph_ops.create_knows_edge(
            user_id=test_user_id,
            user_entity_id="user-entity-1",
            person_entity_id="person-entity-2",
            relationship=relationship,
        )

        assert result is True
        mock_graph.create_relationship.assert_called_once()

        call_kwargs = mock_graph.create_relationship.call_args[1]
        props = call_kwargs["properties"]

        # All relationship properties should be included
        assert props["relationship_type"] == "colleague"
        assert props["relationship_subtype"] == "manager"
        assert props["trust_level"] == "high"
        assert props["emotional_valence"] == "positive"
        assert props["how_met"] == "work project"
        assert props["confidence"] == 0.95
        assert "updated_at" in props

    @pytest.mark.asyncio
    async def test_create_knows_edge_with_changed_relationship_type(
        self, extractor, mock_graph, test_user_id
    ):
        """Test creating edge when relationship type changes (e.g., colleague to friend)."""
        # First relationship
        relationship1 = {
            "person_name": "John Smith",
            "relationship_type": "colleague",
            "trust_level": "medium",
            "emotional_valence": "neutral",
            "confidence": 0.7,
        }

        await extractor._graph_ops.create_knows_edge(
            user_id=test_user_id,
            user_entity_id="user-entity-1",
            person_entity_id="person-entity-2",
            relationship=relationship1,
        )

        # Second relationship with updated type
        relationship2 = {
            "person_name": "John Smith",
            "relationship_type": "friend",  # Changed from colleague
            "trust_level": "high",  # Changed
            "emotional_valence": "positive",  # Changed
            "confidence": 0.9,  # Higher confidence
        }

        result = await extractor._graph_ops.create_knows_edge(
            user_id=test_user_id,
            user_entity_id="user-entity-1",
            person_entity_id="person-entity-2",
            relationship=relationship2,
        )

        assert result is True
        assert mock_graph.create_relationship.call_count == 2

        # Verify second call has updated properties
        second_call = mock_graph.create_relationship.call_args_list[1][1]
        assert second_call["properties"]["relationship_type"] == "friend"
        assert second_call["properties"]["trust_level"] == "high"


class TestRelationshipExtractorProcessForUser:
    """Tests for the main process_for_user method."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        llm = MagicMock()
        llm.generate = AsyncMock()
        return llm

    @pytest.fixture
    def mock_storage(self):
        """Create a mock storage service."""
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path/to/memory.json")
        return storage

    @pytest.fixture
    def mock_graph(self):
        """Create a mock Neo4j service."""
        graph = MagicMock()
        graph.is_connected = True
        graph.connect = AsyncMock()
        graph.query = AsyncMock(return_value=[])
        graph.create_relationship = AsyncMock()
        return graph

    @pytest.fixture
    def mock_memory_service(self):
        """Create a mock MemoryService."""
        service = MagicMock()
        service.save_evidence = AsyncMock(return_value="evidence-id")
        service.save_relationship = AsyncMock(return_value="relationship-id")
        service.save_person = AsyncMock(return_value="person-id")
        service.get_person = AsyncMock(return_value=None)
        service.list_persons = AsyncMock(return_value=[])
        return service

    @pytest.fixture
    def extractor(self, mock_llm, mock_storage, mock_graph, mock_memory_service):
        """Create a RelationshipExtractor with mocks."""
        return RelationshipExtractor(
            llm=mock_llm,
            storage=mock_storage,
            graph=mock_graph,
            memory_service=mock_memory_service,
        )

    @pytest.fixture
    def test_user_id(self):
        """Generate a test user ID."""
        return str(uuid4())

    @pytest.mark.asyncio
    async def test_process_for_user_full_flow(
        self, extractor, mock_llm, mock_graph, mock_storage, test_user_id
    ):
        """Test full processing flow with graph edge creation."""
        # Setup LLM response
        mock_llm.generate.return_value = json.dumps([
            {
                "person_name": "John Smith",
                "relationship_type": "colleague",
                "trust_level": "high",
                "emotional_valence": "positive",
                "context": "Works together",
                "confidence": 0.9,
            },
        ])

        # Setup graph responses
        mock_graph.query.side_effect = [
            # First call: get known people
            [{"id": "person-1", "name": "John Smith"}],
            # Second call: get user entity
            [{"id": "user-entity-123"}],
            # Third call: lookup person node
            [{"person": {"id": "person-1", "canonical_name": "John Smith"}}],
        ]

        result = await extractor.process_for_user(
            user_id=test_user_id,
            content="Email from John Smith about project updates",
            source_type="email",
            source_integration="gmail",
        )

        assert result["extracted_count"] == 1
        assert result["created_count"] == 1
        assert result["graph_edges_count"] == 1
        assert len(result["relationships"]) == 1
        assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_process_for_user_empty_content(self, extractor, test_user_id):
        """Test processing with empty content."""
        result = await extractor.process_for_user(
            user_id=test_user_id,
            content="",
        )

        assert result["extracted_count"] == 0
        assert result["created_count"] == 0
        assert "Empty content" in result["errors"][0]

    @pytest.mark.asyncio
    async def test_process_for_user_no_relationships_found(
        self, extractor, mock_llm, mock_graph, test_user_id
    ):
        """Test processing when no relationships are extracted."""
        mock_llm.generate.return_value = "[]"
        mock_graph.query.return_value = []

        result = await extractor.process_for_user(
            user_id=test_user_id,
            content="Some content with no people mentioned",
        )

        assert result["extracted_count"] == 0
        assert result["created_count"] == 0
        assert result["graph_edges_count"] == 0

    @pytest.mark.asyncio
    async def test_process_for_user_person_not_in_graph(
        self, extractor, mock_llm, mock_graph, mock_storage, test_user_id
    ):
        """Test processing when person is not in graph (no edge created)."""
        mock_llm.generate.return_value = json.dumps([
            {
                "person_name": "New Person",
                "relationship_type": "acquaintance",
                "trust_level": "low",
                "emotional_valence": "neutral",
                "confidence": 0.5,
            },
        ])

        mock_graph.query.side_effect = [
            [],  # get known people - empty
            [{"id": "user-entity-123"}],  # get user entity
            [],  # lookup person node - not found
        ]

        result = await extractor.process_for_user(
            user_id=test_user_id,
            content="Met a new person today",
        )

        assert result["extracted_count"] == 1
        assert result["created_count"] == 1
        assert result["graph_edges_count"] == 0  # No edge because person not in graph
        assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_process_for_user_no_user_entity(
        self, extractor, mock_llm, mock_graph, mock_storage, test_user_id
    ):
        """Test processing when user has no entity in graph."""
        mock_llm.generate.return_value = json.dumps([
            {
                "person_name": "John Smith",
                "relationship_type": "colleague",
                "confidence": 0.8,
            },
        ])

        mock_graph.query.side_effect = [
            [],  # get known people
            [],  # get user entity - not found
        ]

        result = await extractor.process_for_user(
            user_id=test_user_id,
            content="Email from John",
        )

        assert result["extracted_count"] == 1
        assert result["created_count"] == 1
        assert result["graph_edges_count"] == 0  # No edge because no user entity
