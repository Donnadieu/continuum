"""Tests for response generation module.

Tests cover:
- Today's date is included in prompts
- ResponseGenerator formatting
- Citation building
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.query.response import (
    ResponseGenerator,
    UserContext,
    QueryResult,
    Citation,
    RESPONSE_GENERATION_PROMPT,
    RESPONSE_GENERATION_WITH_IDENTITY_PROMPT,
    CONVERSATIONAL_PROMPT,
)


# ==============================================================================
# Prompt Template Tests
# ==============================================================================


class TestPromptTemplates:
    """Tests for prompt templates."""

    def test_response_prompt_has_today_placeholder(self):
        """RESPONSE_GENERATION_PROMPT contains {today} placeholder."""
        assert "{today}" in RESPONSE_GENERATION_PROMPT

    def test_identity_prompt_has_today_placeholder(self):
        """RESPONSE_GENERATION_WITH_IDENTITY_PROMPT contains {today} placeholder."""
        assert "{today}" in RESPONSE_GENERATION_WITH_IDENTITY_PROMPT

    def test_conversational_prompt_has_today_placeholder(self):
        """CONVERSATIONAL_PROMPT contains {today} placeholder."""
        assert "{today}" in CONVERSATIONAL_PROMPT

    def test_prompts_contain_todays_date_text(self):
        """Prompts contain 'Today's date:' label."""
        assert "Today's date:" in RESPONSE_GENERATION_PROMPT
        assert "Today's date:" in RESPONSE_GENERATION_WITH_IDENTITY_PROMPT
        assert "Today's date:" in CONVERSATIONAL_PROMPT

    def test_response_prompt_has_provenance_rule(self):
        """RESPONSE_GENERATION_PROMPT contains provenance rule."""
        assert "PROVENANCE RULE" in RESPONSE_GENERATION_PROMPT
        assert "NEVER" in RESPONSE_GENERATION_PROMPT
        assert "evidence" in RESPONSE_GENERATION_PROMPT.lower()

    def test_identity_prompt_has_provenance_rule(self):
        """RESPONSE_GENERATION_WITH_IDENTITY_PROMPT contains provenance rule."""
        assert "PROVENANCE RULE" in RESPONSE_GENERATION_WITH_IDENTITY_PROMPT
        assert "NEVER" in RESPONSE_GENERATION_WITH_IDENTITY_PROMPT
        assert "evidence" in RESPONSE_GENERATION_WITH_IDENTITY_PROMPT.lower()

    def test_conversational_prompt_has_provenance_rule(self):
        """CONVERSATIONAL_PROMPT contains provenance rule (no evidence available)."""
        assert "PROVENANCE RULE" in CONVERSATIONAL_PROMPT
        assert "NEVER" in CONVERSATIONAL_PROMPT
        assert "I don't know" in CONVERSATIONAL_PROMPT or "don't have" in CONVERSATIONAL_PROMPT


# ==============================================================================
# ResponseGenerator Tests
# ==============================================================================


class TestResponseGenerator:
    """Tests for ResponseGenerator class."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        llm = AsyncMock()
        llm.generate = AsyncMock(return_value="Generated response")
        return llm

    @pytest.fixture
    def generator(self, mock_llm):
        """Create a ResponseGenerator with mocked LLM."""
        return ResponseGenerator(mock_llm)

    @pytest.mark.asyncio
    async def test_generate_with_evidence_includes_today_date(self, generator, mock_llm):
        """Generate with evidence includes today's date in prompt."""
        evidence = [
            {
                "type": "entity",
                "name": "Alice",
                "entity_type": "person",
                "source_id": "person-123",
                "confidence": 0.9,
                "data": {},
            }
        ]

        await generator.generate("Who is Alice?", evidence)

        # Check that generate was called with a prompt containing today's date
        call_args = mock_llm.generate.call_args
        prompt = call_args.kwargs.get("prompt", call_args.args[0] if call_args.args else "")

        # Get expected date format
        expected_date = datetime.now(timezone.utc).strftime("%A, %B %d, %Y")

        assert expected_date in prompt
        assert "Today's date:" in prompt

    @pytest.mark.asyncio
    async def test_generate_with_user_context_includes_today_date(self, generator, mock_llm):
        """Generate with user context includes today's date in prompt."""
        evidence = [
            {
                "type": "entity",
                "name": "Alice",
                "entity_type": "person",
                "source_id": "person-123",
                "confidence": 0.9,
                "data": {},
            }
        ]
        user_context = UserContext(
            display_name="John Doe",
            email="john@example.com",
        )

        await generator.generate("Who is Alice?", evidence, user_context)

        # Check that generate was called with identity prompt containing today's date
        call_args = mock_llm.generate.call_args
        prompt = call_args.kwargs.get("prompt", call_args.args[0] if call_args.args else "")

        expected_date = datetime.now(timezone.utc).strftime("%A, %B %d, %Y")

        assert expected_date in prompt
        assert "Today's date:" in prompt
        assert "John Doe" in prompt  # User name should be in identity prompt

    @pytest.mark.asyncio
    async def test_generate_without_evidence_uses_conversational_prompt(self, generator, mock_llm):
        """Generate without evidence uses conversational prompt with today's date."""
        await generator.generate("Hello!", [])

        call_args = mock_llm.generate.call_args
        prompt = call_args.kwargs.get("prompt", call_args.args[0] if call_args.args else "")

        expected_date = datetime.now(timezone.utc).strftime("%A, %B %d, %Y")

        assert expected_date in prompt
        assert "Today's date:" in prompt

    @pytest.mark.asyncio
    async def test_generate_returns_query_result(self, generator, mock_llm):
        """Generate returns a QueryResult object."""
        evidence = [
            {
                "type": "entity",
                "name": "Alice",
                "entity_type": "person",
                "source_id": "person-123",
                "confidence": 0.9,
                "data": {},
            }
        ]

        result = await generator.generate("Who is Alice?", evidence)

        assert isinstance(result, QueryResult)
        assert result.answer == "Generated response"
        assert len(result.citations) == 1

    @pytest.mark.asyncio
    async def test_generate_builds_citations_from_evidence(self, generator, mock_llm):
        """Generate builds citations from evidence items."""
        evidence = [
            {
                "type": "entity",
                "name": "Alice Smith",
                "entity_type": "person",
                "source_id": "person-123",
                "confidence": 0.95,
                "data": {"current_company": "Acme"},
            },
            {
                "type": "relationship",
                "from_name": "User",
                "to_name": "Alice",
                "relationship_type": "colleague",
                "source_id": "rel-456",
                "confidence": 0.8,
            },
        ]

        result = await generator.generate("Tell me about Alice", evidence)

        assert len(result.citations) == 2
        assert result.citations[0].source_id == "person-123"
        assert result.citations[0].confidence == 0.95
        assert result.citations[1].source_id == "rel-456"
        assert result.citations[1].confidence == 0.8

    @pytest.mark.asyncio
    async def test_generate_calculates_average_confidence(self, generator, mock_llm):
        """Generate calculates average confidence from evidence."""
        evidence = [
            {"type": "entity", "name": "Alice", "source_id": "1", "confidence": 0.8, "data": {}},
            {"type": "entity", "name": "Bob", "source_id": "2", "confidence": 0.6, "data": {}},
        ]

        result = await generator.generate("Who are they?", evidence)

        expected_avg = (0.8 + 0.6) / 2
        assert result.confidence == expected_avg

    @pytest.mark.asyncio
    async def test_generate_handles_llm_error(self, generator, mock_llm):
        """Generate handles LLM errors gracefully."""
        mock_llm.generate.side_effect = Exception("LLM error")
        evidence = [{"type": "entity", "name": "Alice", "source_id": "1", "confidence": 0.9, "data": {}}]

        result = await generator.generate("Who is Alice?", evidence)

        assert "error" in result.answer.lower()
        assert result.confidence == 0.0


# ==============================================================================
# UserContext Tests
# ==============================================================================


class TestUserContext:
    """Tests for UserContext class."""

    def test_get_name_returns_display_name(self):
        """get_name returns display_name when available."""
        ctx = UserContext(display_name="John Doe", email="john@example.com")
        assert ctx.get_name() == "John Doe"

    def test_get_name_falls_back_to_email_prefix(self):
        """get_name falls back to email prefix when no display_name."""
        ctx = UserContext(email="john.doe@example.com")
        assert ctx.get_name() == "john.doe"

    def test_get_name_returns_there_when_empty(self):
        """get_name returns 'there' when no name or email."""
        ctx = UserContext()
        assert ctx.get_name() == "there"

    def test_get_first_name(self):
        """get_first_name returns first part of display_name."""
        ctx = UserContext(display_name="John Michael Doe")
        assert ctx.get_first_name() == "John"

    def test_format_context_with_profession(self):
        """format_context includes profession."""
        ctx = UserContext(display_name="John Doe", profession="Software Engineer")
        result = ctx.format_context()
        assert "Software Engineer" in result
        assert "John" in result

    def test_format_context_empty_when_no_data(self):
        """format_context returns empty string when no data."""
        ctx = UserContext()
        assert ctx.format_context() == ""

    def test_get_aliases_includes_name_variations(self):
        """get_aliases generates variations from display_name and email."""
        ctx = UserContext(
            display_name="John Doe",
            email="jdoe@example.com",
        )
        aliases = ctx.get_aliases()

        assert "john doe" in aliases
        assert "john" in aliases
        assert "doe" in aliases
        assert "jd" in aliases  # initials
        assert "jdoe" in aliases  # email prefix

    def test_is_current_user_matches_aliases(self):
        """is_current_user returns True for matching aliases."""
        ctx = UserContext(display_name="John Doe", email="jdoe@example.com")

        assert ctx.is_current_user("John Doe") is True
        assert ctx.is_current_user("john") is True
        assert ctx.is_current_user("JDOE") is True
        assert ctx.is_current_user("Alice") is False


# ==============================================================================
# Citation Tests
# ==============================================================================


class TestCitation:
    """Tests for Citation dataclass."""

    def test_citation_creation(self):
        """Citation can be created with all fields."""
        citation = Citation(
            source_type="entity",
            source_id="person-123",
            excerpt="Alice works at Acme",
            confidence=0.95,
        )

        assert citation.source_type == "entity"
        assert citation.source_id == "person-123"
        assert citation.excerpt == "Alice works at Acme"
        assert citation.confidence == 0.95

    def test_citation_default_confidence(self):
        """Citation has default confidence of 0.0."""
        citation = Citation(
            source_type="entity",
            source_id="123",
            excerpt="text",
        )
        assert citation.confidence == 0.0


# ==============================================================================
# QueryResult Tests
# ==============================================================================


class TestQueryResult:
    """Tests for QueryResult dataclass."""

    def test_query_result_creation(self):
        """QueryResult can be created with all fields."""
        result = QueryResult(
            answer="Alice is your colleague.",
            citations=[Citation("entity", "123", "excerpt", 0.9)],
            entities_mentioned=["person-123"],
            confidence=0.9,
        )

        assert result.answer == "Alice is your colleague."
        assert len(result.citations) == 1
        assert result.entities_mentioned == ["person-123"]
        assert result.confidence == 0.9

    def test_query_result_defaults(self):
        """QueryResult has sensible defaults."""
        result = QueryResult(answer="Hello")

        assert result.citations == []
        assert result.entities_mentioned == []
        assert result.confidence == 0.0
