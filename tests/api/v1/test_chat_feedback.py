"""Tests for chat message feedback endpoints.

Tests marked with # Requires database require the test database:
    docker compose -f docker-compose.test.yml up -d
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.user import User
from backend.db.repositories.conversation import ConversationRepository
from backend.db.repositories.message import MessageRepository
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.main import app


async def mock_db_session():
    """Yield a mock DB session for tests that only validate request schemas."""
    yield AsyncMock()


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


async def create_conversation_with_messages(
    db_session: AsyncSession,
    user_id: UUID,
) -> tuple:
    """Create a conversation with a user message and an assistant message.

    Returns:
        Tuple of (conversation, user_message, assistant_message)
    """
    conv_repo = ConversationRepository(db_session)
    msg_repo = MessageRepository(db_session)
    conv = await conv_repo.create_conversation(user_id=user_id, title="Test Conversation")
    user_msg = await msg_repo.create_user_message(conv.id, "Hello")
    asst_msg = await msg_repo.create_assistant_message(conv.id, "Hi there")
    await db_session.commit()
    return conv, user_msg, asst_msg


class TestSubmitFeedback:
    """Tests for POST /api/v1/chat/messages/{message_id}/feedback endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    # Requires database
    @pytest.mark.asyncio
    async def test_submit_feedback_up(self, authenticated_client, db_session, test_user):
        """Test submitting thumbs-up feedback on an assistant message."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        response = authenticated_client.post(
            f"/api/v1/chat/messages/{asst_msg.id}/feedback",
            json={"rating": "up"},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["rating"] == "up"
        assert data["message_id"] == str(asst_msg.id)
        assert data["comment"] is None

    # Requires database
    @pytest.mark.asyncio
    async def test_submit_feedback_down_with_comment(
        self, authenticated_client, db_session, test_user
    ):
        """Test submitting thumbs-down feedback with a comment."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        response = authenticated_client.post(
            f"/api/v1/chat/messages/{asst_msg.id}/feedback",
            json={"rating": "down", "comment": "Not helpful"},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["rating"] == "down"
        assert data["comment"] == "Not helpful"

    # Requires database
    @pytest.mark.asyncio
    async def test_update_feedback(self, authenticated_client, db_session, test_user):
        """Test updating feedback from up to down (upsert behavior)."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        # Submit initial feedback
        authenticated_client.post(
            f"/api/v1/chat/messages/{asst_msg.id}/feedback",
            json={"rating": "up"},
            headers={"Authorization": "Bearer test-token"},
        )
        # Update to down
        response = authenticated_client.post(
            f"/api/v1/chat/messages/{asst_msg.id}/feedback",
            json={"rating": "down", "comment": "Changed my mind"},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["rating"] == "down"
        assert data["comment"] == "Changed my mind"

    # Requires database
    @pytest.mark.asyncio
    async def test_feedback_on_user_message_rejected(
        self, authenticated_client, db_session, test_user
    ):
        """Test that feedback on a user message returns 400."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        response = authenticated_client.post(
            f"/api/v1/chat/messages/{user_msg.id}/feedback",
            json={"rating": "up"},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 400
        assert "assistant" in response.json()["message"].lower()

    def test_feedback_unauthorized(self, client):
        """Test that feedback without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            message_id = uuid4()
            response = client.post(
                f"/api/v1/chat/messages/{message_id}/feedback",
                json={"rating": "up"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # Requires database
    def test_feedback_message_not_found(self, authenticated_client):
        """Test feedback on a non-existent message returns 404."""
        message_id = uuid4()
        response = authenticated_client.post(
            f"/api/v1/chat/messages/{message_id}/feedback",
            json={"rating": "up"},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 404

    def test_feedback_invalid_rating(self, client, mock_user):
        """Test that an invalid rating value returns 422."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db_session] = mock_db_session
        try:
            message_id = uuid4()
            response = client.post(
                f"/api/v1/chat/messages/{message_id}/feedback",
                json={"rating": "invalid"},
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()


class TestRemoveFeedback:
    """Tests for DELETE /api/v1/chat/messages/{message_id}/feedback endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    # Requires database
    @pytest.mark.asyncio
    async def test_remove_feedback(self, authenticated_client, db_session, test_user):
        """Test removing previously submitted feedback."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        # Submit feedback first
        authenticated_client.post(
            f"/api/v1/chat/messages/{asst_msg.id}/feedback",
            json={"rating": "up"},
            headers={"Authorization": "Bearer test-token"},
        )
        # Remove it
        response = authenticated_client.delete(
            f"/api/v1/chat/messages/{asst_msg.id}/feedback",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    # Requires database
    @pytest.mark.asyncio
    async def test_remove_feedback_not_found(
        self, authenticated_client, db_session, test_user
    ):
        """Test removing feedback that was never submitted returns 404."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        response = authenticated_client.delete(
            f"/api/v1/chat/messages/{asst_msg.id}/feedback",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 404

    def test_remove_feedback_unauthorized(self, client):
        """Test removing feedback without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            message_id = uuid4()
            response = client.delete(
                f"/api/v1/chat/messages/{message_id}/feedback",
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()
