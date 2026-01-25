"""Tests for retriever module functions."""

import pytest

from backend.query.retriever import is_self_referential_query, RetrievalOrchestrator
from backend.query.response import QueryResult


class TestIsSelfReferentialQuery:
    """Tests for is_self_referential_query function."""

    def test_who_am_i_basic(self):
        """Should match 'who am I' variations."""
        assert is_self_referential_query("who am I") is True
        assert is_self_referential_query("who am i") is True
        assert is_self_referential_query("Who am I?") is True
        assert is_self_referential_query("who am I?") is True

    def test_who_am_i_with_whitespace(self):
        """Should handle leading/trailing whitespace."""
        assert is_self_referential_query("  who am I  ") is True
        assert is_self_referential_query("\twho am I\n") is True
        assert is_self_referential_query("   who am I?   ") is True

    def test_tell_me_about_myself(self):
        """Should match 'tell me about myself' variations."""
        assert is_self_referential_query("tell me about myself") is True
        assert is_self_referential_query("Tell me about myself") is True
        assert is_self_referential_query("tell me about myself?") is True

    def test_what_do_you_know_about_me(self):
        """Should match 'what do you know about me' variations."""
        assert is_self_referential_query("what do you know about me") is True
        assert is_self_referential_query("What do you know about me?") is True
        assert is_self_referential_query("what do you know about myself") is True
        assert is_self_referential_query("what do you know about myself?") is True

    def test_describe_me(self):
        """Should match 'describe me' variations."""
        assert is_self_referential_query("describe me") is True
        assert is_self_referential_query("Describe me") is True
        assert is_self_referential_query("describe me?") is True

    def test_who_do_you_think_i_am(self):
        """Should match 'who do you think I am' variations."""
        assert is_self_referential_query("who do you think i am") is True
        assert is_self_referential_query("Who do you think I am?") is True

    def test_what_can_you_tell_me_about_myself(self):
        """Should match 'what can you tell me about myself' variations."""
        assert is_self_referential_query("what can you tell me about myself") is True
        assert is_self_referential_query("What can you tell me about myself?") is True

    def test_what_information_do_you_have_about_me(self):
        """Should match 'what information do you have about me' variations."""
        assert is_self_referential_query("what information do you have about me") is True
        assert is_self_referential_query("What information do you have about me?") is True

    def test_what_am_i_like(self):
        """Should match 'what am I like' variations."""
        assert is_self_referential_query("what am i like") is True
        assert is_self_referential_query("What am I like?") is True

    def test_summarize_what_you_know_about_me(self):
        """Should match 'summarize what you know about me' variations."""
        assert is_self_referential_query("summarize what you know about me") is True
        assert is_self_referential_query("Summarize what you know about me?") is True

    def test_non_self_referential_queries(self):
        """Should not match queries about other people."""
        assert is_self_referential_query("who is John") is False
        assert is_self_referential_query("tell me about John") is False
        assert is_self_referential_query("what do you know about John") is False
        assert is_self_referential_query("who am I talking to") is False
        assert is_self_referential_query("am I doing this right") is False

    def test_partial_matches_not_matched(self):
        """Should not match partial patterns embedded in longer queries."""
        assert is_self_referential_query("I wonder who am I to judge") is False
        assert is_self_referential_query("Can you tell me about myself and John") is False
        assert is_self_referential_query("who am I meeting with tomorrow") is False

    def test_empty_and_whitespace_only(self):
        """Should handle empty and whitespace-only inputs."""
        assert is_self_referential_query("") is False
        assert is_self_referential_query("   ") is False
        assert is_self_referential_query("\t\n") is False

    def test_case_insensitivity(self):
        """Should be case insensitive."""
        assert is_self_referential_query("WHO AM I") is True
        assert is_self_referential_query("TELL ME ABOUT MYSELF") is True
        assert is_self_referential_query("WhO aM i?") is True


class TestWhoAmI:
    """Tests for RetrievalOrchestrator.who_am_i method."""

    @pytest.fixture
    def orchestrator(self):
        """Create orchestrator instance without external dependencies."""
        return RetrievalOrchestrator()

    @pytest.mark.asyncio
    async def test_returns_query_result(self, orchestrator):
        """Should return a QueryResult instance."""
        result = await orchestrator.who_am_i(display_name="John Doe")
        assert isinstance(result, QueryResult)

    @pytest.mark.asyncio
    async def test_includes_display_name(self, orchestrator):
        """Should include display name in response."""
        result = await orchestrator.who_am_i(display_name="John Doe")
        assert "John Doe" in result.answer
        assert "John" in result.answer  # First name in greeting

    @pytest.mark.asyncio
    async def test_includes_profession(self, orchestrator):
        """Should include profession in response."""
        result = await orchestrator.who_am_i(
            display_name="John Doe",
            profession="Software Engineer"
        )
        assert "Software Engineer" in result.answer

    @pytest.mark.asyncio
    async def test_includes_location(self, orchestrator):
        """Should include location in response."""
        result = await orchestrator.who_am_i(
            display_name="John Doe",
            location="San Francisco"
        )
        assert "San Francisco" in result.answer

    @pytest.mark.asyncio
    async def test_includes_about(self, orchestrator):
        """Should include about text in response."""
        result = await orchestrator.who_am_i(
            display_name="John Doe",
            about="Tech enthusiast and coffee lover"
        )
        assert "Tech enthusiast and coffee lover" in result.answer

    @pytest.mark.asyncio
    async def test_includes_email(self, orchestrator):
        """Should include email in response."""
        result = await orchestrator.who_am_i(
            display_name="John Doe",
            email="john@example.com"
        )
        assert "john@example.com" in result.answer

    @pytest.mark.asyncio
    async def test_all_fields_combined(self, orchestrator):
        """Should combine all profile fields."""
        result = await orchestrator.who_am_i(
            display_name="John Doe",
            email="john@example.com",
            profession="Engineer",
            location="NYC",
            about="Builder"
        )
        assert "John Doe" in result.answer
        assert "john@example.com" in result.answer
        assert "Engineer" in result.answer
        assert "NYC" in result.answer
        assert "Builder" in result.answer

    @pytest.mark.asyncio
    async def test_no_profile_data(self, orchestrator):
        """Should return helpful message when no profile data."""
        result = await orchestrator.who_am_i()
        assert "don't have much information" in result.answer
        assert result.confidence == 0.5

    @pytest.mark.asyncio
    async def test_high_confidence_with_profile(self, orchestrator):
        """Should return high confidence when profile data exists."""
        result = await orchestrator.who_am_i(display_name="John Doe")
        assert result.confidence == 1.0

    @pytest.mark.asyncio
    async def test_no_citations_needed(self, orchestrator):
        """Should have empty citations (profile data is self-evident)."""
        result = await orchestrator.who_am_i(display_name="John Doe")
        assert result.citations == []

    @pytest.mark.asyncio
    async def test_no_entities_mentioned(self, orchestrator):
        """Should have empty entities_mentioned."""
        result = await orchestrator.who_am_i(display_name="John Doe")
        assert result.entities_mentioned == []

    @pytest.mark.asyncio
    async def test_greeting_with_first_name(self, orchestrator):
        """Should greet with first name from display name."""
        result = await orchestrator.who_am_i(display_name="John Michael Doe")
        assert "Hey John!" in result.answer or "Hey John " in result.answer

    @pytest.mark.asyncio
    async def test_greeting_without_name(self, orchestrator):
        """Should use generic greeting without display name."""
        result = await orchestrator.who_am_i(email="john@example.com")
        assert "Hey!" in result.answer

    @pytest.mark.asyncio
    async def test_none_values_handled(self, orchestrator):
        """Should handle explicit None values."""
        result = await orchestrator.who_am_i(
            display_name=None,
            email=None,
            profession=None,
            location=None,
            about=None,
        )
        assert "don't have much information" in result.answer

    @pytest.mark.asyncio
    async def test_empty_string_values_handled(self, orchestrator):
        """Should treat empty strings as no data."""
        result = await orchestrator.who_am_i(
            display_name="",
            email="",
            profession="",
            location="",
            about="",
        )
        assert "don't have much information" in result.answer
        assert result.confidence == 0.5
