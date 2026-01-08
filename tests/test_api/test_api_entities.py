"""Tests for entity management API endpoints."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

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


class TestEntityEndpoints:
    """Tests for /api/v1/entities endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def entity_id(self) -> UUID:
        """Create a test entity ID."""
        return uuid4()

    # GET /api/v1/entities (list)
    def test_list_entities_success(self, client, mock_user):
        """Test successful entity listing."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/entities",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            # Check response structure (pagination is nested)
            assert "items" in data
            assert "pagination" in data
            assert "total" in data["pagination"]
            assert "page" in data["pagination"]
            assert "page_size" in data["pagination"]
            assert "has_more" in data["pagination"]

            # Default implementation returns empty list
            assert isinstance(data["items"], list)
            assert data["pagination"]["total"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_with_pagination(self, client, mock_user):
        """Test entity listing with pagination parameters."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/entities",
                params={"page": 2, "page_size": 10},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["pagination"]["page"] == 2
            assert data["pagination"]["page_size"] == 10
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_with_type_filter(self, client, mock_user):
        """Test entity listing with type filter."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/entities",
                params={"entity_type": "person"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_with_search(self, client, mock_user):
        """Test entity listing with search query."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/entities",
                params={"search": "John"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_unauthorized(self, client):
        """Test listing entities without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/entities")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_invalid_page(self, client, mock_user):
        """Test listing with invalid page number."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/entities",
                params={"page": 0},
                headers={"Authorization": "Bearer test-token"},
            )

            # FastAPI validation should reject page < 1
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_invalid_page_size(self, client, mock_user):
        """Test listing with invalid page size."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/entities",
                params={"page_size": 200},  # Exceeds max of 100
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/entities/{entity_id}
    def test_get_entity_not_found(self, client, mock_user, entity_id):
        """Test getting non-existent entity."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            # Current implementation returns 404 (not yet implemented)
            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_invalid_uuid(self, client, mock_user):
        """Test getting entity with invalid UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/entities/not-a-uuid",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_unauthorized(self, client, entity_id):
        """Test getting entity without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get(f"/api/v1/entities/{entity_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/entities/{entity_id}/evidence
    def test_get_entity_evidence_success(self, client, mock_user, entity_id):
        """Test getting entity evidence."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/evidence",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            # Default implementation returns empty list
            assert isinstance(data, list)
            assert len(data) == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_evidence_with_claim_filter(self, client, mock_user, entity_id):
        """Test getting entity evidence with claim field filter."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/evidence",
                params={"claim_field": "email"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_evidence_unauthorized(self, client, entity_id):
        """Test getting evidence without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get(f"/api/v1/entities/{entity_id}/evidence")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/entities/{entity_id}/relationships
    def test_get_entity_relationships_success(self, client, mock_user, entity_id):
        """Test getting entity relationships."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/relationships",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)
            assert len(data) == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_relationships_with_type_filter(self, client, mock_user, entity_id):
        """Test getting relationships with type filter."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/relationships",
                params={"relationship_type": "works_at"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_relationships_exclude_inferred(self, client, mock_user, entity_id):
        """Test excluding inferred relationships."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/relationships",
                params={"include_inferred": False},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    # POST /api/v1/entities/{entity_id}/merges (note: merges not merge)
    def test_merge_entities_not_implemented(self, client, mock_user, entity_id):
        """Test entity merging returns not implemented."""
        merge_target = uuid4()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                f"/api/v1/entities/{entity_id}/merges",
                params={"merge_with": str(merge_target)},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 501
            data = response.json()
            assert "not yet implemented" in data["detail"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_merge_entities_invalid_target_uuid(self, client, mock_user, entity_id):
        """Test merging with invalid target UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                f"/api/v1/entities/{entity_id}/merges",
                params={"merge_with": "not-a-uuid"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_merge_entities_unauthorized(self, client, entity_id):
        """Test merging without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                f"/api/v1/entities/{entity_id}/merges",
                params={"merge_with": str(uuid4())},
            )

            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # PATCH /api/v1/entities/{entity_id}
    def test_update_entity_not_implemented(self, client, mock_user, entity_id):
        """Test entity update returns not implemented."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.patch(
                f"/api/v1/entities/{entity_id}",
                params={"canonical_name": "Updated Name"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 501
            data = response.json()
            assert "not yet implemented" in data["detail"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_update_entity_with_type(self, client, mock_user, entity_id):
        """Test updating entity type."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.patch(
                f"/api/v1/entities/{entity_id}",
                params={"entity_type": "organization"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 501
        finally:
            app.dependency_overrides.clear()

    def test_update_entity_unauthorized(self, client, entity_id):
        """Test updating without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.patch(
                f"/api/v1/entities/{entity_id}",
                params={"canonical_name": "Test"},
            )

            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestEntitySchemas:
    """Tests for entity response schemas."""

    def test_entity_response_format(self):
        """Test EntityResponse schema structure."""
        # This would be tested when the endpoint is implemented
        # For now, verify the schema exists
        from backend.api.v1.schemas.entities import EntityResponse

        assert EntityResponse is not None

    def test_entity_list_response_format(self):
        """Test EntityListResponse schema structure."""
        from backend.api.v1.schemas.entities import EntityListResponse

        assert EntityListResponse is not None

    def test_relationship_response_format(self):
        """Test RelationshipResponse schema structure."""
        from backend.api.v1.schemas.entities import RelationshipResponse

        assert RelationshipResponse is not None
