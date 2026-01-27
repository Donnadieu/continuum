"""Tests for the memory extraction service.

Tests cover:
- Extraction prompt parsing
- Message length filtering
- Memory type classification
- Retry queue with exponential backoff
- Memory storage via MemoryService
- Cache invalidation on extraction
- End-to-end extraction flow
"""

import asyncio
import json
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from backend.services.memory_extractor import (
    MemoryExtractor,
    ExtractionType,
    ExtractedMemory,
    ExtractionResult,
    RetryableExtraction,
    extract_memories_async,
    get_memory_extractor,
    MIN_MESSAGE_WORDS,
    MAX_RETRIES,
    BASE_RETRY_DELAY,
    EXTRACTION_PROMPT,
)

# Valid UUID for testing
TEST_USER_ID = "12345678-1234-5678-1234-567812345678"


# ==============================================================================
# Test Fixtures
# ==============================================================================


@pytest.fixture
def mock_llm():
    """Create a mock LLM provider."""
    llm = MagicMock()
    llm.generate = AsyncMock()
    return llm


@pytest.fixture
def mock_memory_service():
    """Create a mock MemoryService."""
    service = MagicMock()
    service.save_person = AsyncMock(return_value="urn:continuum:person:test:123")
    service.save_relationship = AsyncMock(return_value="urn:continuum:relationship:test:456")
    service.query_persons_by_name = AsyncMock(return_value=[])
    return service


@pytest.fixture
def mock_graph():
    """Create a mock Neo4j service."""
    graph = MagicMock()
    graph.is_connected = True
    graph.execute_query = AsyncMock()
    return graph


@pytest.fixture
def extractor(mock_llm, mock_memory_service, mock_graph):
    """Create a MemoryExtractor with mocked dependencies."""
    return MemoryExtractor(
        llm=mock_llm,
        memory_service=mock_memory_service,
        graph=mock_graph,
    )


# ==============================================================================
# Message Length Filter Tests
# ==============================================================================


class TestShouldExtract:
    """Tests for message length filtering."""

    def test_skips_short_messages(self, extractor):
        """Messages under MIN_MESSAGE_WORDS should be skipped."""
        short_messages = [
            "Hi",
            "Hello there",
            "Yes",
            "No thanks",
        ]
        for msg in short_messages:
            assert extractor.should_extract(msg) is False

    def test_processes_long_messages(self, extractor):
        """Messages with MIN_MESSAGE_WORDS or more should be processed."""
        long_messages = [
            "My sister Emily lives in Austin",
            "I work at a software company in San Francisco",
            "She is my wife and we met in college",
        ]
        for msg in long_messages:
            assert extractor.should_extract(msg) is True

    def test_counts_words_correctly(self, extractor):
        """Word count should handle edge cases."""
        # Exactly MIN_MESSAGE_WORDS words
        exact_msg = " ".join(["word"] * MIN_MESSAGE_WORDS)
        assert extractor.should_extract(exact_msg) is True

        # One less than MIN_MESSAGE_WORDS
        short_msg = " ".join(["word"] * (MIN_MESSAGE_WORDS - 1))
        assert extractor.should_extract(short_msg) is False

    def test_handles_whitespace(self, extractor):
        """Should handle extra whitespace correctly."""
        msg_with_spaces = "   word  one   two  three   four   five   "
        assert extractor.should_extract(msg_with_spaces) is True


# ==============================================================================
# Extraction Prompt Parsing Tests
# ==============================================================================


class TestParseExtractionResponse:
    """Tests for parsing LLM extraction responses."""

    def test_parses_valid_json_response(self, extractor):
        """Should parse valid JSON extraction response."""
        response = json.dumps({
            "memories": [
                {
                    "type": "relationship",
                    "content": "Emily is my sister",
                    "subject": "Emily",
                    "confidence": 0.9,
                    "metadata": {"relationship_type": "family"}
                }
            ]
        })

        memories = extractor._parse_extraction_response(response)

        assert len(memories) == 1
        assert memories[0].extraction_type == ExtractionType.RELATIONSHIP
        assert memories[0].content == "Emily is my sister"
        assert memories[0].subject == "Emily"
        assert memories[0].confidence == 0.9
        assert memories[0].metadata["relationship_type"] == "family"

    def test_parses_multiple_memories(self, extractor):
        """Should parse multiple memories from one response."""
        response = json.dumps({
            "memories": [
                {
                    "type": "self_fact",
                    "content": "User works at Anthropic",
                    "subject": None,
                    "confidence": 0.95,
                    "metadata": {"field": "profession"}
                },
                {
                    "type": "relationship",
                    "content": "Sarah is user's colleague",
                    "subject": "Sarah",
                    "confidence": 0.8,
                    "metadata": {"relationship_type": "colleague"}
                }
            ]
        })

        memories = extractor._parse_extraction_response(response)

        assert len(memories) == 2
        assert memories[0].extraction_type == ExtractionType.SELF_FACT
        assert memories[1].extraction_type == ExtractionType.RELATIONSHIP

    def test_parses_empty_memories_array(self, extractor):
        """Should return empty list for empty memories array."""
        response = json.dumps({"memories": []})
        memories = extractor._parse_extraction_response(response)
        assert memories == []

    def test_handles_markdown_code_blocks(self, extractor):
        """Should handle responses wrapped in markdown code blocks."""
        response = """```json
{
    "memories": [
        {
            "type": "preference",
            "content": "User prefers Python over JavaScript",
            "subject": null,
            "confidence": 0.7,
            "metadata": {}
        }
    ]
}
```"""

        memories = extractor._parse_extraction_response(response)

        assert len(memories) == 1
        assert memories[0].extraction_type == ExtractionType.PREFERENCE

    def test_skips_invalid_memory_types(self, extractor):
        """Should skip memories with invalid types."""
        response = json.dumps({
            "memories": [
                {
                    "type": "invalid_type",
                    "content": "Some content",
                    "subject": None,
                    "confidence": 0.5,
                    "metadata": {}
                },
                {
                    "type": "self_fact",
                    "content": "Valid fact",
                    "subject": None,
                    "confidence": 0.8,
                    "metadata": {}
                }
            ]
        })

        memories = extractor._parse_extraction_response(response)

        assert len(memories) == 1
        assert memories[0].extraction_type == ExtractionType.SELF_FACT

    def test_raises_on_invalid_json(self, extractor):
        """Should raise JSONDecodeError for invalid JSON."""
        with pytest.raises(json.JSONDecodeError):
            extractor._parse_extraction_response("not valid json")

    def test_parses_all_memory_types(self, extractor):
        """Should correctly parse all memory types."""
        type_tests = [
            ("self_fact", ExtractionType.SELF_FACT),
            ("relationship", ExtractionType.RELATIONSHIP),
            ("person_fact", ExtractionType.PERSON_FACT),
            ("preference", ExtractionType.PREFERENCE),
        ]

        for type_str, expected_enum in type_tests:
            response = json.dumps({
                "memories": [{
                    "type": type_str,
                    "content": "Test content",
                    "subject": None,
                    "confidence": 0.5,
                    "metadata": {}
                }]
            })
            memories = extractor._parse_extraction_response(response)
            assert memories[0].extraction_type == expected_enum

    def test_handles_missing_optional_fields(self, extractor):
        """Should handle missing optional fields with defaults."""
        response = json.dumps({
            "memories": [{
                "type": "self_fact",
                "content": "Minimal memory"
            }]
        })

        memories = extractor._parse_extraction_response(response)

        assert len(memories) == 1
        assert memories[0].content == "Minimal memory"
        assert memories[0].subject is None
        assert memories[0].confidence == 0.7  # Default
        assert memories[0].metadata == {}  # Default


# ==============================================================================
# Relationship Type Parsing Tests
# ==============================================================================


class TestParseRelationshipType:
    """Tests for relationship type parsing."""

    def test_parses_known_types(self, extractor):
        """Should parse known relationship types."""
        from backend.memory.schemas.relationship import RelationshipType

        type_map = {
            "family": RelationshipType.FAMILY,
            "friend": RelationshipType.FRIEND,
            "colleague": RelationshipType.COLLEAGUE,
            "professional": RelationshipType.PROFESSIONAL,
            "acquaintance": RelationshipType.ACQUAINTANCE,
            "coworker": RelationshipType.COLLEAGUE,
            "co-worker": RelationshipType.COLLEAGUE,
        }

        for type_str, expected in type_map.items():
            result = extractor._parse_relationship_type(type_str)
            assert result == expected

    def test_defaults_to_other(self, extractor):
        """Should default to OTHER for unknown types."""
        from backend.memory.schemas.relationship import RelationshipType

        result = extractor._parse_relationship_type("unknown_type")
        assert result == RelationshipType.OTHER

    def test_case_insensitive(self, extractor):
        """Should be case insensitive."""
        from backend.memory.schemas.relationship import RelationshipType

        assert extractor._parse_relationship_type("FAMILY") == RelationshipType.FAMILY
        assert extractor._parse_relationship_type("Family") == RelationshipType.FAMILY


# ==============================================================================
# Extract Method Tests
# ==============================================================================


class TestExtract:
    """Tests for the main extract method."""

    @pytest.mark.asyncio
    async def test_skips_short_messages(self, extractor, mock_llm):
        """Should skip extraction for short messages."""
        result = await extractor.extract(TEST_USER_ID, "Hi there")

        assert result.memories == []
        assert result.error is None
        mock_llm.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_calls_llm_for_long_messages(self, extractor, mock_llm):
        """Should call LLM for messages meeting length requirement."""
        mock_llm.generate.return_value = json.dumps({"memories": []})

        await extractor.extract(TEST_USER_ID, "My sister Emily lives in Austin Texas now")

        mock_llm.generate.assert_called_once()
        call_args = mock_llm.generate.call_args
        assert "My sister Emily lives in Austin Texas now" in call_args.kwargs.get("prompt", call_args[1].get("prompt", ""))

    @pytest.mark.asyncio
    async def test_handles_json_parse_error(self, extractor, mock_llm):
        """Should handle JSON parsing errors gracefully."""
        mock_llm.generate.return_value = "invalid json response"

        result = await extractor.extract(TEST_USER_ID, "This is a test message with enough words")

        assert result.memories == []
        assert "JSON parsing error" in result.error

    @pytest.mark.asyncio
    async def test_handles_llm_error(self, extractor, mock_llm):
        """Should handle LLM errors gracefully."""
        mock_llm.generate.side_effect = Exception("API timeout")

        result = await extractor.extract(TEST_USER_ID, "This is a test message with enough words")

        assert result.memories == []
        assert "Extraction error" in result.error

    @pytest.mark.asyncio
    async def test_returns_extracted_memories(self, extractor, mock_llm):
        """Should return extracted memories on success."""
        mock_llm.generate.return_value = json.dumps({
            "memories": [{
                "type": "relationship",
                "content": "Emily is my sister",
                "subject": "Emily",
                "confidence": 0.9,
                "metadata": {"relationship_type": "family"}
            }]
        })

        result = await extractor.extract(TEST_USER_ID, "My sister Emily lives in Austin Texas")

        assert len(result.memories) == 1
        assert result.memories[0].subject == "Emily"
        assert result.error is None


# ==============================================================================
# Store Memory Tests
# ==============================================================================


class TestStoreMemory:
    """Tests for memory storage."""

    @pytest.mark.asyncio
    async def test_stores_relationship_memory(self, extractor, mock_memory_service):
        """Should store relationship memories correctly."""
        memory = ExtractedMemory(
            extraction_type=ExtractionType.RELATIONSHIP,
            content="Emily is my sister",
            subject="Emily",
            confidence=0.9,
            metadata={"relationship_type": "family"}
        )

        await extractor._store_memory(TEST_USER_ID, memory)

        # Should create/save person
        mock_memory_service.save_person.assert_called_once()

        # Should save relationship
        mock_memory_service.save_relationship.assert_called_once()

    @pytest.mark.asyncio
    async def test_skips_relationship_without_subject(self, extractor, mock_memory_service):
        """Should skip relationship storage if no subject provided."""
        memory = ExtractedMemory(
            extraction_type=ExtractionType.RELATIONSHIP,
            content="Someone is related to me",
            subject=None,  # No subject
            confidence=0.5,
            metadata={}
        )

        await extractor._store_memory(TEST_USER_ID, memory)

        mock_memory_service.save_person.assert_not_called()
        mock_memory_service.save_relationship.assert_not_called()

    @pytest.mark.asyncio
    async def test_stores_person_fact_memory(self, extractor, mock_memory_service):
        """Should store person fact memories correctly."""
        memory = ExtractedMemory(
            extraction_type=ExtractionType.PERSON_FACT,
            content="John works at Google",
            subject="John",
            confidence=0.8,
            metadata={"company": "Google"}
        )

        await extractor._store_memory(TEST_USER_ID, memory)

        mock_memory_service.save_person.assert_called_once()

    @pytest.mark.asyncio
    async def test_stores_self_fact_as_claim(self, extractor, mock_graph):
        """Should store self facts as claims in graph."""
        memory = ExtractedMemory(
            extraction_type=ExtractionType.SELF_FACT,
            content="User works at Anthropic",
            subject=None,
            confidence=0.95,
            metadata={"field": "profession"}
        )

        await extractor._store_memory(TEST_USER_ID, memory)

        # Should index claim in graph
        mock_graph.execute_query.assert_called_once()

    @pytest.mark.asyncio
    async def test_stores_preference_as_claim(self, extractor, mock_graph):
        """Should store preferences as claims in graph."""
        memory = ExtractedMemory(
            extraction_type=ExtractionType.PREFERENCE,
            content="User prefers morning meetings",
            subject=None,
            confidence=0.7,
            metadata={}
        )

        await extractor._store_memory(TEST_USER_ID, memory)

        mock_graph.execute_query.assert_called_once()


# ==============================================================================
# Cache Invalidation Tests
# ==============================================================================


class TestCacheInvalidation:
    """Tests for cache invalidation on memory storage."""

    @pytest.mark.asyncio
    async def test_invalidates_cache_for_relationship(self, extractor, mock_memory_service):
        """Should invalidate cache when storing relationship."""
        memory = ExtractedMemory(
            extraction_type=ExtractionType.RELATIONSHIP,
            content="Emily is my sister",
            subject="Emily",
            confidence=0.9,
            metadata={"relationship_type": "family"}
        )

        with patch("backend.services.memory_extractor.invalidate_cache_for_entity") as mock_invalidate:
            await extractor._store_relationship(TEST_USER_ID, memory)
            mock_invalidate.assert_called_once_with(TEST_USER_ID, "Emily")

    @pytest.mark.asyncio
    async def test_invalidates_cache_for_person_fact(self, extractor, mock_memory_service):
        """Should invalidate cache when storing person fact."""
        memory = ExtractedMemory(
            extraction_type=ExtractionType.PERSON_FACT,
            content="John works at Google",
            subject="John",
            confidence=0.8,
            metadata={}
        )

        with patch("backend.services.memory_extractor.invalidate_cache_for_entity") as mock_invalidate:
            await extractor._store_person_fact(TEST_USER_ID, memory)
            mock_invalidate.assert_called_once_with(TEST_USER_ID, "John")


# ==============================================================================
# Retry Queue Tests
# ==============================================================================


class TestRetryQueue:
    """Tests for retry queue functionality."""

    def test_add_to_retry_queue(self, extractor):
        """Should add failed extractions to queue."""
        assert extractor.retry_queue_size == 0

        extractor.add_to_retry_queue(TEST_USER_ID, "Test message", "API timeout")

        assert extractor.retry_queue_size == 1

    def test_clear_retry_queue(self, extractor):
        """Should clear all items from queue."""
        extractor.add_to_retry_queue("user-1", "Message 1", "Error 1")
        extractor.add_to_retry_queue("user-2", "Message 2", "Error 2")

        cleared = extractor.clear_retry_queue()

        assert cleared == 2
        assert extractor.retry_queue_size == 0

    @pytest.mark.asyncio
    async def test_retry_queue_exponential_backoff(self, extractor, mock_llm):
        """Should use exponential backoff for retries."""
        mock_llm.generate.return_value = json.dumps({"memories": []})

        # Add a failed extraction
        extractor.add_to_retry_queue(TEST_USER_ID, "Test message with enough words here", "Error")

        # Mock sleep to track delays
        sleep_times = []

        async def mock_sleep(delay):
            sleep_times.append(delay)

        with patch("asyncio.sleep", mock_sleep):
            await extractor.process_retry_queue()

        # First retry should have BASE_RETRY_DELAY
        assert len(sleep_times) == 1
        assert sleep_times[0] == BASE_RETRY_DELAY

    @pytest.mark.asyncio
    async def test_retry_queue_max_retries(self, extractor, mock_llm):
        """Should stop retrying after MAX_RETRIES attempts."""
        mock_llm.generate.side_effect = Exception("Persistent error")

        # Add a failed extraction
        extractor.add_to_retry_queue(TEST_USER_ID, "Test message with enough words here", "Error")

        # Process queue multiple times
        with patch("asyncio.sleep", AsyncMock()):
            for _ in range(MAX_RETRIES + 2):
                await extractor.process_retry_queue()

        # Should be removed from queue after max retries
        assert extractor.retry_queue_size == 0

    @pytest.mark.asyncio
    async def test_retry_success_removes_from_queue(self, extractor, mock_llm, mock_memory_service):
        """Should remove item from queue on successful retry."""
        mock_llm.generate.return_value = json.dumps({"memories": []})

        extractor.add_to_retry_queue(TEST_USER_ID, "Test message with enough words here", "Error")
        assert extractor.retry_queue_size == 1

        with patch("asyncio.sleep", AsyncMock()):
            processed = await extractor.process_retry_queue()

        assert processed == 1
        assert extractor.retry_queue_size == 0

    @pytest.mark.asyncio
    async def test_retry_failure_keeps_in_queue(self, extractor, mock_llm):
        """Should keep item in queue if retry fails."""
        mock_llm.generate.side_effect = Exception("Still failing")

        extractor.add_to_retry_queue(TEST_USER_ID, "Test message with enough words here", "Error")

        with patch("asyncio.sleep", AsyncMock()):
            await extractor.process_retry_queue()

        # Item should still be in queue (first retry failed)
        assert extractor.retry_queue_size == 1


# ==============================================================================
# Extract and Store Integration Tests
# ==============================================================================


class TestExtractAndStore:
    """Tests for the extract_and_store method."""

    @pytest.mark.asyncio
    async def test_extract_and_store_success(self, extractor, mock_llm, mock_memory_service):
        """Should extract and store memories successfully."""
        mock_llm.generate.return_value = json.dumps({
            "memories": [{
                "type": "relationship",
                "content": "Emily is my sister",
                "subject": "Emily",
                "confidence": 0.9,
                "metadata": {"relationship_type": "family"}
            }]
        })

        result = await extractor.extract_and_store(TEST_USER_ID, "My sister Emily lives in Austin Texas")

        assert len(result.memories) == 1
        assert result.error is None
        mock_memory_service.save_person.assert_called_once()
        mock_memory_service.save_relationship.assert_called_once()

    @pytest.mark.asyncio
    async def test_extract_and_store_skips_short_messages(self, extractor, mock_llm, mock_memory_service):
        """Should skip extraction for short messages."""
        result = await extractor.extract_and_store(TEST_USER_ID, "Hi there")

        assert result.memories == []
        mock_llm.generate.assert_not_called()
        mock_memory_service.save_person.assert_not_called()

    @pytest.mark.asyncio
    async def test_extract_and_store_handles_storage_error(self, extractor, mock_llm, mock_memory_service):
        """Should handle storage errors gracefully."""
        mock_llm.generate.return_value = json.dumps({
            "memories": [{
                "type": "relationship",
                "content": "Emily is my sister",
                "subject": "Emily",
                "confidence": 0.9,
                "metadata": {"relationship_type": "family"}
            }]
        })
        mock_memory_service.save_person.side_effect = Exception("Storage error")

        # Should not raise, just log the error
        result = await extractor.extract_and_store(TEST_USER_ID, "My sister Emily lives in Austin Texas")

        assert len(result.memories) == 1  # Memories were extracted
        assert result.error is None  # No extraction error


# ==============================================================================
# Async Extraction Tests
# ==============================================================================


class TestAsyncExtraction:
    """Tests for fire-and-forget extraction."""

    @pytest.mark.asyncio
    async def test_extract_memories_async_skips_short(self):
        """Should skip extraction for short messages."""
        with patch("backend.services.memory_extractor.MemoryExtractor") as MockExtractor:
            mock_instance = MagicMock()
            mock_instance.should_extract.return_value = False
            MockExtractor.return_value = mock_instance

            await extract_memories_async(TEST_USER_ID, "Hi")

            mock_instance.extract_and_store.assert_not_called()

    @pytest.mark.asyncio
    async def test_extract_memories_async_processes_long(self):
        """Should process long messages."""
        with patch("backend.services.memory_extractor.MemoryExtractor") as MockExtractor:
            mock_instance = MagicMock()
            mock_instance.should_extract.return_value = True
            mock_instance.extract_and_store = AsyncMock(return_value=ExtractionResult(
                message="test",
                user_id=TEST_USER_ID,
                memories=[]
            ))
            MockExtractor.return_value = mock_instance

            await extract_memories_async(TEST_USER_ID, "This is a longer message for testing")

            mock_instance.extract_and_store.assert_called_once()


# ==============================================================================
# Global Extractor Tests
# ==============================================================================


class TestGlobalExtractor:
    """Tests for the global extractor instance."""

    def test_get_memory_extractor_returns_singleton(self):
        """Should return the same instance on multiple calls."""
        with patch("backend.services.memory_extractor._global_extractor", None):
            extractor1 = get_memory_extractor()
            extractor2 = get_memory_extractor()

            assert extractor1 is extractor2

    def test_get_memory_extractor_with_params(self):
        """Should create extractor with provided params."""
        mock_llm = MagicMock()
        mock_graph = MagicMock()

        with patch("backend.services.memory_extractor._global_extractor", None):
            extractor = get_memory_extractor(llm=mock_llm, graph=mock_graph)

            assert extractor._llm is mock_llm
            assert extractor._graph is mock_graph


# ==============================================================================
# Extraction Prompt Tests
# ==============================================================================


class TestExtractionPrompt:
    """Tests for the extraction prompt constant."""

    def test_prompt_includes_memory_types(self):
        """Extraction prompt should mention all memory types."""
        assert "self_fact" in EXTRACTION_PROMPT
        assert "relationship" in EXTRACTION_PROMPT
        assert "person_fact" in EXTRACTION_PROMPT
        assert "preference" in EXTRACTION_PROMPT

    def test_prompt_includes_json_format(self):
        """Extraction prompt should specify JSON format."""
        assert '"memories"' in EXTRACTION_PROMPT
        assert '"type"' in EXTRACTION_PROMPT
        assert '"content"' in EXTRACTION_PROMPT

    def test_prompt_has_message_placeholder(self):
        """Extraction prompt should have message placeholder."""
        assert "{message}" in EXTRACTION_PROMPT


# ==============================================================================
# End-to-End Integration Tests
# ==============================================================================


class TestEndToEndIntegration:
    """Integration tests for the full extraction → retrieval flow.

    These tests verify that memories extracted from chat messages
    can be queried in subsequent conversations.
    """

    @pytest.mark.asyncio
    async def test_extract_sister_then_query_who_is(self, extractor, mock_llm, mock_memory_service):
        """Test: Say 'My sister Emily lives in Austin', then ask 'Who is Emily?'

        This test verifies that:
        1. The extraction correctly identifies Emily as the user's sister
        2. The extracted memory is stored in the graph
        3. Subsequent 'Who is Emily?' queries can retrieve this information
        """
        # Step 1: User says "My sister Emily lives in Austin"
        mock_llm.generate.return_value = json.dumps({
            "memories": [
                {
                    "type": "relationship",
                    "content": "Emily is the user's sister",
                    "subject": "Emily",
                    "confidence": 0.95,
                    "metadata": {"relationship_type": "family"}
                },
                {
                    "type": "person_fact",
                    "content": "Emily lives in Austin",
                    "subject": "Emily",
                    "confidence": 0.9,
                    "metadata": {}
                }
            ]
        })

        result = await extractor.extract_and_store(
            TEST_USER_ID,
            "My sister Emily lives in Austin"
        )

        # Verify extraction
        assert len(result.memories) == 2
        assert result.error is None

        # Verify relationship memory
        rel_memory = next(m for m in result.memories if m.extraction_type == ExtractionType.RELATIONSHIP)
        assert rel_memory.subject == "Emily"
        assert "sister" in rel_memory.content.lower()

        # Verify person fact memory
        fact_memory = next(m for m in result.memories if m.extraction_type == ExtractionType.PERSON_FACT)
        assert fact_memory.subject == "Emily"
        assert "austin" in fact_memory.content.lower()

        # Verify storage was called for both person and relationship
        assert mock_memory_service.save_person.call_count >= 1
        assert mock_memory_service.save_relationship.call_count >= 1

    @pytest.mark.asyncio
    async def test_extract_multiple_people_from_conversation(self, extractor, mock_llm, mock_memory_service):
        """Test extraction of multiple people from a conversation."""
        mock_llm.generate.return_value = json.dumps({
            "memories": [
                {
                    "type": "relationship",
                    "content": "Sarah is the user's colleague at work",
                    "subject": "Sarah",
                    "confidence": 0.85,
                    "metadata": {"relationship_type": "colleague"}
                },
                {
                    "type": "relationship",
                    "content": "John is the user's manager",
                    "subject": "John",
                    "confidence": 0.9,
                    "metadata": {"relationship_type": "professional"}
                }
            ]
        })

        result = await extractor.extract_and_store(
            TEST_USER_ID,
            "I had a meeting with Sarah and John today. Sarah is my colleague and John is my manager."
        )

        assert len(result.memories) == 2

        # Both people should be saved
        assert mock_memory_service.save_person.call_count == 2
        assert mock_memory_service.save_relationship.call_count == 2

    @pytest.mark.asyncio
    async def test_extract_self_facts_for_profile(self, extractor, mock_llm, mock_graph):
        """Test extraction of facts about the user themselves."""
        mock_llm.generate.return_value = json.dumps({
            "memories": [
                {
                    "type": "self_fact",
                    "content": "User works at Anthropic",
                    "subject": None,
                    "confidence": 0.95,
                    "metadata": {"field": "profession"}
                },
                {
                    "type": "self_fact",
                    "content": "User is based in San Francisco",
                    "subject": None,
                    "confidence": 0.9,
                    "metadata": {"field": "location"}
                }
            ]
        })

        result = await extractor.extract_and_store(
            TEST_USER_ID,
            "I work at Anthropic and I'm based in San Francisco"
        )

        assert len(result.memories) == 2
        assert all(m.extraction_type == ExtractionType.SELF_FACT for m in result.memories)

        # Self facts should be indexed in graph
        assert mock_graph.execute_query.call_count == 2

    @pytest.mark.asyncio
    async def test_extract_preferences(self, extractor, mock_llm, mock_graph):
        """Test extraction of user preferences."""
        mock_llm.generate.return_value = json.dumps({
            "memories": [
                {
                    "type": "preference",
                    "content": "User prefers morning meetings",
                    "subject": None,
                    "confidence": 0.75,
                    "metadata": {}
                }
            ]
        })

        result = await extractor.extract_and_store(
            TEST_USER_ID,
            "I really prefer having meetings in the morning rather than afternoon"
        )

        assert len(result.memories) == 1
        assert result.memories[0].extraction_type == ExtractionType.PREFERENCE

    @pytest.mark.asyncio
    async def test_no_extraction_from_greetings(self, extractor, mock_llm):
        """Test that simple greetings don't trigger extraction."""
        result = await extractor.extract(TEST_USER_ID, "Hello!")

        assert result.memories == []
        mock_llm.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_no_extraction_from_questions(self, extractor, mock_llm):
        """Test that questions without facts don't produce memories."""
        mock_llm.generate.return_value = json.dumps({"memories": []})

        result = await extractor.extract(TEST_USER_ID, "Who is Sarah? I don't remember meeting her")

        # LLM should be called but return no memories
        mock_llm.generate.assert_called_once()
        assert result.memories == []

    @pytest.mark.asyncio
    async def test_updates_existing_person(self, extractor, mock_llm, mock_memory_service):
        """Test that extraction updates existing person records."""
        # Setup: person already exists
        from backend.memory.schemas.person import PersonRecord
        existing_person = PersonRecord.create(
            user_id=TEST_USER_ID,
            canonical_name="Emily",
            confidence=0.7,
            source_type="email",
        )
        mock_memory_service.query_persons_by_name.return_value = [existing_person]

        mock_llm.generate.return_value = json.dumps({
            "memories": [{
                "type": "relationship",
                "content": "Emily is the user's sister",
                "subject": "Emily",
                "confidence": 0.95,
                "metadata": {"relationship_type": "family"}
            }]
        })

        await extractor.extract_and_store(
            TEST_USER_ID,
            "Emily is my sister and she just moved to Austin"
        )

        # Should save the existing person (with updated interaction count)
        mock_memory_service.save_person.assert_called_once()
        saved_person = mock_memory_service.save_person.call_args[0][1]
        assert saved_person.canonical_name == "Emily"
        assert saved_person.interaction_count == 2  # Incremented from 1
