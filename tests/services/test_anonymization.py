"""Tests for the anonymization service.

Tests cover:
- Email anonymization with regex
- Phone number anonymization with regex
- Name anonymization with known entities
- LLM-based NER for new names
- Token mapping consistency
- De-anonymization of responses
- End-to-end flow
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.anonymization import (
    AnonymizationService,
    TokenMapping,
    EMAIL_PATTERN,
    PHONE_PATTERNS,
    get_anonymization_service,
)


# ==============================================================================
# TokenMapping Tests
# ==============================================================================


class TestTokenMapping:
    """Tests for TokenMapping dataclass."""

    def test_add_person_creates_sequential_tokens(self):
        """Test that person tokens are created sequentially."""
        mapping = TokenMapping()

        token1 = mapping.add_person("Sarah Johnson")
        token2 = mapping.add_person("John Smith")

        assert token1 == "[PERSON_1]"
        assert token2 == "[PERSON_2]"

    def test_add_person_returns_existing_token_for_same_name(self):
        """Test that the same name returns the same token."""
        mapping = TokenMapping()

        token1 = mapping.add_person("Sarah Johnson")
        token2 = mapping.add_person("sarah johnson")  # Different case

        assert token1 == token2 == "[PERSON_1]"

    def test_add_email_creates_sequential_tokens(self):
        """Test that email tokens are created sequentially."""
        mapping = TokenMapping()

        token1 = mapping.add_email("sarah@example.com")
        token2 = mapping.add_email("john@example.com")

        assert token1 == "[EMAIL_1]"
        assert token2 == "[EMAIL_2]"

    def test_add_email_returns_existing_token_for_same_email(self):
        """Test that the same email returns the same token."""
        mapping = TokenMapping()

        token1 = mapping.add_email("sarah@example.com")
        token2 = mapping.add_email("SARAH@EXAMPLE.COM")  # Different case

        assert token1 == token2 == "[EMAIL_1]"

    def test_add_phone_creates_sequential_tokens(self):
        """Test that phone tokens are created sequentially."""
        mapping = TokenMapping()

        token1 = mapping.add_phone("123-456-7890")
        token2 = mapping.add_phone("987-654-3210")

        assert token1 == "[PHONE_1]"
        assert token2 == "[PHONE_2]"

    def test_add_phone_returns_existing_token_for_same_number(self):
        """Test that the same phone number returns the same token."""
        mapping = TokenMapping()

        # Different formats, same number
        token1 = mapping.add_phone("123-456-7890")
        token2 = mapping.add_phone("(123) 456-7890")
        token3 = mapping.add_phone("1234567890")

        assert token1 == token2 == token3 == "[PHONE_1]"

    def test_get_all_tokens_combines_all_mappings(self):
        """Test that get_all_tokens returns all token mappings."""
        mapping = TokenMapping()

        mapping.add_person("Sarah")
        mapping.add_email("sarah@example.com")
        mapping.add_phone("123-456-7890")

        all_tokens = mapping.get_all_tokens()

        assert "[PERSON_1]" in all_tokens
        assert "[EMAIL_1]" in all_tokens
        assert "[PHONE_1]" in all_tokens
        assert all_tokens["[PERSON_1]"] == "Sarah"
        assert all_tokens["[EMAIL_1]"] == "sarah@example.com"
        assert all_tokens["[PHONE_1]"] == "123-456-7890"

    def test_get_token_for_person_returns_existing(self):
        """Test getting existing token for a person."""
        mapping = TokenMapping()
        mapping.add_person("Sarah Johnson")

        token = mapping.get_token_for_person("Sarah Johnson")
        assert token == "[PERSON_1]"

        # Case insensitive
        token = mapping.get_token_for_person("sarah johnson")
        assert token == "[PERSON_1]"

    def test_get_token_for_person_returns_none_for_unknown(self):
        """Test getting token for unknown person returns None."""
        mapping = TokenMapping()

        token = mapping.get_token_for_person("Unknown Person")
        assert token is None


# ==============================================================================
# Regex Pattern Tests
# ==============================================================================


class TestEmailPattern:
    """Tests for email regex pattern."""

    @pytest.mark.parametrize("email", [
        "test@example.com",
        "user.name@domain.org",
        "user+tag@example.co.uk",
        "name123@test-domain.io",
        "UPPERCASE@DOMAIN.COM",
    ])
    def test_email_pattern_matches_valid_emails(self, email):
        """Test that email pattern matches valid email addresses."""
        match = EMAIL_PATTERN.search(email)
        assert match is not None
        assert match.group(0) == email

    def test_email_pattern_finds_email_in_text(self):
        """Test that email pattern finds emails in text."""
        text = "Contact me at sarah@example.com for details."
        match = EMAIL_PATTERN.search(text)
        assert match is not None
        assert match.group(0) == "sarah@example.com"

    def test_email_pattern_finds_multiple_emails(self):
        """Test that email pattern finds multiple emails in text."""
        text = "Email sarah@a.com or john@b.com"
        matches = EMAIL_PATTERN.findall(text)
        assert len(matches) == 2
        assert "sarah@a.com" in matches
        assert "john@b.com" in matches


class TestPhonePatterns:
    """Tests for phone number regex patterns."""

    @pytest.mark.parametrize("phone", [
        "123-456-7890",
        "123.456.7890",
        "123 456 7890",
        "(123) 456-7890",
        "(123)456-7890",
        "+1-123-456-7890",
        "1234567890",
    ])
    def test_phone_patterns_match_valid_formats(self, phone):
        """Test that phone patterns match valid US phone formats."""
        matched = False
        for pattern in PHONE_PATTERNS:
            if pattern.search(phone):
                matched = True
                break
        assert matched, f"No pattern matched phone: {phone}"

    def test_phone_pattern_finds_phone_in_text(self):
        """Test that phone pattern finds phones in text."""
        text = "Call me at 555-123-4567 anytime."
        matched = False
        for pattern in PHONE_PATTERNS:
            if pattern.search(text):
                matched = True
                break
        assert matched


# ==============================================================================
# AnonymizationService Tests
# ==============================================================================


class TestAnonymizationServiceBasic:
    """Basic tests for AnonymizationService without dependencies."""

    @pytest.fixture
    def service(self):
        """Create an anonymization service without graph/llm."""
        return AnonymizationService(graph=None, llm=None)

    @pytest.mark.asyncio
    async def test_anonymize_email_in_text(self, service):
        """Test that emails are anonymized in text."""
        text = "Contact sarah@example.com for info."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=True,
        )

        assert "sarah@example.com" not in anon_text
        assert "[EMAIL_1]" in anon_text
        assert mapping.email_tokens["[EMAIL_1]"] == "sarah@example.com"

    @pytest.mark.asyncio
    async def test_anonymize_phone_in_text(self, service):
        """Test that phone numbers are anonymized in text."""
        text = "Call me at 555-123-4567."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=True,
        )

        assert "555-123-4567" not in anon_text
        assert "[PHONE_1]" in anon_text
        assert mapping.phone_tokens["[PHONE_1]"] == "555-123-4567"

    @pytest.mark.asyncio
    async def test_anonymize_multiple_pii_types(self, service):
        """Test that multiple PII types are anonymized."""
        text = "Email sarah@example.com or call 555-123-4567."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=True,
        )

        assert "sarah@example.com" not in anon_text
        assert "555-123-4567" not in anon_text
        assert "[EMAIL_1]" in anon_text
        assert "[PHONE_1]" in anon_text

    @pytest.mark.asyncio
    async def test_anonymize_consistent_tokens_for_same_value(self, service):
        """Test that same value gets same token."""
        text = "Email sarah@example.com, then sarah@example.com again."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=True,
        )

        # Should only have one email token
        assert len(mapping.email_tokens) == 1
        # Both occurrences should be replaced with same token
        assert anon_text.count("[EMAIL_1]") == 2

    @pytest.mark.asyncio
    async def test_anonymize_preserves_non_pii_text(self, service):
        """Test that non-PII text is preserved."""
        text = "Hello, this is a test message."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=True,
        )

        assert anon_text == text
        assert len(mapping.get_all_tokens()) == 0


class TestAnonymizationServiceDeanonymize:
    """Tests for de-anonymization functionality."""

    @pytest.fixture
    def service(self):
        """Create an anonymization service without graph/llm."""
        return AnonymizationService(graph=None, llm=None)

    def test_deanonymize_restores_single_token(self, service):
        """Test that single token is restored."""
        mapping = TokenMapping()
        mapping.add_email("sarah@example.com")

        text = "Contact [EMAIL_1] for help."
        result = service.deanonymize(text, mapping)

        assert result == "Contact sarah@example.com for help."

    def test_deanonymize_restores_multiple_tokens(self, service):
        """Test that multiple tokens are restored."""
        mapping = TokenMapping()
        mapping.add_person("Sarah")
        mapping.add_email("sarah@example.com")
        mapping.add_phone("555-123-4567")

        text = "[PERSON_1] can be reached at [EMAIL_1] or [PHONE_1]."
        result = service.deanonymize(text, mapping)

        assert result == "Sarah can be reached at sarah@example.com or 555-123-4567."

    def test_deanonymize_handles_multiple_occurrences(self, service):
        """Test that multiple occurrences of same token are restored."""
        mapping = TokenMapping()
        mapping.add_person("Sarah")

        text = "[PERSON_1] said [PERSON_1] would help."
        result = service.deanonymize(text, mapping)

        assert result == "Sarah said Sarah would help."

    def test_deanonymize_handles_empty_mapping(self, service):
        """Test that empty mapping returns text unchanged."""
        mapping = TokenMapping()

        text = "Hello, this is a test."
        result = service.deanonymize(text, mapping)

        assert result == text


class TestAnonymizationServiceWithKnownNames:
    """Tests for anonymization with known entity names."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock graph service."""
        graph = MagicMock()
        graph.is_connected = True
        # Use 'query' method, not 'execute_query'
        graph.query = AsyncMock(return_value=[
            {"name": "Sarah Johnson"},
            {"name": "John Smith"},
        ])
        return graph

    @pytest.fixture
    def service(self, mock_graph):
        """Create service with mock graph."""
        return AnonymizationService(graph=mock_graph, llm=None)

    @pytest.mark.asyncio
    async def test_anonymize_known_entity_names(self, service, mock_graph):
        """Test that known entity names are anonymized."""
        text = "I had lunch with Sarah Johnson yesterday."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=True,
        )

        assert "Sarah Johnson" not in anon_text
        assert "[PERSON_1]" in anon_text
        assert mapping.person_tokens["[PERSON_1]"] == "Sarah Johnson"

    @pytest.mark.asyncio
    async def test_anonymize_known_names_case_insensitive(self, service, mock_graph):
        """Test that name matching is case insensitive."""
        text = "I met SARAH JOHNSON today."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=True,
        )

        assert "SARAH JOHNSON" not in anon_text
        assert "[PERSON_1]" in anon_text


class TestAnonymizationServiceWithLLMNER:
    """Tests for LLM-based NER."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM provider."""
        llm = MagicMock()
        llm.generate = AsyncMock(return_value='["Emily Wilson", "David Chen"]')
        return llm

    @pytest.fixture
    def service(self, mock_llm):
        """Create service with mock LLM."""
        return AnonymizationService(graph=None, llm=mock_llm)

    @pytest.mark.asyncio
    async def test_anonymize_with_llm_ner_extracts_names(self, service, mock_llm):
        """Test that LLM NER extracts and anonymizes names."""
        text = "Emily Wilson met David Chen at the conference."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=False,
        )

        # LLM should have been called
        mock_llm.generate.assert_called_once()

        # Names should be anonymized
        assert "Emily Wilson" not in anon_text
        assert "David Chen" not in anon_text
        assert len(mapping.person_tokens) == 2

    @pytest.mark.asyncio
    async def test_anonymize_skips_llm_ner_when_requested(self, service, mock_llm):
        """Test that LLM NER is skipped when skip_llm_ner=True."""
        text = "Emily Wilson met David Chen."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=True,
        )

        # LLM should not have been called
        mock_llm.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_anonymize_handles_llm_failure_gracefully(self, service, mock_llm):
        """Test that LLM failure is handled gracefully."""
        mock_llm.generate = AsyncMock(side_effect=Exception("API Error"))

        text = "Hello there."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=False,
        )

        # Should not raise, just return text without NER names
        assert anon_text == text

    @pytest.mark.asyncio
    async def test_anonymize_handles_malformed_llm_response(self, service, mock_llm):
        """Test that malformed LLM response is handled gracefully."""
        mock_llm.generate = AsyncMock(return_value="Not valid JSON")

        text = "Hello there."
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=text,
            skip_llm_ner=False,
        )

        # Should not raise, just return text without NER names
        assert anon_text == text


class TestAnonymizationServiceEndToEnd:
    """End-to-end tests for the anonymization flow."""

    @pytest.fixture
    def mock_graph(self):
        """Create a mock graph service."""
        graph = MagicMock()
        graph.is_connected = True
        # Use 'query' method, not 'execute_query'
        graph.query = AsyncMock(return_value=[{"name": "Sarah"}])
        return graph

    @pytest.fixture
    def service(self, mock_graph):
        """Create service with mock graph."""
        return AnonymizationService(graph=mock_graph, llm=None)

    @pytest.mark.asyncio
    async def test_full_anonymize_deanonymize_cycle(self, service):
        """Test complete anonymization and de-anonymization cycle."""
        original_text = "Sarah's email is sarah@example.com and phone is 555-123-4567."

        # Anonymize
        anon_text, mapping = await service.anonymize(
            user_id="user-123",
            text=original_text,
            skip_llm_ner=True,
        )

        # Verify anonymized text doesn't contain PII
        assert "Sarah" not in anon_text
        assert "sarah@example.com" not in anon_text
        assert "555-123-4567" not in anon_text

        # Verify tokens are present
        assert "[PERSON_1]" in anon_text
        assert "[EMAIL_1]" in anon_text
        assert "[PHONE_1]" in anon_text

        # De-anonymize
        restored_text = service.deanonymize(anon_text, mapping)

        # Verify original text is restored
        assert restored_text == original_text

    @pytest.mark.asyncio
    async def test_llm_response_deanonymization(self, service):
        """Test de-anonymizing an LLM response that uses tokens."""
        # First, anonymize to get the mapping
        original_query = "Tell me about Sarah and her email sarah@example.com"
        _, mapping = await service.anonymize(
            user_id="user-123",
            text=original_query,
            skip_llm_ner=True,
        )

        # Simulate LLM response using tokens
        llm_response = "[PERSON_1] is a friend of yours. You can reach them at [EMAIL_1]."

        # De-anonymize
        user_response = service.deanonymize(llm_response, mapping)

        assert user_response == "Sarah is a friend of yours. You can reach them at sarah@example.com."


# ==============================================================================
# Factory Function Tests
# ==============================================================================


class TestGetAnonymizationService:
    """Tests for the factory function."""

    def test_creates_service_without_dependencies(self):
        """Test creating service without dependencies."""
        service = get_anonymization_service()
        assert isinstance(service, AnonymizationService)

    def test_creates_service_with_graph(self):
        """Test creating service with graph."""
        graph = MagicMock()
        service = get_anonymization_service(graph=graph)
        assert service._graph is graph

    def test_creates_service_with_llm(self):
        """Test creating service with LLM."""
        llm = MagicMock()
        service = get_anonymization_service(llm=llm)
        assert service._llm is llm
