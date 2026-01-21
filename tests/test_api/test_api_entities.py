"""Tests for entity management API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.user import User
from backend.dependencies import get_current_user, get_memory_service
from backend.main import app
from backend.memory.schemas.base import RefLink, create_urn
from backend.memory.schemas.person import PersonRecord
from backend.memory.schemas.relationship import (
    RelationshipRecord,
    RelationshipType,
    RelationshipSubtype,
    TrustLevel,
)
from backend.memory.service import MemoryService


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


def create_mock_person(user_id: UUID, name: str = "John Doe") -> PersonRecord:
    """Create a mock PersonRecord."""
    return PersonRecord(
        id=create_urn("person", str(user_id)),
        user_id=str(user_id),
        canonical_name=name,
        aliases=["Johnny", "JD"],
        emails=["john@example.com"],
        phones=["+1-555-0100"],
        current_company="Acme Inc",
        current_title="Engineer",
        interaction_count=5,
        confidence=0.8,
        source_type="email",
        first_seen_at=datetime.now(timezone.utc),
        last_seen_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


def create_mock_relationship(
    user_id: UUID,
    person_id: str,
) -> RelationshipRecord:
    """Create a mock RelationshipRecord."""
    return RelationshipRecord(
        id=create_urn("relationship", str(user_id)),
        user_id=str(user_id),
        person_ref=RefLink(id=person_id),
        relationship_type=RelationshipType.COLLEAGUE,
        relationship_subtype=RelationshipSubtype.PEER,
        trust_level=TrustLevel.MEDIUM,
        relationship_strength=0.6,
        confidence=0.7,
        is_verified=False,
        first_interaction_date=datetime.now(timezone.utc),
        last_interaction_date=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


def create_mock_memory_service() -> MemoryService:
    """Create a mock MemoryService."""
    mock_service = MagicMock(spec=MemoryService)
    mock_service.list_persons = AsyncMock(return_value=[])
    mock_service.get_person = AsyncMock(return_value=None)
    mock_service.query_persons_by_name = AsyncMock(return_value=[])
    mock_service.get_relationships_for_person = AsyncMock(return_value=[])
    mock_service.get_evidence = AsyncMock(return_value=None)
    return mock_service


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

    @pytest.fixture
    def mock_memory_service(self) -> MemoryService:
        """Create a mock MemoryService."""
        return create_mock_memory_service()

    # GET /api/v1/entities (list)
    def test_list_entities_empty(self, client, mock_user, mock_memory_service):
        """Test successful entity listing with empty results."""
        mock_memory_service.list_persons = AsyncMock(return_value=[])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                "/api/v1/entities",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            assert "items" in data
            assert "pagination" in data
            assert data["items"] == []
            assert data["pagination"]["total"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_with_persons(self, client, mock_user, mock_memory_service):
        """Test listing entities returns persons from MemoryService."""
        person1 = create_mock_person(mock_user.id, "John Doe")
        person2 = create_mock_person(mock_user.id, "Jane Smith")
        mock_memory_service.list_persons = AsyncMock(return_value=[person1, person2])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                "/api/v1/entities",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            assert data["pagination"]["total"] == 2
            assert len(data["items"]) == 2
            assert data["items"][0]["canonical_name"] == "John Doe"
            assert data["items"][1]["canonical_name"] == "Jane Smith"
            assert data["items"][0]["entity_type"] == "person"
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_with_pagination(self, client, mock_user, mock_memory_service):
        """Test entity listing with pagination parameters."""
        # Create 25 mock persons
        persons = [
            create_mock_person(mock_user.id, f"Person {i}")
            for i in range(25)
        ]
        mock_memory_service.list_persons = AsyncMock(return_value=persons)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                "/api/v1/entities",
                params={"page": 2, "page_size": 10},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["pagination"]["page"] == 2
            assert data["pagination"]["pageSize"] == 10
            assert data["pagination"]["total"] == 25
            assert data["pagination"]["totalPages"] == 3
            assert data["pagination"]["hasMore"] is True
            assert len(data["items"]) == 10
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_with_type_filter_person(self, client, mock_user, mock_memory_service):
        """Test entity listing with person type filter."""
        person = create_mock_person(mock_user.id)
        mock_memory_service.list_persons = AsyncMock(return_value=[person])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                "/api/v1/entities",
                params={"entity_type": "person"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["pagination"]["total"] == 1
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_with_type_filter_organization(self, client, mock_user, mock_memory_service):
        """Test entity listing with unsupported type filter returns empty."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                "/api/v1/entities",
                params={"entity_type": "organization"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            # Organization type not supported, returns empty
            assert data["pagination"]["total"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_list_entities_with_search(self, client, mock_user, mock_memory_service):
        """Test entity listing with search query."""
        person = create_mock_person(mock_user.id, "John Doe")
        mock_memory_service.query_persons_by_name = AsyncMock(return_value=[person])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                "/api/v1/entities",
                params={"search": "John"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["pagination"]["total"] == 1
            assert data["items"][0]["canonical_name"] == "John Doe"
            # Verify query_persons_by_name was called, not list_persons
            mock_memory_service.query_persons_by_name.assert_called_once()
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

    def test_list_entities_invalid_page(self, client, mock_user, mock_memory_service):
        """Test listing with invalid page number."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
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

    def test_list_entities_invalid_page_size(self, client, mock_user, mock_memory_service):
        """Test listing with invalid page size."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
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
    def test_get_entity_success(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting an existing entity."""
        person = create_mock_person(mock_user.id, "John Doe")
        mock_memory_service.get_person = AsyncMock(return_value=person)
        mock_memory_service.get_relationships_for_person = AsyncMock(return_value=[])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["canonical_name"] == "John Doe"
            assert data["entity_type"] == "person"
            assert data["confidence_score"] == 0.8
            assert len(data["aliases"]) > 0
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_with_relationships(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting entity includes relationships."""
        person = create_mock_person(mock_user.id, "John Doe")
        relationship = create_mock_relationship(mock_user.id, person.id)
        mock_memory_service.get_person = AsyncMock(return_value=person)
        mock_memory_service.get_relationships_for_person = AsyncMock(return_value=[relationship])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["relationships"]) == 1
            assert data["relationships"][0]["relationship_type"] == "colleague"
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_not_found(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting non-existent entity."""
        mock_memory_service.get_person = AsyncMock(return_value=None)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_invalid_uuid(self, client, mock_user, mock_memory_service):
        """Test getting entity with invalid UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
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
    def test_get_entity_evidence_empty(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting entity evidence when none exists."""
        person = create_mock_person(mock_user.id)
        person.evidence_refs = []
        mock_memory_service.get_person = AsyncMock(return_value=person)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/evidence",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "pagination" in data
            assert len(data["items"]) == 0
            assert data["pagination"]["total"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_evidence_not_found(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting evidence for non-existent entity."""
        mock_memory_service.get_person = AsyncMock(return_value=None)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/evidence",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_evidence_with_claim_filter(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting entity evidence with claim field filter."""
        person = create_mock_person(mock_user.id)
        person.evidence_refs = []
        mock_memory_service.get_person = AsyncMock(return_value=person)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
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
    def test_get_entity_relationships_empty(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting entity relationships when none exist."""
        person = create_mock_person(mock_user.id)
        mock_memory_service.get_person = AsyncMock(return_value=person)
        mock_memory_service.get_relationships_for_person = AsyncMock(return_value=[])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/relationships",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "pagination" in data
            assert len(data["items"]) == 0
            assert data["pagination"]["total"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_relationships_with_data(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting entity relationships."""
        person = create_mock_person(mock_user.id, "John Doe")
        relationship = create_mock_relationship(mock_user.id, person.id)
        mock_memory_service.get_person = AsyncMock(return_value=person)
        mock_memory_service.get_relationships_for_person = AsyncMock(return_value=[relationship])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/relationships",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["items"]) == 1
            assert data["items"][0]["relationship_type"] == "colleague"
            assert data["items"][0]["strength"] == 0.6
            assert data["items"][0]["confidence_score"] == 0.7
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_relationships_not_found(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting relationships for non-existent entity."""
        mock_memory_service.get_person = AsyncMock(return_value=None)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/relationships",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_relationships_with_type_filter(self, client, mock_user, mock_memory_service, entity_id):
        """Test getting relationships with type filter."""
        person = create_mock_person(mock_user.id)
        rel1 = create_mock_relationship(mock_user.id, person.id)
        rel1.relationship_type = RelationshipType.COLLEAGUE
        rel2 = create_mock_relationship(mock_user.id, person.id)
        rel2.relationship_type = RelationshipType.FRIEND

        mock_memory_service.get_person = AsyncMock(return_value=person)
        mock_memory_service.get_relationships_for_person = AsyncMock(return_value=[rel1, rel2])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/relationships",
                params={"relationship_type": "colleague"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["items"]) == 1
            assert data["items"][0]["relationship_type"] == "colleague"
        finally:
            app.dependency_overrides.clear()

    def test_get_entity_relationships_exclude_inferred(self, client, mock_user, mock_memory_service, entity_id):
        """Test excluding inferred relationships."""
        person = create_mock_person(mock_user.id)
        rel1 = create_mock_relationship(mock_user.id, person.id)
        rel1.is_verified = True
        rel2 = create_mock_relationship(mock_user.id, person.id)
        rel2.is_verified = False

        mock_memory_service.get_person = AsyncMock(return_value=person)
        mock_memory_service.get_relationships_for_person = AsyncMock(return_value=[rel1, rel2])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/entities/{entity_id}/relationships",
                params={"include_inferred": False},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            # Only verified relationships should be returned
            assert len(data["items"]) == 1
            assert data["items"][0]["is_inferred"] is False
        finally:
            app.dependency_overrides.clear()

    # POST /api/v1/entities/{entity_id}/merges
    def test_merge_entities_not_implemented(self, client, mock_user, mock_memory_service, entity_id):
        """Test entity merging returns not implemented."""
        merge_target = uuid4()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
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

    def test_merge_entities_invalid_target_uuid(self, client, mock_user, mock_memory_service, entity_id):
        """Test merging with invalid target UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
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
    def test_update_entity_not_implemented(self, client, mock_user, mock_memory_service, entity_id):
        """Test entity update returns not implemented."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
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

    def test_update_entity_with_type(self, client, mock_user, mock_memory_service, entity_id):
        """Test updating entity type."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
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
