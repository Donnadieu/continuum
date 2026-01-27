"""Tests for query analysis module.

Tests cover:
- Greeting detection
- Self-referential query detection
- QueryAnalyzer intent classification
- Query variation handling
"""

import json
import pytest
from unittest.mock import AsyncMock

from backend.query.analysis import (
    QueryAnalyzer,
    is_greeting,
    is_self_referential_query,
)


# ==============================================================================
# Greeting Detection Tests
# ==============================================================================


class TestIsGreeting:
    """Tests for the is_greeting function."""

    @pytest.mark.parametrize("query", [
        "hi",
        "Hi",
        "HI",
        "hello",
        "Hello",
        "hey",
        "Hey!",
        "howdy",
        "greetings",
        "yo",
        "sup",
        "what's up",
        "whats up",
        "hiya",
        "good morning",
        "Good Morning",
        "good afternoon",
        "good evening",
        "good day",
        "hi there",
        "hello there",
        "hey there",
        "hi!",
        "hello.",
        "hey,",
    ])
    def test_detects_greetings(self, query):
        """Test that common greetings are detected."""
        assert is_greeting(query) is True

    @pytest.mark.parametrize("query", [
        "who is John?",
        "hello world program",
        "hi there, can you help me?",
        "good morning meeting notes",
        "hey what time is my meeting",
        "hi John, how are you",
        "greeting cards",
        "hello.py",
    ])
    def test_rejects_non_greetings(self, query):
        """Test that non-greeting queries are rejected."""
        assert is_greeting(query) is False


# ==============================================================================
# Self-Referential Query Detection Tests
# ==============================================================================


class TestIsSelfReferentialQuery:
    """Tests for the is_self_referential_query function."""

    @pytest.mark.parametrize("query", [
        "who am I?",
        "Who am I",
        "WHO AM I?",
        "who am i",
        "tell me about myself",
        "Tell me about myself",
        "what do you know about me?",
        "What do you know about me",
        "what do you know about myself?",
        "describe me",
        "Describe me",
        "who do you think i am?",
        "what can you tell me about myself?",
        "what information do you have about me?",
        "what am I like?",
        "summarize what you know about me",
    ])
    def test_detects_self_referential_queries(self, query):
        """Test that self-referential queries are detected."""
        assert is_self_referential_query(query) is True

    @pytest.mark.parametrize("query", [
        "who is John?",
        "tell me about John",
        "what do you know about Sarah?",
        "describe the meeting",
        "who am I meeting with?",
        "what am I supposed to do today?",
        "tell me about my schedule",
        "what do you know about my team?",
    ])
    def test_rejects_non_self_referential_queries(self, query):
        """Test that non-self-referential queries are rejected."""
        assert is_self_referential_query(query) is False


# ==============================================================================
# QueryAnalyzer Tests
# ==============================================================================


class TestQueryAnalyzer:
    """Tests for the QueryAnalyzer class."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        llm = AsyncMock()
        llm.generate = AsyncMock()
        return llm

    @pytest.fixture
    def analyzer(self, mock_llm):
        """Create a QueryAnalyzer with mocked LLM."""
        return QueryAnalyzer(mock_llm)

    @pytest.mark.asyncio
    async def test_greeting_detection_bypasses_llm(self, analyzer, mock_llm):
        """Test that greetings are classified without LLM call."""
        result = await analyzer.analyze("hello")

        assert result["query_type"] == "greeting"
        assert result["entities"] == []
        assert result["needs_semantic_search"] is False
        mock_llm.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_self_referential_detection_bypasses_llm(self, analyzer, mock_llm):
        """Test that self-referential queries are classified without LLM call."""
        result = await analyzer.analyze("who am I?")

        assert result["query_type"] == "self_referential"
        assert result["entities"] == []
        assert result["needs_semantic_search"] is False
        mock_llm.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_who_is_query_uses_llm(self, analyzer, mock_llm):
        """Test that 'who is X' queries use LLM for analysis."""
        mock_llm.generate.return_value = json.dumps({
            "query_type": "who_is",
            "entities": ["John Doe"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        })

        result = await analyzer.analyze("Who is John Doe?")

        assert result["query_type"] == "who_is"
        assert "John Doe" in result["entities"]
        mock_llm.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_how_do_i_know_query_uses_llm(self, analyzer, mock_llm):
        """Test that 'how do I know X' queries use LLM for analysis."""
        mock_llm.generate.return_value = json.dumps({
            "query_type": "how_do_i_know",
            "entities": ["Sarah Chen"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        })

        result = await analyzer.analyze("How do I know Sarah Chen?")

        assert result["query_type"] == "how_do_i_know"
        assert "Sarah Chen" in result["entities"]

    @pytest.mark.asyncio
    async def test_tell_me_about_query_classified_as_who_is(self, analyzer, mock_llm):
        """Test that 'tell me about X' is classified as who_is."""
        mock_llm.generate.return_value = json.dumps({
            "query_type": "who_is",
            "entities": ["Mike"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        })

        result = await analyzer.analyze("Tell me about Mike")

        assert result["query_type"] == "who_is"
        assert "Mike" in result["entities"]

    @pytest.mark.asyncio
    async def test_what_do_you_know_about_query_classified_as_who_is(self, analyzer, mock_llm):
        """Test that 'what do you know about X' is classified as who_is."""
        mock_llm.generate.return_value = json.dumps({
            "query_type": "who_is",
            "entities": ["Emily"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        })

        result = await analyzer.analyze("What do you know about Emily?")

        assert result["query_type"] == "who_is"
        assert "Emily" in result["entities"]

    @pytest.mark.asyncio
    async def test_general_query_uses_llm(self, analyzer, mock_llm):
        """Test that general queries use LLM for analysis."""
        mock_llm.generate.return_value = json.dumps({
            "query_type": "general",
            "entities": ["Acme Corp", "project meeting"],
            "relationships": [],
            "time_context": "last week",
            "needs_semantic_search": True,
        })

        result = await analyzer.analyze("What did I discuss with Acme Corp last week?")

        assert result["query_type"] == "general"
        assert "Acme Corp" in result["entities"]
        assert result["time_context"] == "last week"
        assert result["needs_semantic_search"] is True

    @pytest.mark.asyncio
    async def test_handles_llm_json_with_markdown_code_block(self, analyzer, mock_llm):
        """Test that markdown code blocks in LLM response are handled."""
        mock_llm.generate.return_value = """```json
{
    "query_type": "relationship",
    "entities": ["Alice", "Bob"],
    "relationships": ["works with"],
    "time_context": null,
    "needs_semantic_search": true
}
```"""

        result = await analyzer.analyze("How do Alice and Bob know each other?")

        assert result["query_type"] == "relationship"
        assert "Alice" in result["entities"]
        assert "Bob" in result["entities"]

    @pytest.mark.asyncio
    async def test_handles_invalid_json_response(self, analyzer, mock_llm):
        """Test that invalid JSON response falls back to default analysis."""
        mock_llm.generate.return_value = "This is not valid JSON"

        result = await analyzer.analyze("Random query")

        assert result["query_type"] == "general"
        assert result["entities"] == []
        assert result["needs_semantic_search"] is True

    @pytest.mark.asyncio
    async def test_handles_llm_exception(self, analyzer, mock_llm):
        """Test that LLM exceptions fall back to default analysis."""
        mock_llm.generate.side_effect = Exception("LLM error")

        result = await analyzer.analyze("Some query")

        assert result["query_type"] == "general"
        assert result["entities"] == []
        assert result["needs_semantic_search"] is True


# ==============================================================================
# Query Variations Tests (Integration-style unit tests)
# ==============================================================================


class TestQueryVariations:
    """Tests for various query phrasings that should produce similar results."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM that classifies who_is queries."""
        llm = AsyncMock()
        llm.generate = AsyncMock(return_value=json.dumps({
            "query_type": "who_is",
            "entities": ["Sarah"],
            "relationships": [],
            "time_context": None,
            "needs_semantic_search": False,
        }))
        return llm

    @pytest.fixture
    def analyzer(self, mock_llm):
        """Create a QueryAnalyzer with mocked LLM."""
        return QueryAnalyzer(mock_llm)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("query", [
        "Who is Sarah?",
        "who is sarah",
        "Tell me about Sarah",
        "What do you know about Sarah?",
        "Can you tell me about Sarah?",
    ])
    async def test_who_is_variations_all_use_llm(self, query, analyzer, mock_llm):
        """Test that various 'who is' phrasings all use LLM for classification."""
        # Reset mock for each call
        mock_llm.generate.reset_mock()

        result = await analyzer.analyze(query)

        # All these should trigger LLM analysis (not be handled by pattern matching)
        mock_llm.generate.assert_called_once()
        assert result["query_type"] == "who_is"


# ==============================================================================
# Edge Cases Tests
# ==============================================================================


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    def test_empty_string_not_greeting(self):
        """Test that empty string is not a greeting."""
        assert is_greeting("") is False

    def test_whitespace_only_not_greeting(self):
        """Test that whitespace-only string is not a greeting."""
        assert is_greeting("   ") is False

    def test_empty_string_not_self_referential(self):
        """Test that empty string is not self-referential."""
        assert is_self_referential_query("") is False

    def test_whitespace_preserved_in_greeting(self):
        """Test that leading/trailing whitespace is handled."""
        assert is_greeting("  hello  ") is True
        assert is_greeting("\thello\n") is True

    def test_whitespace_preserved_in_self_referential(self):
        """Test that leading/trailing whitespace is handled."""
        assert is_self_referential_query("  who am I?  ") is True
        assert is_self_referential_query("\twho am I?\n") is True
