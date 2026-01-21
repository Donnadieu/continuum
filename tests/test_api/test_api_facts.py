"""Tests for facts API endpoints."""

from datetime import UTC, datetime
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
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def create_auth_error():
    """Create an authentication error for unauthorized tests."""
    raise HTTPException(status_code=401, detail="Not authenticated")


class TestFactsEndpoints:
    """Tests for /api/v1/facts endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def fact_id(self):
        """Create a test fact ID."""
        return uuid4()

    # =========================================================================
    # GET /api/v1/facts
    # =========================================================================

    def test_list_facts_success(self, client, mock_user):
        """Test listing facts returns empty list (stub implementation)."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/facts",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "pagination" in data
            assert isinstance(data["items"], list)
            assert len(data["items"]) == 0
            # Verify pagination structure
            assert data["pagination"]["page"] == 1
            assert data["pagination"]["pageSize"] == 100
            assert data["pagination"]["total"] == 0
            assert data["pagination"]["totalPages"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_list_facts_with_search(self, client, mock_user):
        """Test listing facts with search parameter."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/facts?search=test+query",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "pagination" in data
            # Stub returns empty list regardless of search
            assert len(data["items"]) == 0
        finally:
            app.dependency_overrides.clear()

    def test_list_facts_with_category_filter(self, client, mock_user):
        """Test listing facts with category filter."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/facts?category=work",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert len(data["items"]) == 0
        finally:
            app.dependency_overrides.clear()

    def test_list_facts_with_search_and_category(self, client, mock_user):
        """Test listing facts with both search and category parameters."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/facts?search=meeting&category=work",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "pagination" in data
        finally:
            app.dependency_overrides.clear()

    def test_list_facts_with_pagination(self, client, mock_user):
        """Test listing facts with pagination parameters."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/facts?page=2&page_size=50",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["pagination"]["page"] == 2
            assert data["pagination"]["pageSize"] == 50
        finally:
            app.dependency_overrides.clear()

    def test_list_facts_pagination_bounds(self, client, mock_user):
        """Test listing facts with invalid pagination bounds."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            # Test page < 1
            response = client.get(
                "/api/v1/facts?page=0",
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422

            # Test page_size > 500
            response = client.get(
                "/api/v1/facts?page_size=501",
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_list_facts_unauthorized(self, client):
        """Test listing facts without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/facts")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # =========================================================================
    # DELETE /api/v1/facts/{fact_id}
    # =========================================================================

    def test_delete_fact_success(self, client, mock_user, fact_id):
        """Test deleting a fact returns success (stub implementation)."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.delete(
                f"/api/v1/facts/{fact_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert "message" in data
            assert "not yet implemented" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_delete_fact_with_nonexistent_id(self, client, mock_user):
        """Test deleting a non-existent fact (stub returns success anyway)."""
        nonexistent_id = uuid4()
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.delete(
                f"/api/v1/facts/{nonexistent_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            # Stub implementation returns success even for non-existent IDs
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
        finally:
            app.dependency_overrides.clear()

    def test_delete_fact_invalid_uuid(self, client, mock_user):
        """Test deleting a fact with invalid UUID returns 422."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.delete(
                "/api/v1/facts/not-a-valid-uuid",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_delete_fact_unauthorized(self, client, fact_id):
        """Test deleting a fact without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.delete(f"/api/v1/facts/{fact_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # =========================================================================
    # Response Schema Tests
    # =========================================================================

    def test_fact_list_response_structure(self, client, mock_user):
        """Test that fact list response has correct structure."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/facts",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            # Check top-level structure
            assert "items" in data
            assert "pagination" in data

            # Check pagination structure (uses camelCase aliases)
            pagination = data["pagination"]
            assert "page" in pagination
            assert "pageSize" in pagination
            assert "total" in pagination
            assert "totalPages" in pagination
            assert "hasMore" in pagination
        finally:
            app.dependency_overrides.clear()


class TestFactsSchemas:
    """Tests for facts response schemas."""

    def test_fact_response_schema_exists(self):
        """Test that FactResponse schema exists and has expected fields."""
        from backend.api.v1.facts import FactResponse

        # Verify schema has expected attributes
        schema = FactResponse.model_json_schema()
        properties = schema.get("properties", {})

        assert "id" in properties
        assert "content" in properties
        assert "category" in properties
        assert "confidence" in properties
        assert "createdAt" in properties

    def test_fact_list_response_schema_exists(self):
        """Test that FactListResponse schema exists and has expected fields."""
        from backend.api.v1.facts import FactListResponse

        # Verify schema has expected attributes
        schema = FactListResponse.model_json_schema()
        properties = schema.get("properties", {})

        assert "items" in properties
        assert "pagination" in properties
