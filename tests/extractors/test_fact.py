"""Tests for fact/semantic knowledge extractor."""

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.extractors.fact import FactExtractor, FACT_EXTRACTION_PROMPT
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.schemas.semantic import SemanticKnowledgeRecord


@pytest.fixture
def mock_llm_provider():
    """Create a mock LLM provider."""
    mock = MagicMock()
    mock.generate = AsyncMock()
    mock.embed = AsyncMock(return_value=[0.1, 0.2, 0.3] * 512)  # 1536 dimensions
    return mock


@pytest.fixture
def mock_storage_service():
    """Create a mock storage service."""
    mock = MagicMock()
    mock.write_memory = AsyncMock(return_value="users/test/memories/test/123.json")
    mock.read_memory = AsyncMock(return_value=None)
    return mock


@pytest.fixture
def mock_graph_service():
    """Create a mock Neo4j graph service."""
    mock = MagicMock()
    mock.is_connected = True
    mock.semantic_search = AsyncMock(return_value=[])
    mock.index_record = AsyncMock()
    mock.query = AsyncMock(return_value=[])
    return mock


@pytest.fixture
def extractor(mock_llm_provider, mock_storage_service, mock_graph_service):
    """Create a FactExtractor with mocked dependencies."""
    return FactExtractor(
        llm_provider=mock_llm_provider,
        storage_service=mock_storage_service,
        graph_service=mock_graph_service,
    )


@pytest.fixture
def test_user_id() -> str:
    """Generate a test user ID."""
    return str(uuid4())


class TestExtractFromRaw:
    """Tests for extract_from_raw method."""

    @pytest.mark.asyncio
    async def test_extract_single_fact(self, extractor, mock_llm_provider, test_user_id):
        """Test extraction of a single fact from raw data."""
        raw_data = {
            "content": "I've been working on Python data analysis projects for 3 years.",
            "subject": "My work experience",
        }

        mock_llm_provider.generate.return_value = json.dumps([
            {
                "domain": "technology",
                "topic": "Python",
                "fact": "User has 3 years of experience with Python data analysis",
                "fact_type": "skill",
                "confidence": 0.85,
            }
        ])

        results = await extractor.extract_from_raw(
            raw_data=raw_data,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
            source_id="note-123",
        )

        assert len(results) == 1
        knowledge, evidence = results[0]

        # Verify knowledge record
        assert isinstance(knowledge, SemanticKnowledgeRecord)
        assert knowledge.domain == "technology"
        assert knowledge.topic == "Python"
        assert "Python" in knowledge.fact
        assert knowledge.fact_type == "skill"
        assert knowledge.confidence == 0.85
        assert knowledge.user_id == test_user_id

        # Verify evidence record
        assert isinstance(evidence, EvidenceRecord)
        assert evidence.source_type == "note"
        assert evidence.source_integration == "manual"
        assert evidence.source_id == "note-123"
        assert evidence.user_id == test_user_id

    @pytest.mark.asyncio
    async def test_extract_multiple_facts(self, extractor, mock_llm_provider, test_user_id):
        """Test extraction of multiple facts from raw data."""
        raw_data = {
            "content": "I work as a software engineer at a fintech company. I love cooking Italian food.",
        }

        mock_llm_provider.generate.return_value = json.dumps([
            {
                "domain": "professional",
                "topic": "Career",
                "fact": "User is a software engineer",
                "fact_type": "experience",
                "confidence": 0.9,
            },
            {
                "domain": "professional",
                "topic": "Industry",
                "fact": "User works in fintech",
                "fact_type": "experience",
                "confidence": 0.85,
            },
            {
                "domain": "personal",
                "topic": "Cooking",
                "fact": "User enjoys cooking Italian food",
                "fact_type": "preference",
                "confidence": 0.8,
            },
        ])

        results = await extractor.extract_from_raw(
            raw_data=raw_data,
            user_id=test_user_id,
            source_type="email",
            source_integration="gmail",
            source_id="email-456",
        )

        assert len(results) == 3

        domains = {r[0].domain for r in results}
        assert "professional" in domains
        assert "personal" in domains

    @pytest.mark.asyncio
    async def test_extract_no_facts(self, extractor, mock_llm_provider, test_user_id):
        """Test extraction when no facts are found."""
        raw_data = {"content": "Meeting reminder for tomorrow at 3pm."}

        mock_llm_provider.generate.return_value = "[]"

        results = await extractor.extract_from_raw(
            raw_data=raw_data,
            user_id=test_user_id,
            source_type="calendar",
            source_integration="google_calendar",
            source_id="event-789",
        )

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_extract_empty_content(self, extractor, test_user_id):
        """Test extraction with empty content."""
        raw_data = {"content": "", "body": ""}

        results = await extractor.extract_from_raw(
            raw_data=raw_data,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
            source_id="note-empty",
        )

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_extract_llm_error(self, extractor, mock_llm_provider, test_user_id):
        """Test extraction when LLM fails."""
        raw_data = {"content": "Some content"}

        mock_llm_provider.generate.side_effect = Exception("LLM unavailable")

        results = await extractor.extract_from_raw(
            raw_data=raw_data,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
            source_id="note-error",
        )

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_extract_with_markdown_response(self, extractor, mock_llm_provider, test_user_id):
        """Test extraction when LLM returns markdown-formatted JSON."""
        raw_data = {"content": "I'm learning Rust programming language."}

        mock_llm_provider.generate.return_value = """
Here are the extracted facts:

```json
[
    {
        "domain": "technology",
        "topic": "Rust",
        "fact": "User is learning Rust programming",
        "fact_type": "skill",
        "confidence": 0.75
    }
]
```
"""

        results = await extractor.extract_from_raw(
            raw_data=raw_data,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
            source_id="note-md",
        )

        assert len(results) == 1
        assert results[0][0].topic == "Rust"

    @pytest.mark.asyncio
    async def test_confidence_clamped(self, extractor, mock_llm_provider, test_user_id):
        """Test that confidence values are clamped to valid range."""
        raw_data = {"content": "Some content"}

        mock_llm_provider.generate.return_value = json.dumps([
            {
                "domain": "test",
                "topic": "test",
                "fact": "Fact with too high confidence",
                "fact_type": "skill",
                "confidence": 1.5,  # Invalid - above 1.0
            },
            {
                "domain": "test",
                "topic": "test",
                "fact": "Fact with negative confidence",
                "fact_type": "skill",
                "confidence": -0.5,  # Invalid - below 0.0
            },
        ])

        results = await extractor.extract_from_raw(
            raw_data=raw_data,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
            source_id="note-conf",
        )

        assert len(results) == 2
        assert results[0][0].confidence == 1.0  # Clamped to max
        assert results[1][0].confidence == 0.0  # Clamped to min


class TestFindExcerpt:
    """Tests for _find_excerpt method."""

    @pytest.fixture
    def extractor_instance(self, mock_llm_provider, mock_storage_service):
        """Create extractor without graph service for unit tests."""
        return FactExtractor(
            llm_provider=mock_llm_provider,
            storage_service=mock_storage_service,
        )

    def test_find_excerpt_with_matching_keywords(self, extractor_instance):
        """Test excerpt extraction when keywords match."""
        content = """
        Lorem ipsum dolor sit amet. The user has been programming in Python
        for several years and is proficient in data analysis. They also enjoy
        machine learning projects. End of the document.
        """
        fact = "User is proficient in Python programming"

        excerpt = extractor_instance._llm_extractor.find_excerpt(content, fact)

        assert "Python" in excerpt or "programming" in excerpt
        assert len(excerpt) <= 250  # Default window + ellipsis

    def test_find_excerpt_no_match(self, extractor_instance):
        """Test excerpt extraction when no keywords match."""
        content = "This is some completely unrelated text about cooking recipes."
        fact = "User is proficient in Python programming"

        excerpt = extractor_instance._llm_extractor.find_excerpt(content, fact)

        # Should return beginning of content
        assert excerpt == content[:200]

    def test_find_excerpt_empty_content(self, extractor_instance):
        """Test excerpt extraction with empty content."""
        excerpt = extractor_instance._llm_extractor.find_excerpt("", "some fact")
        assert excerpt == ""

    def test_find_excerpt_empty_fact(self, extractor_instance):
        """Test excerpt extraction with empty fact."""
        content = "Some content here"
        excerpt = extractor_instance._llm_extractor.find_excerpt(content, "")
        assert excerpt == content

    def test_find_excerpt_adds_ellipsis(self, extractor_instance):
        """Test that ellipsis are added when content is truncated."""
        content = "A" * 100 + " Python programming expertise " + "B" * 100
        fact = "User knows Python programming"

        excerpt = extractor_instance._llm_extractor.find_excerpt(content, fact, window_size=50)

        # Should have ellipsis since we're in the middle of content
        assert "..." in excerpt

    def test_find_excerpt_short_content(self, extractor_instance):
        """Test excerpt extraction with content shorter than window."""
        content = "Short text about Python"
        fact = "User knows Python"

        excerpt = extractor_instance._llm_extractor.find_excerpt(content, fact, window_size=500)

        assert "..." not in excerpt
        assert "Python" in excerpt

    def test_find_excerpt_multiple_keyword_matches(self, extractor_instance):
        """Test that excerpt centers on best keyword match area."""
        content = """
        Section 1: General introduction without keywords.
        Section 2: The user excels at Python programming and data analysis.
        Section 3: More unrelated content about other topics.
        """
        fact = "User is skilled in Python and data analysis"

        excerpt = extractor_instance._llm_extractor.find_excerpt(content, fact, window_size=100)

        # Should center on section with most keyword matches
        assert "Python" in excerpt or "analysis" in excerpt


class TestKnowledgeReinforcement:
    """Tests for knowledge reinforcement logic."""

    @pytest.mark.asyncio
    async def test_reinforcement_when_similar_found(
        self, extractor, mock_graph_service, mock_llm_provider, test_user_id
    ):
        """Test that existing similar knowledge is reinforced."""
        # Setup: Graph returns similar existing knowledge
        existing_knowledge = {
            "id": "urn:continuum:semantic_knowledge:test:existing",
            "domain": "technology",
            "topic": "Python",
            "fact": "User is proficient in Python",
            "access_count": 5,
            "confidence": 0.7,
            "score": 0.92,  # High similarity
        }
        mock_graph_service.semantic_search.return_value = [existing_knowledge]

        raw_data = {"content": "I've been using Python for data science."}
        mock_llm_provider.generate.return_value = json.dumps([
            {
                "domain": "technology",
                "topic": "Python",
                "fact": "User uses Python for data science",
                "fact_type": "skill",
                "confidence": 0.8,
            }
        ])

        results = await extractor.process_artifacts(
            artifacts=[{"id": "artifact-1", **raw_data}],
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
        )

        # Verify update query was called for reinforcement
        mock_graph_service.query.assert_called()
        call_args = mock_graph_service.query.call_args
        assert "access_count" in call_args[0][0]
        assert "confidence" in call_args[0][0]

    @pytest.mark.asyncio
    async def test_no_reinforcement_when_different_domain(
        self, extractor, mock_graph_service, mock_llm_provider, test_user_id
    ):
        """Test that knowledge with different domain is not reinforced."""
        # Setup: Graph returns knowledge with different domain
        existing_knowledge = {
            "id": "urn:continuum:semantic_knowledge:test:existing",
            "domain": "finance",  # Different domain
            "topic": "Investment",
            "fact": "User invests in stocks",
            "access_count": 3,
            "confidence": 0.6,
            "score": 0.88,
        }
        mock_graph_service.semantic_search.return_value = [existing_knowledge]

        raw_data = {"content": "I program in Python."}
        mock_llm_provider.generate.return_value = json.dumps([
            {
                "domain": "technology",  # Different from existing
                "topic": "Python",
                "fact": "User programs in Python",
                "fact_type": "skill",
                "confidence": 0.85,
            }
        ])

        results = await extractor.process_artifacts(
            artifacts=[{"id": "artifact-1", **raw_data}],
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
        )

        # Should create new knowledge, not reinforce
        assert len(results) == 1
        mock_graph_service.index_record.assert_called()

    @pytest.mark.asyncio
    async def test_index_new_knowledge(
        self, extractor, mock_graph_service, mock_llm_provider, test_user_id
    ):
        """Test that new knowledge is indexed in graph."""
        mock_graph_service.semantic_search.return_value = []  # No similar existing

        raw_data = {"content": "I enjoy hiking in the mountains."}
        mock_llm_provider.generate.return_value = json.dumps([
            {
                "domain": "personal",
                "topic": "Hobbies",
                "fact": "User enjoys hiking",
                "fact_type": "preference",
                "confidence": 0.9,
            }
        ])

        results = await extractor.process_artifacts(
            artifacts=[{"id": "artifact-1", **raw_data}],
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
        )

        assert len(results) == 1

        # Verify index_record was called
        mock_graph_service.index_record.assert_called_once()
        call_kwargs = mock_graph_service.index_record.call_args[1]
        assert call_kwargs["record_type"] == "SemanticKnowledge"
        assert call_kwargs["properties"]["domain"] == "personal"


class TestProcessArtifacts:
    """Tests for batch artifact processing."""

    @pytest.mark.asyncio
    async def test_process_multiple_artifacts(
        self, extractor, mock_llm_provider, mock_graph_service, test_user_id
    ):
        """Test processing multiple artifacts."""
        mock_graph_service.semantic_search.return_value = []

        artifacts = [
            {"id": "art-1", "content": "I work with Python."},
            {"id": "art-2", "content": "I love coffee."},
        ]

        mock_llm_provider.generate.side_effect = [
            json.dumps([{
                "domain": "technology",
                "topic": "Python",
                "fact": "User works with Python",
                "fact_type": "skill",
                "confidence": 0.8,
            }]),
            json.dumps([{
                "domain": "personal",
                "topic": "Beverages",
                "fact": "User loves coffee",
                "fact_type": "preference",
                "confidence": 0.9,
            }]),
        ]

        results = await extractor.process_artifacts(
            artifacts=artifacts,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
        )

        assert len(results) == 2
        assert mock_llm_provider.generate.call_count == 2

    @pytest.mark.asyncio
    async def test_process_continues_on_error(
        self, extractor, mock_llm_provider, mock_graph_service, test_user_id
    ):
        """Test that processing continues even if one artifact fails."""
        mock_graph_service.semantic_search.return_value = []

        artifacts = [
            {"id": "art-1", "content": "Content 1"},
            {"id": "art-2", "content": "Content 2"},
            {"id": "art-3", "content": "Content 3"},
        ]

        mock_llm_provider.generate.side_effect = [
            json.dumps([{"domain": "test", "topic": "1", "fact": "Fact 1", "fact_type": "skill", "confidence": 0.8}]),
            Exception("LLM error on second artifact"),
            json.dumps([{"domain": "test", "topic": "3", "fact": "Fact 3", "fact_type": "skill", "confidence": 0.8}]),
        ]

        results = await extractor.process_artifacts(
            artifacts=artifacts,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
        )

        # Should have results from artifact 1 and 3
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_process_without_graph_service(
        self, mock_llm_provider, mock_storage_service, test_user_id
    ):
        """Test processing works without graph service."""
        extractor = FactExtractor(
            llm_provider=mock_llm_provider,
            storage_service=mock_storage_service,
            graph_service=None,  # No graph service
        )

        artifacts = [{"id": "art-1", "content": "I program in Java."}]

        mock_llm_provider.generate.return_value = json.dumps([{
            "domain": "technology",
            "topic": "Java",
            "fact": "User programs in Java",
            "fact_type": "skill",
            "confidence": 0.85,
        }])

        results = await extractor.process_artifacts(
            artifacts=artifacts,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
        )

        assert len(results) == 1
        assert results[0][0].topic == "Java"


class TestParseLLMResponse:
    """Tests for _parse_llm_response method."""

    @pytest.fixture
    def extractor_instance(self, mock_llm_provider, mock_storage_service):
        """Create extractor for unit tests."""
        return FactExtractor(
            llm_provider=mock_llm_provider,
            storage_service=mock_storage_service,
        )

    def test_parse_valid_json_array(self, extractor_instance):
        """Test parsing valid JSON array."""
        response = '[{"domain": "tech", "topic": "Python", "fact": "Test fact", "fact_type": "skill", "confidence": 0.8}]'
        result = extractor_instance._llm_extractor.parse_llm_response(response)

        assert len(result) == 1
        assert result[0]["domain"] == "tech"

    def test_parse_empty_array(self, extractor_instance):
        """Test parsing empty array."""
        response = "[]"
        result = extractor_instance._llm_extractor.parse_llm_response(response)

        assert result == []

    def test_parse_with_surrounding_text(self, extractor_instance):
        """Test parsing when JSON is surrounded by text."""
        response = 'Here are the facts:\n[{"domain": "test", "topic": "t", "fact": "f", "fact_type": "s", "confidence": 0.5}]\nEnd.'
        result = extractor_instance._llm_extractor.parse_llm_response(response)

        assert len(result) == 1

    def test_parse_invalid_json(self, extractor_instance):
        """Test parsing invalid JSON returns empty list."""
        response = "This is not valid JSON at all"
        result = extractor_instance._llm_extractor.parse_llm_response(response)

        assert result == []

    def test_parse_filters_items_without_fact(self, extractor_instance):
        """Test that items without 'fact' field are filtered out."""
        response = '[{"domain": "test", "topic": "t"}, {"domain": "test", "topic": "t", "fact": "Valid", "fact_type": "s", "confidence": 0.5}]'
        result = extractor_instance._llm_extractor.parse_llm_response(response)

        assert len(result) == 1
        assert result[0]["fact"] == "Valid"

    def test_parse_empty_response(self, extractor_instance):
        """Test parsing empty response."""
        result = extractor_instance._llm_extractor.parse_llm_response("")
        assert result == []

        result = extractor_instance._llm_extractor.parse_llm_response(None)
        assert result == []


class TestEmbeddingGeneration:
    """Tests for embedding generation during knowledge creation."""

    @pytest.mark.asyncio
    async def test_embedding_failure_continues_processing(
        self, extractor, mock_llm_provider, mock_graph_service, mock_storage_service, test_user_id
    ):
        """Test that processing continues when embedding generation fails."""
        mock_graph_service.semantic_search.return_value = []

        # Setup: Make embedding fail for first call, succeed for second
        mock_llm_provider.embed.side_effect = [
            Exception("Embedding API error"),  # First fact fails
            [0.1] * 1536,  # Second fact succeeds
        ]

        artifacts = [
            {"id": "art-1", "content": "I program in Python."},
            {"id": "art-2", "content": "I enjoy hiking."},
        ]

        mock_llm_provider.generate.side_effect = [
            json.dumps([{
                "domain": "technology",
                "topic": "Python",
                "fact": "User programs in Python",
                "fact_type": "skill",
                "confidence": 0.8,
            }]),
            json.dumps([{
                "domain": "personal",
                "topic": "Hobbies",
                "fact": "User enjoys hiking",
                "fact_type": "preference",
                "confidence": 0.9,
            }]),
        ]

        results = await extractor.process_artifacts(
            artifacts=artifacts,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
        )

        # Processing should continue despite embedding failure
        # At least one result should be returned
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_embedding_generated_for_new_knowledge(
        self, extractor, mock_llm_provider, mock_graph_service, test_user_id
    ):
        """Test that embeddings are generated for new knowledge."""
        mock_graph_service.semantic_search.return_value = []
        mock_llm_provider.embed.return_value = [0.5] * 1536

        raw_data = {"content": "I am learning machine learning."}
        mock_llm_provider.generate.return_value = json.dumps([{
            "domain": "technology",
            "topic": "Machine Learning",
            "fact": "User is learning machine learning",
            "fact_type": "skill",
            "confidence": 0.85,
        }])

        await extractor.extract_from_raw(
            raw_data=raw_data,
            user_id=test_user_id,
            source_type="note",
            source_integration="manual",
            source_id="note-embed",
        )

        # Verify embed was called with the fact text
        mock_llm_provider.embed.assert_called()


class TestSerializeContent:
    """Tests for _serialize_content method."""

    @pytest.fixture
    def extractor_instance(self, mock_llm_provider, mock_storage_service):
        """Create extractor for unit tests."""
        return FactExtractor(
            llm_provider=mock_llm_provider,
            storage_service=mock_storage_service,
        )

    def test_serialize_with_content_field(self, extractor_instance):
        """Test serialization prioritizes 'content' field."""
        raw_data = {
            "content": "Main content here",
            "other_field": "Other data",
        }
        result = extractor_instance._llm_extractor.serialize_content(raw_data)

        assert "Main content here" in result

    def test_serialize_with_body_field(self, extractor_instance):
        """Test serialization uses 'body' field."""
        raw_data = {
            "body": "Email body content",
            "headers": {"from": "test@example.com"},
        }
        result = extractor_instance._llm_extractor.serialize_content(raw_data)

        assert "Email body content" in result

    def test_serialize_fallback_to_json(self, extractor_instance):
        """Test serialization falls back to JSON dump."""
        raw_data = {
            "custom_field": "Custom data",
            "nested": {"key": "value"},
        }
        result = extractor_instance._llm_extractor.serialize_content(raw_data)

        # Should be valid JSON
        assert "custom_field" in result
        assert "nested" in result

    def test_serialize_multiple_text_fields(self, extractor_instance):
        """Test serialization combines multiple text fields."""
        raw_data = {
            "subject": "Email subject",
            "body": "Email body",
            "summary": "Quick summary",
        }
        result = extractor_instance._llm_extractor.serialize_content(raw_data)

        assert "subject" in result
        assert "body" in result
        assert "summary" in result
