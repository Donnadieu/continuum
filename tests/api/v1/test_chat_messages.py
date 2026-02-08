"""Tests for chat message management endpoints (edit, delete).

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


class TestEditMessage:
    """Tests for PATCH /api/v1/chat/messages/{message_id} endpoint."""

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
    async def test_edit_user_message(self, authenticated_client, db_session, test_user):
        """Test editing a user message updates its content."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        response = authenticated_client.patch(
            f"/api/v1/chat/messages/{user_msg.id}",
            json={"content": "Updated message content"},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["content"] == "Updated message content"
        assert data["role"] == "user"
        assert data["id"] == str(user_msg.id)

    # Requires database
    @pytest.mark.asyncio
    async def test_edit_assistant_message_rejected(
        self, authenticated_client, db_session, test_user
    ):
        """Test that editing an assistant message returns 400."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        response = authenticated_client.patch(
            f"/api/v1/chat/messages/{asst_msg.id}",
            json={"content": "Trying to edit assistant"},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 400
        assert "user" in response.json()["message"].lower()

    def test_edit_message_empty_content(self, client, mock_user):
        """Test that editing with empty content returns 422."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db_session] = mock_db_session
        try:
            message_id = uuid4()
            response = client.patch(
                f"/api/v1/chat/messages/{message_id}",
                json={"content": ""},
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_edit_message_unauthorized(self, client):
        """Test editing a message without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            message_id = uuid4()
            response = client.patch(
                f"/api/v1/chat/messages/{message_id}",
                json={"content": "New content"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # Requires database
    def test_edit_message_not_found(self, authenticated_client):
        """Test editing a non-existent message returns 404."""
        message_id = uuid4()
        response = authenticated_client.patch(
            f"/api/v1/chat/messages/{message_id}",
            json={"content": "New content"},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 404


class TestDeleteMessage:
    """Tests for DELETE /api/v1/chat/messages/{message_id} endpoint."""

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
    async def test_delete_user_message_deletes_paired(
        self, authenticated_client, db_session, test_user
    ):
        """Test deleting a user message also deletes the paired assistant response."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        response = authenticated_client.delete(
            f"/api/v1/chat/messages/{user_msg.id}",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

        # Verify the assistant message was also deleted
        msg_repo = MessageRepository(db_session)
        remaining = await msg_repo.get_by_conversation(conv.id)
        # Both user and assistant messages should be gone
        assert len(remaining) == 0

    # Requires database
    @pytest.mark.asyncio
    async def test_delete_assistant_message(
        self, authenticated_client, db_session, test_user
    ):
        """Test deleting an assistant message only removes that message."""
        conv, user_msg, asst_msg = await create_conversation_with_messages(
            db_session, test_user.id
        )
        response = authenticated_client.delete(
            f"/api/v1/chat/messages/{asst_msg.id}",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200

        # Verify only the assistant message was deleted
        msg_repo = MessageRepository(db_session)
        remaining = await msg_repo.get_by_conversation(conv.id)
        assert len(remaining) == 1
        assert remaining[0].role == "user"

    def test_delete_message_unauthorized(self, client):
        """Test deleting a message without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            message_id = uuid4()
            response = client.delete(
                f"/api/v1/chat/messages/{message_id}",
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # Requires database
    def test_delete_message_not_found(self, authenticated_client):
        """Test deleting a non-existent message returns 404."""
        message_id = uuid4()
        response = authenticated_client.delete(
            f"/api/v1/chat/messages/{message_id}",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 404
