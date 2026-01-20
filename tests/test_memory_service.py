"""Tests for MemoryService - unified interface for memory operations.

Tests cover:
- Person CRUD operations (save, get, list)
- Episode operations (save, get, list)
- Relationship operations (save, get)
- Evidence operations (save, get)
- Name-based queries via Neo4j
- Semantic search via Neo4j vectors
- Index rebuilding from Storage
- Graceful degradation when Neo4j unavailable
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest

from backend.memory.schemas.episode import EpisodeRecord, EventType, Significance
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.schemas.person import PersonRecord
from backend.memory.schemas.relationship import (
    RelationshipRecord,
    RelationshipSubtype,
    RelationshipType,
    TrustLevel,
)
from backend.memory.service import (
    MEMORY_TYPE_EPISODE,
    MEMORY_TYPE_EVIDENCE,
    MEMORY_TYPE_PERSON,
    MEMORY_TYPE_RELATIONSHIP,
    MemoryService,
    get_memory_service,
)

# ==============================================================================
# Fixtures
# ==============================================================================


@pytest.fixture
def user_id() -> UUID:
    """Generate a test user ID."""
    return uuid4()


@pytest.fixture
def user_id_str(user_id: UUID) -> str:
    """User ID as string for record creation."""
    return str(user_id)


@pytest.fixture
def mock_storage() -> AsyncMock:
    """Create a mock StorageService."""
    storage = AsyncMock()
    storage.write_memory = AsyncMock(return_value="path/to/file.json")
    storage.read_memory = AsyncMock(return_value=None)
    storage.list_memories = AsyncMock(return_value=[])
    storage.read_memories_batch = AsyncMock(return_value=[])
    return storage


@pytest.fixture
def mock_graph() -> MagicMock:
    """Create a mock Neo4jService."""
    graph = MagicMock()
    graph.is_connected = True
    graph.index_record = AsyncMock()
    graph.create_relationship = AsyncMock()
    graph.query = AsyncMock(return_value=[])
    graph.semantic_search = AsyncMock(return_value=[])
    return graph


@pytest.fixture
def mock_graph_disconnected() -> MagicMock:
    """Create a disconnected mock Neo4jService."""
    graph = MagicMock()
    graph.is_connected = False
    return graph


@pytest.fixture
def service(mock_storage: AsyncMock, mock_graph: MagicMock) -> MemoryService:
    """Create a MemoryService with mocked dependencies."""
    return MemoryService(storage=mock_storage, graph=mock_graph)


@pytest.fixture
def service_no_graph(mock_storage: AsyncMock) -> MemoryService:
    """Create a MemoryService without Neo4j."""
    return MemoryService(storage=mock_storage, graph=None)


@pytest.fixture
def service_disconnected_graph(
    mock_storage: AsyncMock, mock_graph_disconnected: MagicMock
) -> MemoryService:
    """Create a MemoryService with disconnected Neo4j."""
    return MemoryService(storage=mock_storage, graph=mock_graph_disconnected)


@pytest.fixture
def sample_person(user_id_str: str) -> PersonRecord:
    """Create a sample PersonRecord."""
    return PersonRecord.create(
        user_id=user_id_str,
        canonical_name="John Doe",
        emails=["john@example.com"],
        confidence=0.85,
        source_type="email",
    )


@pytest.fixture
def sample_episode(user_id_str: str) -> EpisodeRecord:
    """Create a sample EpisodeRecord."""
    return EpisodeRecord.create(
        user_id=user_id_str,
        summary="Team meeting about Q1 planning",
        event_type=EventType.MEETING,
        occurred_at=datetime.now(UTC),
        significance=Significance.MODERATE,
        confidence=0.8,
        source_type="calendar",
    )


@pytest.fixture
def sample_relationship(user_id_str: str, sample_person: PersonRecord) -> RelationshipRecord:
    """Create a sample RelationshipRecord."""
    return RelationshipRecord.create(
        user_id=user_id_str,
        person_id=sample_person.id,
        relationship_type=RelationshipType.COLLEAGUE,
        relationship_subtype=RelationshipSubtype.PEER,
        trust_level=TrustLevel.MEDIUM,
        confidence=0.75,
    )


@pytest.fixture
def sample_evidence(user_id_str: str) -> EvidenceRecord:
    """Create a sample EvidenceRecord."""
    return EvidenceRecord.create(
        user_id=user_id_str,
        source_type="email",
        source_integration="gmail",
        source_id="msg-12345",
        extracted_text="Meeting scheduled for tomorrow at 3pm",
        occurred_at=datetime.now(UTC),
    )


# ==============================================================================
# Person Operations Tests
# ==============================================================================


class TestSavePerson:
    """Tests for MemoryService.save_person."""

    @pytest.mark.asyncio
    async def test_save_person_writes_to_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_person: PersonRecord,
    ):
        """Test that save_person writes to storage."""
        result = await service.save_person(user_id, sample_person)

        assert result == sample_person.id
        mock_storage.write_memory.assert_called_once()

        # Verify correct arguments
        call_args = mock_storage.write_memory.call_args
        assert call_args.kwargs["user_id"] == user_id
        assert call_args.kwargs["memory_type"] == MEMORY_TYPE_PERSON
        assert call_args.kwargs["data"] == sample_person

    @pytest.mark.asyncio
    async def test_save_person_indexes_in_neo4j(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
        sample_person: PersonRecord,
    ):
        """Test that save_person indexes in Neo4j when available."""
        await service.save_person(user_id, sample_person)

        mock_graph.index_record.assert_called_once()
        call_args = mock_graph.index_record.call_args
        assert call_args.kwargs["record_id"] == sample_person.id
        assert call_args.kwargs["record_type"] == "PersonRecord"
        assert call_args.kwargs["user_id"] == str(user_id)

    @pytest.mark.asyncio
    async def test_save_person_without_graph(
        self,
        service_no_graph: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_person: PersonRecord,
    ):
        """Test that save_person works without Neo4j."""
        result = await service_no_graph.save_person(user_id, sample_person)

        assert result == sample_person.id
        mock_storage.write_memory.assert_called_once()

    @pytest.mark.asyncio
    async def test_save_person_with_disconnected_graph(
        self,
        service_disconnected_graph: MemoryService,
        mock_storage: AsyncMock,
        mock_graph_disconnected: MagicMock,
        user_id: UUID,
        sample_person: PersonRecord,
    ):
        """Test that save_person skips indexing when graph is disconnected."""
        result = await service_disconnected_graph.save_person(user_id, sample_person)

        assert result == sample_person.id
        mock_storage.write_memory.assert_called_once()
        # index_record should not be called since is_connected is False
        assert not hasattr(mock_graph_disconnected, "index_record") or not mock_graph_disconnected.index_record.called


class TestGetPerson:
    """Tests for MemoryService.get_person."""

    @pytest.mark.asyncio
    async def test_get_person_retrieves_from_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_person: PersonRecord,
    ):
        """Test that get_person retrieves from storage."""
        mock_storage.read_memory.return_value = sample_person

        result = await service.get_person(user_id, sample_person.id)

        assert result == sample_person
        mock_storage.read_memory.assert_called_once()
        call_args = mock_storage.read_memory.call_args
        assert call_args.kwargs["user_id"] == user_id
        assert call_args.kwargs["memory_type"] == MEMORY_TYPE_PERSON
        assert call_args.kwargs["model_class"] == PersonRecord

    @pytest.mark.asyncio
    async def test_get_person_returns_none_when_not_found(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
    ):
        """Test that get_person returns None when person not found."""
        mock_storage.read_memory.return_value = None
        person_id = f"urn:continuum:person:{user_id}:{uuid4().hex}"

        result = await service.get_person(user_id, person_id)

        assert result is None

    @pytest.mark.asyncio
    async def test_get_person_with_raw_uuid(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_person: PersonRecord,
    ):
        """Test that get_person works with raw UUID string."""
        mock_storage.read_memory.return_value = sample_person
        raw_id = str(uuid4())

        await service.get_person(user_id, raw_id)

        mock_storage.read_memory.assert_called_once()


class TestListPersons:
    """Tests for MemoryService.list_persons."""

    @pytest.mark.asyncio
    async def test_list_persons_returns_all_user_persons(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        user_id_str: str,
    ):
        """Test that list_persons returns all persons for a user."""
        # Create multiple persons
        person1 = PersonRecord.create(user_id=user_id_str, canonical_name="Alice")
        person2 = PersonRecord.create(user_id=user_id_str, canonical_name="Bob")

        memory_ids = [uuid4(), uuid4()]
        mock_storage.list_memories.return_value = memory_ids
        mock_storage.read_memories_batch.return_value = [person1, person2]

        result = await service.list_persons(user_id)

        assert len(result) == 2
        assert person1 in result
        assert person2 in result
        mock_storage.list_memories.assert_called_once_with(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
        )
        mock_storage.read_memories_batch.assert_called_once_with(
            user_id=user_id,
            memory_type=MEMORY_TYPE_PERSON,
            memory_ids=memory_ids,
            model_class=PersonRecord,
        )

    @pytest.mark.asyncio
    async def test_list_persons_returns_empty_when_none_found(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
    ):
        """Test that list_persons returns empty list when no persons found."""
        mock_storage.list_memories.return_value = []

        result = await service.list_persons(user_id)

        assert result == []
        # read_memories_batch should not be called if list is empty
        mock_storage.read_memories_batch.assert_not_called()

    @pytest.mark.asyncio
    async def test_list_persons_uses_batch_read(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        user_id_str: str,
    ):
        """Test that list_persons uses batch read for efficiency."""
        person1 = PersonRecord.create(user_id=user_id_str, canonical_name="Alice")

        memory_ids = [uuid4(), uuid4(), uuid4()]
        mock_storage.list_memories.return_value = memory_ids
        mock_storage.read_memories_batch.return_value = [person1]

        await service.list_persons(user_id)

        # Should use batch read, not individual reads
        mock_storage.read_memories_batch.assert_called_once()
        mock_storage.read_memory.assert_not_called()


class TestQueryPersonsByName:
    """Tests for MemoryService.query_persons_by_name."""

    @pytest.mark.asyncio
    async def test_query_persons_by_name_uses_neo4j(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_person: PersonRecord,
    ):
        """Test that query_persons_by_name uses Neo4j for search."""
        mock_graph.query.return_value = [{"id": sample_person.id}]
        mock_storage.read_memory.return_value = sample_person

        result = await service.query_persons_by_name(user_id, "John")

        assert len(result) == 1
        assert result[0] == sample_person
        mock_graph.query.assert_called_once()

    @pytest.mark.asyncio
    async def test_query_persons_by_name_returns_empty_without_graph(
        self,
        service_no_graph: MemoryService,
        user_id: UUID,
    ):
        """Test that query_persons_by_name returns empty when Neo4j unavailable."""
        result = await service_no_graph.query_persons_by_name(user_id, "John")

        assert result == []

    @pytest.mark.asyncio
    async def test_query_persons_by_name_handles_query_failure(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
    ):
        """Test that query_persons_by_name handles Neo4j query failures gracefully."""
        mock_graph.query.side_effect = Exception("Neo4j connection failed")

        result = await service.query_persons_by_name(user_id, "John")

        assert result == []


# ==============================================================================
# Episode Operations Tests
# ==============================================================================


class TestSaveEpisode:
    """Tests for MemoryService.save_episode."""

    @pytest.mark.asyncio
    async def test_save_episode_writes_to_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_episode: EpisodeRecord,
    ):
        """Test that save_episode writes to storage."""
        result = await service.save_episode(user_id, sample_episode)

        assert result == sample_episode.id
        mock_storage.write_memory.assert_called_once()
        call_args = mock_storage.write_memory.call_args
        assert call_args.kwargs["memory_type"] == MEMORY_TYPE_EPISODE

    @pytest.mark.asyncio
    async def test_save_episode_indexes_in_neo4j(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
        sample_episode: EpisodeRecord,
    ):
        """Test that save_episode indexes in Neo4j."""
        await service.save_episode(user_id, sample_episode)

        mock_graph.index_record.assert_called_once()
        call_args = mock_graph.index_record.call_args
        assert call_args.kwargs["record_type"] == "EpisodeRecord"

    @pytest.mark.asyncio
    async def test_save_episode_creates_participant_relationships(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
        user_id_str: str,
        sample_person: PersonRecord,
    ):
        """Test that save_episode creates relationships to participants."""
        episode = EpisodeRecord.create(
            user_id=user_id_str,
            summary="Meeting with team",
            event_type=EventType.MEETING,
        )
        episode.add_participant(sample_person.id, role="attendee")

        await service.save_episode(user_id, episode)

        # Should have called create_relationship for the participant
        mock_graph.create_relationship.assert_called_once()
        call_args = mock_graph.create_relationship.call_args
        assert call_args.kwargs["relationship_type"] == "PARTICIPATED_IN"


class TestGetEpisode:
    """Tests for MemoryService.get_episode."""

    @pytest.mark.asyncio
    async def test_get_episode_retrieves_from_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_episode: EpisodeRecord,
    ):
        """Test that get_episode retrieves from storage."""
        mock_storage.read_memory.return_value = sample_episode

        result = await service.get_episode(user_id, sample_episode.id)

        assert result == sample_episode
        mock_storage.read_memory.assert_called_once()


class TestListEpisodes:
    """Tests for MemoryService.list_episodes."""

    @pytest.mark.asyncio
    async def test_list_episodes_returns_all_user_episodes(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        user_id_str: str,
    ):
        """Test that list_episodes returns all episodes for a user."""
        episode1 = EpisodeRecord.create(user_id=user_id_str, summary="Meeting 1")
        episode2 = EpisodeRecord.create(user_id=user_id_str, summary="Meeting 2")

        memory_ids = [uuid4(), uuid4()]
        mock_storage.list_memories.return_value = memory_ids
        mock_storage.read_memories_batch.return_value = [episode1, episode2]

        result = await service.list_episodes(user_id)

        assert len(result) == 2
        mock_storage.list_memories.assert_called_once_with(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
        )
        mock_storage.read_memories_batch.assert_called_once_with(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
            memory_ids=memory_ids,
            model_class=EpisodeRecord,
        )


# ==============================================================================
# Relationship Operations Tests
# ==============================================================================


class TestSaveRelationship:
    """Tests for MemoryService.save_relationship."""

    @pytest.mark.asyncio
    async def test_save_relationship_writes_to_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_relationship: RelationshipRecord,
    ):
        """Test that save_relationship writes to storage."""
        result = await service.save_relationship(user_id, sample_relationship)

        assert result == sample_relationship.id
        mock_storage.write_memory.assert_called_once()
        call_args = mock_storage.write_memory.call_args
        assert call_args.kwargs["memory_type"] == MEMORY_TYPE_RELATIONSHIP

    @pytest.mark.asyncio
    async def test_save_relationship_indexes_in_neo4j(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
        sample_relationship: RelationshipRecord,
    ):
        """Test that save_relationship indexes and creates edges in Neo4j."""
        await service.save_relationship(user_id, sample_relationship)

        mock_graph.index_record.assert_called_once()
        # Should also create RELATES_TO edge
        mock_graph.create_relationship.assert_called_once()
        call_args = mock_graph.create_relationship.call_args
        assert call_args.kwargs["relationship_type"] == "RELATES_TO"


class TestGetRelationship:
    """Tests for MemoryService.get_relationship."""

    @pytest.mark.asyncio
    async def test_get_relationship_retrieves_from_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_relationship: RelationshipRecord,
    ):
        """Test that get_relationship retrieves from storage."""
        mock_storage.read_memory.return_value = sample_relationship

        result = await service.get_relationship(user_id, sample_relationship.id)

        assert result == sample_relationship
        call_args = mock_storage.read_memory.call_args
        assert call_args.kwargs["memory_type"] == MEMORY_TYPE_RELATIONSHIP
        assert call_args.kwargs["model_class"] == RelationshipRecord


# ==============================================================================
# Evidence Operations Tests
# ==============================================================================


class TestSaveEvidence:
    """Tests for MemoryService.save_evidence."""

    @pytest.mark.asyncio
    async def test_save_evidence_writes_to_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_evidence: EvidenceRecord,
    ):
        """Test that save_evidence writes to storage."""
        result = await service.save_evidence(user_id, sample_evidence)

        assert result == sample_evidence.id
        mock_storage.write_memory.assert_called_once()
        call_args = mock_storage.write_memory.call_args
        assert call_args.kwargs["memory_type"] == MEMORY_TYPE_EVIDENCE

    @pytest.mark.asyncio
    async def test_save_evidence_indexes_in_neo4j(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
        sample_evidence: EvidenceRecord,
    ):
        """Test that save_evidence indexes in Neo4j."""
        await service.save_evidence(user_id, sample_evidence)

        mock_graph.index_record.assert_called_once()
        call_args = mock_graph.index_record.call_args
        assert call_args.kwargs["record_type"] == "EvidenceRecord"


class TestGetEvidence:
    """Tests for MemoryService.get_evidence."""

    @pytest.mark.asyncio
    async def test_get_evidence_retrieves_from_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        sample_evidence: EvidenceRecord,
    ):
        """Test that get_evidence retrieves from storage."""
        mock_storage.read_memory.return_value = sample_evidence

        result = await service.get_evidence(user_id, sample_evidence.id)

        assert result == sample_evidence
        call_args = mock_storage.read_memory.call_args
        assert call_args.kwargs["model_class"] == EvidenceRecord


# ==============================================================================
# Semantic Search Tests
# ==============================================================================


class TestSemanticSearch:
    """Tests for MemoryService.semantic_search."""

    @pytest.mark.asyncio
    async def test_semantic_search_uses_neo4j(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
    ):
        """Test that semantic_search uses Neo4j vector search."""
        expected_results = [
            {"id": "urn:test:1", "score": 0.95},
            {"id": "urn:test:2", "score": 0.85},
        ]
        mock_graph.semantic_search.return_value = expected_results
        query_embedding = [0.1] * 1536  # Typical OpenAI embedding size

        result = await service.semantic_search(user_id, query_embedding, limit=10)

        assert result == expected_results
        mock_graph.semantic_search.assert_called_once()
        call_args = mock_graph.semantic_search.call_args
        assert call_args.kwargs["embedding"] == query_embedding
        assert call_args.kwargs["user_id"] == str(user_id)
        assert call_args.kwargs["limit"] == 10

    @pytest.mark.asyncio
    async def test_semantic_search_returns_empty_without_graph(
        self,
        service_no_graph: MemoryService,
        user_id: UUID,
    ):
        """Test that semantic_search returns empty when Neo4j unavailable."""
        query_embedding = [0.1] * 1536

        result = await service_no_graph.semantic_search(user_id, query_embedding)

        assert result == []

    @pytest.mark.asyncio
    async def test_semantic_search_handles_failure(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
    ):
        """Test that semantic_search handles Neo4j failures gracefully."""
        mock_graph.semantic_search.side_effect = Exception("Vector index not found")
        query_embedding = [0.1] * 1536

        result = await service.semantic_search(user_id, query_embedding)

        assert result == []

    @pytest.mark.asyncio
    async def test_semantic_search_with_custom_threshold(
        self,
        service: MemoryService,
        mock_graph: MagicMock,
        user_id: UUID,
    ):
        """Test that semantic_search passes score threshold."""
        mock_graph.semantic_search.return_value = []
        query_embedding = [0.1] * 1536

        await service.semantic_search(
            user_id, query_embedding, limit=5, score_threshold=0.9
        )

        call_args = mock_graph.semantic_search.call_args
        assert call_args.kwargs["score_threshold"] == 0.9


# ==============================================================================
# Index Rebuild Tests
# ==============================================================================


class TestRebuildIndex:
    """Tests for MemoryService.rebuild_index."""

    @pytest.mark.asyncio
    async def test_rebuild_index_indexes_all_records(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        mock_graph: MagicMock,
        user_id: UUID,
        user_id_str: str,
    ):
        """Test that rebuild_index indexes all record types."""
        # Setup mock data
        person = PersonRecord.create(user_id=user_id_str, canonical_name="Alice")
        episode = EpisodeRecord.create(user_id=user_id_str, summary="Meeting")
        relationship = RelationshipRecord.create(
            user_id=user_id_str, person_id=person.id
        )
        evidence = EvidenceRecord.create(
            user_id=user_id_str,
            source_type="email",
            source_integration="gmail",
            source_id="msg-1",
        )

        # Configure mocks - return one record per type
        # list_memories called 4 times (once per type)
        mock_storage.list_memories.side_effect = [
            [uuid4()],  # persons
            [uuid4()],  # episodes
            [uuid4()],  # relationships
            [uuid4()],  # evidence
        ]
        # read_memories_batch called 4 times (once per type with non-empty list)
        mock_storage.read_memories_batch.side_effect = [
            [person],  # list_persons
            [episode],  # list_episodes
            [relationship],  # list_relationships
            [evidence],  # list_evidence
        ]

        count = await service.rebuild_index(user_id)

        assert count == 4
        # Should have indexed 4 records
        assert mock_graph.index_record.call_count == 4

    @pytest.mark.asyncio
    async def test_rebuild_index_returns_zero_without_graph(
        self,
        service_no_graph: MemoryService,
        user_id: UUID,
    ):
        """Test that rebuild_index returns 0 when Neo4j unavailable."""
        count = await service_no_graph.rebuild_index(user_id)

        assert count == 0

    @pytest.mark.asyncio
    async def test_rebuild_index_with_empty_storage(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
    ):
        """Test rebuild_index with no records in storage."""
        mock_storage.list_memories.return_value = []

        count = await service.rebuild_index(user_id)

        assert count == 0


# ==============================================================================
# Graph Availability Tests
# ==============================================================================


class TestGraphAvailable:
    """Tests for MemoryService.graph_available property."""

    def test_graph_available_with_connected_graph(
        self, service: MemoryService, mock_graph: MagicMock
    ):
        """Test graph_available returns True when graph is connected."""
        assert service.graph_available is True

    def test_graph_available_without_graph(self, service_no_graph: MemoryService):
        """Test graph_available returns False when graph is None."""
        assert service_no_graph.graph_available is False

    def test_graph_available_with_disconnected_graph(
        self, service_disconnected_graph: MemoryService
    ):
        """Test graph_available returns False when graph is disconnected."""
        assert service_disconnected_graph.graph_available is False


# ==============================================================================
# Factory Function Tests
# ==============================================================================


class TestGetMemoryService:
    """Tests for get_memory_service factory function."""

    def test_get_memory_service_with_custom_storage(self, mock_storage: AsyncMock):
        """Test get_memory_service with custom storage."""
        service = get_memory_service(storage=mock_storage)

        assert service.storage == mock_storage
        assert service.graph is None

    def test_get_memory_service_with_graph(
        self, mock_storage: AsyncMock, mock_graph: MagicMock
    ):
        """Test get_memory_service with graph service."""
        service = get_memory_service(storage=mock_storage, graph=mock_graph)

        assert service.storage == mock_storage
        assert service.graph == mock_graph

    @patch("backend.memory.service.get_storage_service")
    def test_get_memory_service_uses_default_storage(
        self, mock_get_storage: MagicMock, mock_storage: AsyncMock
    ):
        """Test get_memory_service uses default storage when not provided."""
        mock_get_storage.return_value = mock_storage

        service = get_memory_service()

        mock_get_storage.assert_called_once()
        assert service.storage == mock_storage


# ==============================================================================
# Edge Cases and Validation Tests
# ==============================================================================


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_extract_memory_id_from_urn(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
        user_id_str: str,
    ):
        """Test that URN format IDs are correctly parsed."""
        record_id = uuid4().hex
        urn = f"urn:continuum:person:{user_id_str}:{record_id}"
        mock_storage.read_memory.return_value = None

        await service.get_person(user_id, urn)

        # Verify the extracted memory_id is a UUID
        call_args = mock_storage.read_memory.call_args
        assert call_args.kwargs["memory_id"] == UUID(record_id)

    @pytest.mark.asyncio
    async def test_extract_memory_id_from_raw_uuid(
        self,
        service: MemoryService,
        mock_storage: AsyncMock,
        user_id: UUID,
    ):
        """Test that raw UUID strings are correctly parsed."""
        raw_uuid = str(uuid4())
        mock_storage.read_memory.return_value = None

        await service.get_person(user_id, raw_uuid)

        call_args = mock_storage.read_memory.call_args
        assert call_args.kwargs["memory_id"] == UUID(raw_uuid)

    @pytest.mark.asyncio
    async def test_invalid_id_format_raises_error(
        self,
        service: MemoryService,
        user_id: UUID,
    ):
        """Test that invalid ID format raises ValueError."""
        with pytest.raises(ValueError):
            await service.get_person(user_id, "invalid-id-format")

    @pytest.mark.asyncio
    async def test_save_person_logs_on_success(
        self,
        service: MemoryService,
        user_id: UUID,
        sample_person: PersonRecord,
        caplog: pytest.LogCaptureFixture,
    ):
        """Test that save_person logs success message."""
        import logging

        with caplog.at_level(logging.INFO):
            await service.save_person(user_id, sample_person)

        assert "Saved person" in caplog.text

    @pytest.mark.asyncio
    async def test_graceful_degradation_logs_warning(
        self,
        service_no_graph: MemoryService,
        user_id: UUID,
        caplog: pytest.LogCaptureFixture,
    ):
        """Test that Neo4j unavailability logs warning."""
        import logging

        with caplog.at_level(logging.WARNING):
            await service_no_graph.query_persons_by_name(user_id, "test")

        assert "Neo4j not available" in caplog.text
