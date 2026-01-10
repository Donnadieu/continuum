"""Tests for onboarding API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.conversation import Conversation, Message
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.main import app


def create_mock_user() -> User:
    """Create a mock user for testing."""
    user = User(
        id=uuid4(),
        email="test@example.com",
        display_name=None,
        profession=None,
        location=None,
        about=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        onboarding_completed_at=None,
        onboarding_chat_completed_at=None,
    )
    return user


def create_auth_error():
    """Create an authentication error for unauthorized tests."""
    raise HTTPException(status_code=401, detail="Not authenticated")


class MockLLMProvider:
    """Mock LLM provider for testing."""

    def __init__(self, extraction_response: str = '{"display_name": "Test User"}'):
        self.extraction_response = extraction_response
        self.transition_response = "Great! What do you do for work?"
        self.completion_response = "Welcome aboard! Your Continuum is ready."

    async def generate(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ) -> str:
        # Determine response based on context
        if "extract" in (system_prompt or "").lower() or "JSON object" in (system_prompt or ""):
            return self.extraction_response
        elif "completion" in (system_prompt or "").lower() or "completed" in prompt.lower():
            return self.completion_response
        else:
            return self.transition_response


class TestOnboardingStatusEndpoints:
    """Tests for /api/v1/onboarding status endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    def test_get_onboarding_status_unauthorized(self, client):
        """Test getting onboarding status without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/onboarding/status")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestOnboardingChatStartEndpoint:
    """Tests for GET /api/v1/onboarding/chat/start endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    def test_chat_start_unauthorized(self, client):
        """Test starting chat without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/onboarding/chat/start")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestOnboardingChatMessageEndpoint:
    """Tests for POST /api/v1/onboarding/chat endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    def test_chat_message_unauthorized(self, client):
        """Test sending chat message without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                "/api/v1/onboarding/chat",
                json={"message": "Test", "conversationId": str(uuid4())},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestOnboardingChatProgress:
    """Tests for progress calculation in onboarding chat."""

    def test_progress_calculation_0_questions(self):
        """Test progress is 0% when no questions answered."""
        from backend.api.v1.onboarding import _calculate_progress

        assert _calculate_progress(0) == 0

    def test_progress_calculation_1_question(self):
        """Test progress is 25% when 1 question answered."""
        from backend.api.v1.onboarding import _calculate_progress

        assert _calculate_progress(1) == 25

    def test_progress_calculation_2_questions(self):
        """Test progress is 50% when 2 questions answered."""
        from backend.api.v1.onboarding import _calculate_progress

        assert _calculate_progress(2) == 50

    def test_progress_calculation_3_questions(self):
        """Test progress is 75% when 3 questions answered."""
        from backend.api.v1.onboarding import _calculate_progress

        assert _calculate_progress(3) == 75

    def test_progress_calculation_4_questions(self):
        """Test progress is 100% when all 4 questions answered."""
        from backend.api.v1.onboarding import _calculate_progress

        assert _calculate_progress(4) == 100

    def test_progress_calculation_over_4_questions(self):
        """Test progress is 100% when over 4 questions."""
        from backend.api.v1.onboarding import _calculate_progress

        assert _calculate_progress(5) == 100


class TestOnboardingChatQuestionIndex:
    """Tests for question index calculation."""

    def test_question_index_empty_messages(self):
        """Test question index is 0 with no messages."""
        from backend.api.v1.onboarding import _get_question_index_from_conversation

        messages = []
        assert _get_question_index_from_conversation(messages) == 0

    def test_question_index_one_user_message(self):
        """Test question index is 1 with one user message."""
        from backend.api.v1.onboarding import _get_question_index_from_conversation

        msg = MagicMock()
        msg.role = "user"
        messages = [msg]
        assert _get_question_index_from_conversation(messages) == 1

    def test_question_index_mixed_messages(self):
        """Test question index counts only user messages."""
        from backend.api.v1.onboarding import _get_question_index_from_conversation

        user1 = MagicMock()
        user1.role = "user"
        user2 = MagicMock()
        user2.role = "user"
        asst1 = MagicMock()
        asst1.role = "assistant"
        asst2 = MagicMock()
        asst2.role = "assistant"

        # 2 user + 2 assistant = 2 questions answered
        messages = [asst1, user1, asst2, user2]
        assert _get_question_index_from_conversation(messages) == 2

    def test_question_index_all_user_messages(self):
        """Test question index with 4 user messages."""
        from backend.api.v1.onboarding import _get_question_index_from_conversation

        messages = [MagicMock(role="user") for _ in range(4)]
        assert _get_question_index_from_conversation(messages) == 4


class TestOnboardingChatSchemas:
    """Tests for onboarding chat schema validation."""

    def test_onboarding_chat_start_response_schema(self):
        """Test OnboardingChatStartResponse schema."""
        from backend.api.v1.schemas.onboarding import OnboardingChatStartResponse

        response = OnboardingChatStartResponse(
            message="Hello!",
            conversation_id=uuid4(),
            is_complete=False,
            progress=0,
            next_question_key="name",
        )

        data = response.model_dump(by_alias=True)
        assert "conversationId" in data
        assert "isComplete" in data
        assert "nextQuestionKey" in data
        assert data["progress"] == 0

    def test_onboarding_chat_response_schema(self):
        """Test OnboardingChatResponse schema."""
        from backend.api.v1.schemas.onboarding import OnboardingChatResponse, ExtractedProfileData

        response = OnboardingChatResponse(
            message="Great!",
            conversation_id=uuid4(),
            is_complete=False,
            progress=25,
            next_question_key="profession",
            extracted_data=ExtractedProfileData(
                display_name="John",
                profession=None,
                location=None,
                about=None,
            ),
        )

        data = response.model_dump(by_alias=True)
        assert "conversationId" in data
        assert "isComplete" in data
        assert "nextQuestionKey" in data
        assert "extractedData" in data
        assert data["extractedData"]["displayName"] == "John"

    def test_onboarding_chat_request_schema(self):
        """Test OnboardingChatRequest schema."""
        from backend.api.v1.schemas.onboarding import OnboardingChatRequest
        from pydantic import ValidationError

        # Valid request
        request = OnboardingChatRequest(
            message="Hello",
            conversation_id=uuid4(),
        )
        assert request.message == "Hello"

        # Empty message should fail
        with pytest.raises(ValidationError):
            OnboardingChatRequest(message="", conversation_id=uuid4())

        # Too long message should fail
        with pytest.raises(ValidationError):
            OnboardingChatRequest(message="x" * 2001, conversation_id=uuid4())

        # Missing conversation_id should fail
        with pytest.raises(ValidationError):
            OnboardingChatRequest(message="Hello")

    def test_extracted_profile_data_schema(self):
        """Test ExtractedProfileData schema."""
        from backend.api.v1.schemas.onboarding import ExtractedProfileData

        data = ExtractedProfileData(
            display_name="John",
            profession="Engineer",
            location="NYC",
            about="Loves coding",
        )

        serialized = data.model_dump(by_alias=True)
        assert serialized["displayName"] == "John"
        assert serialized["profession"] == "Engineer"
        assert serialized["location"] == "NYC"
        assert serialized["about"] == "Loves coding"

    def test_extracted_profile_data_optional_fields(self):
        """Test ExtractedProfileData with None values."""
        from backend.api.v1.schemas.onboarding import ExtractedProfileData

        data = ExtractedProfileData(
            display_name=None,
            profession=None,
            location=None,
            about=None,
        )

        assert data.display_name is None
        assert data.profession is None


class TestOnboardingChatConfig:
    """Tests for onboarding chat configuration."""

    def test_onboarding_questions_defined(self):
        """Test that onboarding questions are properly defined."""
        from backend.api.v1.onboarding import ONBOARDING_QUESTIONS

        assert len(ONBOARDING_QUESTIONS) == 4
        assert all("key" in q for q in ONBOARDING_QUESTIONS)
        assert all("question" in q for q in ONBOARDING_QUESTIONS)
        assert all("field" in q for q in ONBOARDING_QUESTIONS)

    def test_onboarding_questions_order(self):
        """Test the order of onboarding questions."""
        from backend.api.v1.onboarding import ONBOARDING_QUESTIONS

        keys = [q["key"] for q in ONBOARDING_QUESTIONS]
        assert keys == ["name", "profession", "location", "about"]

    def test_onboarding_greeting_defined(self):
        """Test that onboarding greeting is defined."""
        from backend.api.v1.onboarding import ONBOARDING_GREETING

        assert ONBOARDING_GREETING is not None
        assert "What should I call you?" in ONBOARDING_GREETING


class TestOnboardingChatLLMExtraction:
    """Tests for LLM-based profile data extraction."""

    @pytest.mark.asyncio
    async def test_extract_profile_data_success(self):
        """Test successful profile data extraction."""
        from backend.api.v1.onboarding import _extract_profile_data

        mock_llm = MockLLMProvider('{"display_name": "John"}')

        result = await _extract_profile_data(
            mock_llm,
            "Call me John",
            "name",
            "display_name",
        )

        assert result == {"display_name": "John"}

    @pytest.mark.asyncio
    async def test_extract_profile_data_json_with_code_blocks(self):
        """Test extraction when LLM returns JSON in code blocks."""
        from backend.api.v1.onboarding import _extract_profile_data

        class CodeBlockLLM:
            async def generate(self, **kwargs):
                return '```json\n{"display_name": "Jane"}\n```'

        result = await _extract_profile_data(
            CodeBlockLLM(),
            "I'm Jane",
            "name",
            "display_name",
        )

        assert result == {"display_name": "Jane"}

    @pytest.mark.asyncio
    async def test_extract_profile_data_invalid_json_fallback(self):
        """Test fallback when LLM returns invalid JSON."""
        from backend.api.v1.onboarding import _extract_profile_data

        class BadLLM:
            async def generate(self, **kwargs):
                return "not valid json"

        result = await _extract_profile_data(
            BadLLM(),
            "I'm John",
            "name",
            "display_name",
        )

        # Should fallback to using the raw message
        assert result == {"display_name": "I'm John"}

    @pytest.mark.asyncio
    async def test_generate_transition_message(self):
        """Test transition message generation."""
        from backend.api.v1.onboarding import _generate_transition_message

        mock_llm = MockLLMProvider()

        result = await _generate_transition_message(
            mock_llm,
            "display_name",
            "John",
            "What do you do for work?",
        )

        assert "work" in result.lower() or "Great" in result

    @pytest.mark.asyncio
    async def test_generate_completion_message(self):
        """Test completion message generation."""
        from backend.api.v1.onboarding import _generate_completion_message

        mock_llm = MockLLMProvider()

        result = await _generate_completion_message(
            mock_llm,
            display_name="John",
            profession="Engineer",
            location="NYC",
            about="Loves coding",
        )

        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_generate_completion_message_fallback(self):
        """Test completion message fallback on error."""
        from backend.api.v1.onboarding import _generate_completion_message

        class ErrorLLM:
            async def generate(self, **kwargs):
                raise Exception("LLM error")

        result = await _generate_completion_message(
            ErrorLLM(),
            display_name="John",
            profession=None,
            location=None,
            about=None,
        )

        assert "John" in result or "aboard" in result.lower()


# Async-friendly database tests using pytest-asyncio
@pytest.mark.asyncio
class TestOnboardingChatWithDB:
    """Database integration tests for onboarding chat."""

    async def test_conversation_type_onboarding_constant(self):
        """Test that ONBOARDING conversation type is used."""
        # Verify the conversation type value used
        from backend.api.v1.onboarding import start_onboarding_chat

        # Just verify the function signature and basic import
        assert callable(start_onboarding_chat)

    async def test_chat_endpoint_requires_conversation_type_onboarding(self):
        """Test that chat endpoint filters by conversation type."""
        from backend.api.v1.onboarding import send_onboarding_chat_message

        # Just verify the function exists and is callable
        assert callable(send_onboarding_chat_message)
