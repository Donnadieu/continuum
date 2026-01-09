"""Tests for ConfidenceScoringService business logic."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.services.confidence import (
    ConfidenceScoringService,
    DEFAULT_CONFIDENCE_THRESHOLD,
    RELATIONSHIP_CONFIDENCE_THRESHOLD,
    EPISODE_SIGNIFICANCE_THRESHOLD,
)


class TestConfidenceScoringService:
    """Tests for ConfidenceScoringService class."""

    @pytest.fixture
    def mock_neo4j(self):
        """Create mock Neo4j service."""
        neo4j = MagicMock()
        neo4j.is_connected = True
        neo4j.query = AsyncMock(return_value=[])
        return neo4j

    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        session.execute = AsyncMock()
        session.flush = AsyncMock()
        session.refresh = AsyncMock()
        session.add = MagicMock()
        return session

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = MagicMock()
        storage.delete_memory = AsyncMock()
        return storage

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def service(self, mock_neo4j, mock_session, mock_storage):
        """Create a ConfidenceScoringService with mocked dependencies."""
        return ConfidenceScoringService(
            session=mock_session,
            neo4j_service=mock_neo4j,
            storage_service=mock_storage,
        )

    # Test get_low_confidence_entities

    @pytest.mark.asyncio
    async def test_get_low_confidence_entities_success(self, service, user_id):
        """Test getting low confidence entities returns results."""
        expected_entities = [
            {
                "id": str(uuid4()),
                "type": "person",
                "name": "John Doe",
                "confidence": 0.5,
                "is_verified": False,
            },
            {
                "id": str(uuid4()),
                "type": "organization",
                "name": "Acme Inc",
                "confidence": 0.3,
                "is_verified": False,
            },
        ]
        service.neo4j.query = AsyncMock(return_value=expected_entities)

        results = await service.get_low_confidence_entities(user_id, threshold=0.7)

        assert len(results) == 2
        assert results[0]["name"] == "John Doe"
        assert results[1]["name"] == "Acme Inc"
        service.neo4j.query.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_low_confidence_entities_respects_threshold(self, service, user_id):
        """Test threshold parameter is passed correctly to Neo4j query."""
        service.neo4j.query = AsyncMock(return_value=[])

        await service.get_low_confidence_entities(user_id, threshold=0.5)

        call_args = service.neo4j.query.call_args
        params = call_args[0][1]
        assert params["threshold"] == 0.5

    @pytest.mark.asyncio
    async def test_get_low_confidence_entities_respects_limit(self, service, user_id):
        """Test limit parameter is passed correctly to Neo4j query."""
        service.neo4j.query = AsyncMock(return_value=[])

        await service.get_low_confidence_entities(user_id, limit=25)

        call_args = service.neo4j.query.call_args
        params = call_args[0][1]
        assert params["limit"] == 25

    @pytest.mark.asyncio
    async def test_get_low_confidence_entities_neo4j_not_connected(self, service, user_id):
        """Test returns empty list when Neo4j is not connected."""
        service.neo4j.is_connected = False

        results = await service.get_low_confidence_entities(user_id)

        assert results == []
        service.neo4j.query.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_low_confidence_entities_no_neo4j(self, mock_session, user_id):
        """Test returns empty list when Neo4j is None."""
        service = ConfidenceScoringService(session=mock_session, neo4j_service=None)

        results = await service.get_low_confidence_entities(user_id)

        assert results == []

    # Test get_untyped_relationships

    @pytest.mark.asyncio
    async def test_get_untyped_relationships_success(self, service, user_id):
        """Test getting untyped relationships returns results."""
        expected_relationships = [
            {
                "from_id": str(uuid4()),
                "from_name": "John",
                "to_id": str(uuid4()),
                "to_name": "Jane",
                "relationship_type": "UNKNOWN",
            },
        ]
        service.neo4j.query = AsyncMock(return_value=expected_relationships)

        results = await service.get_untyped_relationships(user_id)

        assert len(results) == 1
        assert results[0]["from_name"] == "John"
        assert results[0]["to_name"] == "Jane"

    @pytest.mark.asyncio
    async def test_get_untyped_relationships_neo4j_not_connected(self, service, user_id):
        """Test returns empty list when Neo4j is not connected."""
        service.neo4j.is_connected = False

        results = await service.get_untyped_relationships(user_id)

        assert results == []

    # Test get_episodes_needing_significance

    @pytest.mark.asyncio
    async def test_get_episodes_needing_significance_success(self, service, user_id):
        """Test getting episodes needing significance returns results."""
        expected_episodes = [
            {
                "id": str(uuid4()),
                "summary": "Meeting with team",
                "significance_score": 0.5,
                "occurred_at": "2024-01-15",
            },
        ]
        service.neo4j.query = AsyncMock(return_value=expected_episodes)

        results = await service.get_episodes_needing_significance(user_id)

        assert len(results) == 1
        assert results[0]["summary"] == "Meeting with team"
        assert results[0]["significance_score"] == 0.5

    @pytest.mark.asyncio
    async def test_get_episodes_needing_significance_neo4j_not_connected(self, service, user_id):
        """Test returns empty list when Neo4j is not connected."""
        service.neo4j.is_connected = False

        results = await service.get_episodes_needing_significance(user_id)

        assert results == []

    # Test find_potential_duplicates

    @pytest.mark.asyncio
    async def test_find_potential_duplicates_success(self, service, user_id):
        """Test finding potential duplicates returns results."""
        # The query returns these keys and the method transforms them
        expected_results = [
            {
                "id1": str(uuid4()),
                "name1": "John",
                "id2": str(uuid4()),
                "name2": "John Smith",
                "entity_type": "person",
            },
        ]
        service.neo4j.query = AsyncMock(return_value=expected_results)

        results = await service.find_potential_duplicates(user_id)

        # Results are transformed to list of tuples
        assert len(results) == 1
        entity1, entity2 = results[0]
        assert entity1["name"] == "John"
        assert entity2["name"] == "John Smith"

    @pytest.mark.asyncio
    async def test_find_potential_duplicates_neo4j_not_connected(self, service, user_id):
        """Test returns empty list when Neo4j is not connected."""
        service.neo4j.is_connected = False

        results = await service.find_potential_duplicates(user_id)

        assert results == []


class TestPromptGeneration:
    """Tests for prompt generation methods."""

    @pytest.fixture
    def mock_neo4j(self):
        """Create mock Neo4j service."""
        neo4j = MagicMock()
        neo4j.is_connected = True
        neo4j.query = AsyncMock(return_value=[])
        return neo4j

    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        session.execute = AsyncMock()
        session.flush = AsyncMock()
        session.refresh = AsyncMock()
        session.add = MagicMock()
        return session

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def service(self, mock_neo4j, mock_session):
        """Create a ConfidenceScoringService with mocked dependencies."""
        return ConfidenceScoringService(
            session=mock_session,
            neo4j_service=mock_neo4j,
        )

    @pytest.mark.asyncio
    async def test_generate_prompts_for_user_creates_prompts(self, service, user_id):
        """Test generate_prompts_for_user creates prompts for various types."""
        # Setup mock data for each type
        service.neo4j.query = AsyncMock(side_effect=[
            # Low confidence entities
            [{"id": str(uuid4()), "name": "Acme", "type": "organization", "confidence": 0.5}],
            # Untyped relationships
            [{"from_id": str(uuid4()), "from_name": "John", "to_id": str(uuid4()), "to_name": "Jane"}],
            # Episodes needing significance
            [{"id": str(uuid4()), "summary": "Meeting", "significance_score": 0.5}],
            # Potential duplicates
            [{"entity1_id": str(uuid4()), "entity1_name": "John", "entity2_id": str(uuid4()), "entity2_name": "John Smith", "entity1_type": "person"}],
        ])

        # Mock the prompt queue to track created prompts
        created_prompts = []
        original_create = service.prompt_queue.create_prompt

        async def track_create(*args, **kwargs):
            prompt = MagicMock()
            prompt.id = uuid4()
            created_prompts.append(kwargs)
            return prompt

        service.prompt_queue.create_prompt = track_create
        service.prompt_queue.has_existing_prompt = AsyncMock(return_value=False)

        count = await service.generate_prompts_for_user(user_id, max_prompts=10)

        assert count >= 1  # At least some prompts created

    @pytest.mark.asyncio
    async def test_generate_prompts_for_user_respects_max_prompts(self, service, user_id):
        """Test generate_prompts_for_user respects max_prompts limit."""
        # Setup mock data to return many items
        many_entities = [
            {"id": str(uuid4()), "name": f"Entity {i}", "type": "person", "confidence": 0.3}
            for i in range(10)
        ]
        service.neo4j.query = AsyncMock(side_effect=[
            many_entities,  # Low confidence entities
            [],  # Untyped relationships
            [],  # Episodes
            [],  # Duplicates
        ])

        # Mock the prompt queue
        service.prompt_queue.create_prompt = AsyncMock(return_value=MagicMock(id=uuid4()))
        service.prompt_queue.has_existing_prompt = AsyncMock(return_value=False)

        count = await service.generate_prompts_for_user(user_id, max_prompts=3)

        assert count <= 3

    @pytest.mark.asyncio
    async def test_generate_prompts_for_user_empty_results(self, service, user_id):
        """Test generate_prompts_for_user with no items returns 0."""
        service.neo4j.query = AsyncMock(return_value=[])

        count = await service.generate_prompts_for_user(user_id)

        assert count == 0

    @pytest.mark.asyncio
    async def test_generate_prompts_for_user_skips_existing_prompts(self, service, user_id):
        """Test generate_prompts_for_user skips entities with existing pending prompts."""
        service.neo4j.query = AsyncMock(side_effect=[
            [{"id": str(uuid4()), "name": "Test", "type": "person", "confidence": 0.3}],
            [],
            [],
            [],
        ])
        service.prompt_queue.has_existing_prompt = AsyncMock(return_value=True)
        service.prompt_queue.create_prompt = AsyncMock()

        count = await service.generate_prompts_for_user(user_id)

        assert count == 0
        service.prompt_queue.create_prompt.assert_not_called()


class TestApplyAnswerToGraph:
    """Tests for apply_answer_to_graph method."""

    @pytest.fixture
    def mock_neo4j(self):
        """Create mock Neo4j service."""
        neo4j = MagicMock()
        neo4j.is_connected = True
        neo4j.query = AsyncMock(return_value=[{"success": True}])
        return neo4j

    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        return AsyncMock()

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = MagicMock()
        storage.read_memory = AsyncMock(return_value=None)
        storage.write_memory = AsyncMock()
        storage.delete_memory = AsyncMock()
        return storage

    @pytest.fixture
    def user_id(self):
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def service(self, mock_neo4j, mock_session, mock_storage):
        """Create a ConfidenceScoringService with mocked dependencies."""
        return ConfidenceScoringService(
            session=mock_session,
            neo4j_service=mock_neo4j,
            storage_service=mock_storage,
        )

    @pytest.mark.asyncio
    async def test_apply_answer_confirmation_correct(self, service, user_id):
        """Test applying 'correct' confirmation answer."""
        entity_id = f"urn:continuum:entity:{user_id}:test123"

        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id=entity_id,
            prompt_type="confirmation",
            answer="correct",
        )

        assert result is True
        service.neo4j.query.assert_called()

    @pytest.mark.asyncio
    async def test_apply_answer_confirmation_incorrect(self, service, user_id):
        """Test applying 'incorrect' confirmation answer (deletes entity)."""
        entity_id = f"urn:continuum:entity:{user_id}:test123"

        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id=entity_id,
            prompt_type="confirmation",
            answer="incorrect",
        )

        # Entity should be deleted
        assert result is True

    @pytest.mark.asyncio
    async def test_apply_answer_relationship(self, service, user_id):
        """Test applying relationship type answer."""
        entity_id = f"urn:continuum:entity:{user_id}:test123"

        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id=entity_id,
            prompt_type="relationship",
            answer="colleague",
        )

        assert result is True
        service.neo4j.query.assert_called()

    @pytest.mark.asyncio
    async def test_apply_answer_significance(self, service, user_id):
        """Test applying significance answer."""
        entity_id = f"urn:continuum:entity:{user_id}:test123"

        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id=entity_id,
            prompt_type="significance",
            answer="major",
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_apply_answer_disambiguation_same(self, service, user_id):
        """Test applying 'same' disambiguation answer (merges entities)."""
        entity_id = f"urn:continuum:entity:{user_id}:test123"

        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id=entity_id,
            prompt_type="disambiguation",
            answer="same",
            custom_input=f"urn:continuum:entity:{user_id}:other456",
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_apply_answer_disambiguation_different(self, service, user_id):
        """Test applying 'different' disambiguation answer."""
        entity_id = f"urn:continuum:entity:{user_id}:test123"

        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id=entity_id,
            prompt_type="disambiguation",
            answer="different",
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_apply_answer_preference(self, service, user_id):
        """Test applying preference answer."""
        entity_id = f"urn:continuum:entity:{user_id}:test123"

        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id=entity_id,
            prompt_type="preference",
            answer="strong_like",
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_apply_answer_no_neo4j(self, mock_session, mock_storage, user_id):
        """Test returns False when Neo4j is not available."""
        service = ConfidenceScoringService(
            session=mock_session,
            neo4j_service=None,
            storage_service=mock_storage,
        )

        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id="test",
            prompt_type="confirmation",
            answer="correct",
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_apply_answer_unknown_prompt_type(self, service, user_id):
        """Test unknown prompt types are silently handled (returns True)."""
        # Note: The implementation returns True even for unknown types
        # as it doesn't explicitly handle/reject them
        result = await service.apply_answer_to_graph(
            user_id=user_id,
            entity_id="test",
            prompt_type="unknown_type",
            answer="test",
        )

        assert result is True


class TestConstants:
    """Tests for module-level constants."""

    def test_default_confidence_threshold(self):
        """Test DEFAULT_CONFIDENCE_THRESHOLD is reasonable."""
        assert DEFAULT_CONFIDENCE_THRESHOLD == 0.7
        assert 0 < DEFAULT_CONFIDENCE_THRESHOLD < 1

    def test_relationship_confidence_threshold(self):
        """Test RELATIONSHIP_CONFIDENCE_THRESHOLD is reasonable."""
        assert RELATIONSHIP_CONFIDENCE_THRESHOLD == 0.5
        assert 0 < RELATIONSHIP_CONFIDENCE_THRESHOLD < 1

    def test_episode_significance_threshold(self):
        """Test EPISODE_SIGNIFICANCE_THRESHOLD is reasonable."""
        assert EPISODE_SIGNIFICANCE_THRESHOLD == 0.5
        assert 0 < EPISODE_SIGNIFICANCE_THRESHOLD < 1


class TestServiceInitialization:
    """Tests for service initialization."""

    def test_init_with_all_dependencies(self):
        """Test service initializes with all dependencies."""
        session = AsyncMock()
        neo4j = MagicMock()
        storage = MagicMock()

        service = ConfidenceScoringService(
            session=session,
            neo4j_service=neo4j,
            storage_service=storage,
        )

        assert service.session is session
        assert service.neo4j is neo4j
        assert service.storage is storage
        assert service.prompt_queue is not None

    def test_init_with_minimal_dependencies(self):
        """Test service initializes with just session."""
        session = AsyncMock()

        service = ConfidenceScoringService(session=session)

        assert service.session is session
        assert service.neo4j is None
        assert service.storage is None
        assert service.prompt_queue is not None

    def test_prompt_queue_uses_same_session(self):
        """Test prompt queue uses the same session."""
        session = AsyncMock()

        service = ConfidenceScoringService(session=session)

        assert service.prompt_queue.session is session
