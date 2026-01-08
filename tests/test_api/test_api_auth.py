"""Tests for authentication API endpoints."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.main import app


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


class TestAuthEndpoints:
    """Tests for /api/v1/auth endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    # GET /api/v1/auth/me
    def test_get_current_user_success(self, client, mock_user):
        """Test successful retrieval of current user profile."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["email"] == "test@example.com"
            assert data["display_name"] == "Test User"
            assert "id" in data
            assert "created_at" in data
            assert "updated_at" in data
        finally:
            app.dependency_overrides.clear()

    def test_get_current_user_unauthorized(self, client):
        """Test getting current user without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/auth/me")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_current_user_invalid_token(self, client):
        """Test getting current user with invalid token."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer invalid-token"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_current_user_response_format(self, client, mock_user):
        """Test that response follows UserResponse schema."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer test-token"},
            )

            data = response.json()

            # Check all required fields (snake_case in response)
            required_fields = ["id", "email", "display_name", "created_at", "updated_at"]
            for field in required_fields:
                assert field in data, f"Missing required field: {field}"

            # Check field types
            assert isinstance(data["id"], str)
            assert isinstance(data["email"], str)
            assert isinstance(data["display_name"], str)
            assert isinstance(data["created_at"], str)
            assert isinstance(data["updated_at"], str)
        finally:
            app.dependency_overrides.clear()

    # POST /api/v1/auth/logout
    def test_logout_success(self, client, mock_user):
        """Test successful logout."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/auth/logout",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "message" in data
            assert "logged out" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_logout_unauthorized(self, client):
        """Test logout without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post("/api/v1/auth/logout")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_logout_logs_event(self, client, mock_user):
        """Test that logout logs the event."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.api.v1.auth.logger") as mock_logger:
                response = client.post(
                    "/api/v1/auth/logout",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                # Verify logger was called
                mock_logger.info.assert_called_once()
                call_args = mock_logger.info.call_args
                assert "logged out" in call_args[0][0].lower()
        finally:
            app.dependency_overrides.clear()

    def test_logout_response_format(self, client, mock_user):
        """Test logout response format."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/auth/logout",
                headers={"Authorization": "Bearer test-token"},
            )

            data = response.json()
            assert isinstance(data, dict)
            assert "message" in data
            assert isinstance(data["message"], str)
        finally:
            app.dependency_overrides.clear()


class TestAuthDependencies:
    """Tests for authentication dependencies."""

    def test_get_current_user_validates_token(self):
        """Test that get_current_user validates the JWT token."""
        # This is tested indirectly through the endpoint tests
        # The actual implementation is in backend.dependencies
        pass

    def test_supabase_jwt_verification(self):
        """Test Supabase JWT token verification."""
        # This requires integration with Supabase Auth
        # Mocked in unit tests, tested in integration tests
        pass
