"""Tests for health check endpoint."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture
def client() -> TestClient:
    """Create test client."""
    return TestClient(app)


class TestHealthEndpoint:
    """Test health check endpoint."""

    def test_health_returns_200(self, client: TestClient):
        """Test that health endpoint returns 200 OK."""
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_response_format(self, client: TestClient):
        """Test that health response has expected format."""
        response = client.get("/health")
        data = response.json()

        assert data == {"status": "ok"}

    def test_health_content_type(self, client: TestClient):
        """Test that health endpoint returns JSON."""
        response = client.get("/health")
        assert "application/json" in response.headers["content-type"]

    def test_health_no_auth_required(self, client: TestClient):
        """Test that health endpoint doesn't require authentication."""
        response = client.get("/health")
        assert response.status_code == 200
