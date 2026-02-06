"""Tests for chat API endpoints.

Tests marked with # Requires database require the test database:
    docker compose -f docker-compose.test.yml up -d
"""

from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.main import app
from backend.query.retriever import Citation, QueryResult


def create_mock_user() -> User:
    """Create a mock user for testing."""
    return User(
        id=uuid4(),
        email="test@example.com",
        display_name="Test User",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


def create_auth_error():
    """Create an authentication error for unauthorized tests."""
    raise HTTPException(status_code=401, detail="Not authenticated")


class TestSendMessageEndpoint:
    """Tests for POST /api/v1/chat/stream endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_send_message_unauthorized(self, client):
        """Test sending message without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                "/api/v1/chat/stream",
                json={"message": "Who is John?"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_send_message_empty_message(self, client, mock_user):
        """Test sending an empty message."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/chat/stream",
                json={"message": ""},
                headers={"Authorization": "Bearer test-token"},
            )
            # FastAPI validation should reject empty message
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_send_message_message_too_long(self, client, mock_user):
        """Test sending a message that exceeds max length."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            long_message = "x" * 10001  # Exceeds 10000 char limit
            response = client.post(
                "/api/v1/chat/stream",
                json={"message": long_message},
                headers={"Authorization": "Bearer test-token"},
            )
            # FastAPI validation should reject
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_send_message_invalid_conversation_id(self, client, mock_user):
        """Test sending message with invalid conversation ID format."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/chat/stream",
                json={"message": "Hello", "conversation_id": "not-a-uuid"},
                headers={"Authorization": "Bearer test-token"},
            )
            # FastAPI validation should reject invalid UUID
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()


class TestStreamMessageEndpoint:
    """Tests for POST /api/v1/chat/stream endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_stream_message_unauthorized(self, client):
        """Test streaming message without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                "/api/v1/chat/stream",
                json={"message": "Tell me about John"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_stream_message_empty_message(self, client, mock_user):
        """Test streaming with an empty message."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/chat/stream",
                json={"message": ""},
                headers={"Authorization": "Bearer test-token"},
            )
            # FastAPI validation should reject empty message
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()


class TestListConversationsEndpoint:
    """Tests for GET /api/v1/chat/conversations endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_list_conversations_unauthorized(self, client):
        """Test listing conversations without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/chat/conversations")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # Requires database
    def test_list_conversations_empty(self, authenticated_client):
        """Test listing conversations returns empty list for new user."""
        response = authenticated_client.get(
            "/api/v1/chat/conversations",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "pagination" in data
        assert data["pagination"]["total"] == 0
        assert data["items"] == []

    def test_list_conversations_invalid_page(self, client, mock_user):
        """Test listing with invalid page number."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/chat/conversations",
                params={"page": 0},  # Invalid: page must be >= 1
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_list_conversations_invalid_page_size(self, client, mock_user):
        """Test listing with invalid page size."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/chat/conversations",
                params={"page_size": 200},  # Exceeds max of 100
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()


class TestGetConversationEndpoint:
    """Tests for GET /api/v1/chat/conversations/{conversation_id} endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def conversation_id(self) -> UUID:
        """Create a test conversation ID."""
        return uuid4()

    def test_get_conversation_unauthorized(self, client, conversation_id):
        """Test getting conversation without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get(f"/api/v1/chat/conversations/{conversation_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_conversation_invalid_uuid(self, client, mock_user):
        """Test getting conversation with invalid UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/chat/conversations/not-a-uuid",
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    # Requires database
    def test_get_conversation_not_found(self, authenticated_client):
        """Test getting non-existent conversation returns 404."""
        conversation_id = uuid4()
        response = authenticated_client.get(
            f"/api/v1/chat/conversations/{conversation_id}",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 404


class TestDeleteConversationEndpoint:
    """Tests for DELETE /api/v1/chat/conversations/{conversation_id} endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def conversation_id(self) -> UUID:
        """Create a test conversation ID."""
        return uuid4()

    def test_delete_conversation_unauthorized(self, client, conversation_id):
        """Test deleting conversation without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.delete(f"/api/v1/chat/conversations/{conversation_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_delete_conversation_invalid_uuid(self, client, mock_user):
        """Test deleting conversation with invalid UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.delete(
                "/api/v1/chat/conversations/not-a-uuid",
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    # Requires database
    def test_delete_conversation_not_found(self, authenticated_client):
        """Test deleting non-existent conversation returns 404."""
        conversation_id = uuid4()
        response = authenticated_client.delete(
            f"/api/v1/chat/conversations/{conversation_id}",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 404


class TestChatSchemas:
    """Tests for chat response schemas."""

    def test_chat_request_schema(self):
        """Test ChatRequest schema validation."""
        from backend.api.v1.schemas.chat import ChatRequest

        # Valid request
        request = ChatRequest(message="Hello, world!")
        assert request.message == "Hello, world!"
        assert request.conversation_id is None
        assert request.include_evidence is True

        # Request with conversation_id
        conv_id = uuid4()
        request = ChatRequest(message="Hello", conversation_id=conv_id)
        assert request.conversation_id == conv_id

        # Request with include_evidence=False
        request = ChatRequest(message="Hello", include_evidence=False)
        assert request.include_evidence is False

    def test_chat_response_schema(self):
        """Test ChatResponse schema structure."""
        from backend.api.v1.schemas.chat import ChatResponse

        assert ChatResponse is not None

    def test_stream_chunk_schema(self):
        """Test StreamChunk schema structure."""
        from backend.api.v1.schemas.chat import StreamChunk

        # Regular token chunk
        chunk = StreamChunk(token="Hello", done=False)
        assert chunk.token == "Hello"
        assert chunk.done is False
        assert chunk.entities is None
        assert chunk.confidence is None

        # Final chunk with metadata
        chunk = StreamChunk(
            token="",
            done=True,
            entities=[{"name": "John", "type": "person"}],
            confidence=0.85,
        )
        assert chunk.done is True
        assert len(chunk.entities) == 1
        assert chunk.confidence == 0.85

    def test_conversation_response_schema(self):
        """Test ConversationResponse schema structure."""
        from backend.api.v1.schemas.chat import ConversationResponse

        assert ConversationResponse is not None

    def test_message_response_schema(self):
        """Test MessageResponse schema structure."""
        from backend.api.v1.schemas.chat import MessageResponse

        assert MessageResponse is not None

    def test_evidence_item_schema(self):
        """Test EvidenceItem schema structure."""
        from backend.api.v1.schemas.chat import EvidenceItem

        evidence = EvidenceItem(
            id=uuid4(),
            claim="John works at Acme Corp",
            source_type="email",
            source_date=datetime.now(timezone.utc),
            source_snippet="From: john@acme.com",
            confidence=0.9,
            extraction_method="direct",
        )
        assert evidence.claim == "John works at Acme Corp"
        assert evidence.confidence == 0.9


class TestChatQueryRouting:
    """Tests for special query routing in chat endpoint."""

    def test_who_is_pattern_detection(self):
        """Test detection of 'Who is X?' pattern."""
        message = "Who is Sarah Chen?"
        message_lower = message.lower().strip()
        assert message_lower.startswith("who is")

        # Extract person name
        person_name = message[6:].strip().rstrip("?")
        assert person_name == "Sarah Chen"

    def test_how_do_i_know_pattern_detection(self):
        """Test detection of 'How do I know X?' pattern."""
        message = "How do I know John Smith?"
        message_lower = message.lower().strip()
        assert message_lower.startswith("how do i know")

        # Extract person name
        person_name = message[13:].strip().rstrip("?")
        assert person_name == "John Smith"

    def test_general_query_detection(self):
        """Test that general queries don't match special patterns."""
        message = "What did I discuss with John last week?"
        message_lower = message.lower().strip()
        assert not message_lower.startswith("who is")
        assert not message_lower.startswith("how do i know")


class TestRetrievalOrchestratorUnit:
    """Unit tests for RetrievalOrchestrator."""

    def test_query_result_dataclass(self):
        """Test QueryResult dataclass structure."""
        result = QueryResult(
            answer="Test answer",
            citations=[
                Citation(
                    source_type="email",
                    source_id="123",
                    excerpt="test excerpt",
                    confidence=0.8,
                )
            ],
            entities_mentioned=["entity1"],
            confidence=0.85,
        )
        assert result.answer == "Test answer"
        assert len(result.citations) == 1
        assert result.citations[0].source_type == "email"
        assert result.confidence == 0.85

    def test_citation_dataclass(self):
        """Test Citation dataclass structure."""
        citation = Citation(
            source_type="calendar",
            source_id="event-123",
            excerpt="Meeting notes",
            confidence=0.9,
        )
        assert citation.source_type == "calendar"
        assert citation.source_id == "event-123"
        assert citation.excerpt == "Meeting notes"
        assert citation.confidence == 0.9

    def test_query_result_defaults(self):
        """Test QueryResult default values."""
        result = QueryResult(answer="Test")
        assert result.citations == []
        assert result.entities_mentioned == []
        assert result.confidence == 0.0
