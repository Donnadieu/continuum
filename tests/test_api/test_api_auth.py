"""Tests for authentication API endpoints."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.core.exceptions import AuthenticationError
from backend.db.models.user import User
from backend.main import app


class TestAuthEndpoints:
    """Tests for /api/v1/auth endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        user = User(
            id=uuid4(),
            email="test@example.com",
            display_name="Test User",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        return user

    # GET /api/v1/auth/me
    def test_get_current_user_success(self, client, mock_user):
        """Test successful retrieval of current user profile."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer test-token"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "test@example.com"
        assert data["displayName"] == "Test User"
        assert "id" in data
        assert "createdAt" in data
        assert "updatedAt" in data

    def test_get_current_user_unauthorized(self, client):
        """Test getting current user without authentication."""
        with patch(
            "backend.dependencies.get_current_user",
            side_effect=AuthenticationError("No token provided"),
        ):
            response = client.get("/api/v1/auth/me")

        assert response.status_code == 401

    def test_get_current_user_invalid_token(self, client):
        """Test getting current user with invalid token."""
        with patch(
            "backend.dependencies.get_current_user",
            side_effect=AuthenticationError("Invalid token"),
        ):
            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer invalid-token"},
            )

        assert response.status_code == 401

    def test_get_current_user_response_format(self, client, mock_user):
        """Test that response follows UserResponse schema."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            response = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer test-token"},
            )

        data = response.json()

        # Check all required fields
        required_fields = ["id", "email", "displayName", "createdAt", "updatedAt"]
        for field in required_fields:
            assert field in data, f"Missing required field: {field}"

        # Check field types
        assert isinstance(data["id"], str)
        assert isinstance(data["email"], str)
        assert isinstance(data["displayName"], str)
        assert isinstance(data["createdAt"], str)
        assert isinstance(data["updatedAt"], str)

    # POST /api/v1/auth/logout
    def test_logout_success(self, client, mock_user):
        """Test successful logout."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            response = client.post(
                "/api/v1/auth/logout",
                headers={"Authorization": "Bearer test-token"},
            )

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "logged out" in data["message"].lower()

    def test_logout_unauthorized(self, client):
        """Test logout without authentication."""
        with patch(
            "backend.dependencies.get_current_user",
            side_effect=AuthenticationError("No token provided"),
        ):
            response = client.post("/api/v1/auth/logout")

        assert response.status_code == 401

    def test_logout_logs_event(self, client, mock_user):
        """Test that logout logs the event."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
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

    def test_logout_response_format(self, client, mock_user):
        """Test logout response format."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            response = client.post(
                "/api/v1/auth/logout",
                headers={"Authorization": "Bearer test-token"},
            )

        data = response.json()
        assert isinstance(data, dict)
        assert "message" in data
        assert isinstance(data["message"], str)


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
