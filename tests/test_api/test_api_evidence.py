"""Tests for evidence API endpoints."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.user import User
from backend.dependencies import get_current_user, get_memory_service
from backend.main import app
from backend.memory.schemas.base import create_urn
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.service import MemoryService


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


def create_mock_evidence(
    user_id: UUID,
    source_type: str = "email",
    source_integration: str = "gmail",
    source_id: str | None = None,
) -> EvidenceRecord:
    """Create a mock EvidenceRecord."""
    return EvidenceRecord(
        id=create_urn("evidence", str(user_id)),
        user_id=str(user_id),
        source_type=source_type,
        source_integration=source_integration,
        source_id=source_id or f"msg-{uuid4()}",
        raw_data_ref=f"users/{user_id}/raw/email/{uuid4()}.json",
        extracted_text="This is the extracted text from the source.",
        occurred_at=datetime.now(UTC),
        metadata={"subject": "Test Subject", "sender": "sender@example.com"},
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def create_mock_memory_service() -> MemoryService:
    """Create a mock MemoryService."""
    mock_service = MagicMock(spec=MemoryService)
    mock_service.get_evidence = AsyncMock(return_value=None)
    mock_service.list_evidence = AsyncMock(return_value=[])
    mock_service.get_evidence_for_artifact = AsyncMock(return_value=[])
    return mock_service


class TestEvidenceEndpoints:
    """Tests for /api/v1/evidence endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def evidence_id(self) -> UUID:
        """Create a test evidence ID."""
        return uuid4()

    @pytest.fixture
    def artifact_id(self) -> UUID:
        """Create a test artifact ID."""
        return uuid4()

    @pytest.fixture
    def mock_memory_service(self) -> MemoryService:
        """Create a mock MemoryService."""
        return create_mock_memory_service()

    # =========================================================================
    # GET /api/v1/evidence/{evidence_id}
    # =========================================================================

    def test_get_evidence_success(self, client, mock_user, mock_memory_service, evidence_id):
        """Test getting an existing evidence record."""
        evidence = create_mock_evidence(mock_user.id)
        mock_memory_service.get_evidence = AsyncMock(return_value=evidence)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/evidence/{evidence_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "id" in data
            assert data["source_artifact_type"] == "email"
            assert data["extracted_text"] == "This is the extracted text from the source."
            assert data["claim_type"] == "entity_attribute"
            assert data["extraction_method"] == "direct"
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_not_found(self, client, mock_user, mock_memory_service, evidence_id):
        """Test getting non-existent evidence returns 404."""
        mock_memory_service.get_evidence = AsyncMock(return_value=None)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/evidence/{evidence_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 404
            data = response.json()
            assert "detail" in data
            assert "Evidence not found" in data["detail"]
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_invalid_uuid(self, client, mock_user, mock_memory_service):
        """Test getting evidence with invalid UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                "/api/v1/evidence/not-a-uuid",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_unauthorized(self, client, evidence_id):
        """Test getting evidence without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get(f"/api/v1/evidence/{evidence_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_with_different_source_types(self, client, mock_user, mock_memory_service, evidence_id):
        """Test getting evidence from different source types."""
        for source_type, source_integration in [
            ("calendar", "google_calendar"),
            ("note", "notion"),
            ("document", "google_drive"),
        ]:
            evidence = create_mock_evidence(
                mock_user.id,
                source_type=source_type,
                source_integration=source_integration,
            )
            mock_memory_service.get_evidence = AsyncMock(return_value=evidence)

            app.dependency_overrides[get_current_user] = lambda: mock_user
            app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
            try:
                response = client.get(
                    f"/api/v1/evidence/{evidence_id}",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                data = response.json()
                assert data["source_artifact_type"] == source_type
            finally:
                app.dependency_overrides.clear()

    def test_get_evidence_empty_extracted_text(self, client, mock_user, mock_memory_service, evidence_id):
        """Test getting evidence with no extracted text."""
        evidence = create_mock_evidence(mock_user.id)
        evidence.extracted_text = None
        mock_memory_service.get_evidence = AsyncMock(return_value=evidence)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/evidence/{evidence_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            # Empty string is returned when extracted_text is None
            assert data["extracted_text"] == ""
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_preserves_occurred_at(self, client, mock_user, mock_memory_service, evidence_id):
        """Test that evidence occurred_at is properly returned."""
        evidence = create_mock_evidence(mock_user.id)
        mock_memory_service.get_evidence = AsyncMock(return_value=evidence)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/evidence/{evidence_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "source_artifact_date" in data
            assert data["source_artifact_date"] is not None
        finally:
            app.dependency_overrides.clear()

    # =========================================================================
    # GET /api/v1/evidence/artifact/{artifact_id}
    # =========================================================================

    def test_get_evidence_from_artifact_empty(self, client, mock_user, mock_memory_service, artifact_id):
        """Test getting evidence from artifact with no results."""
        mock_memory_service.get_evidence_for_artifact = AsyncMock(return_value=[])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/evidence/artifact/{artifact_id}",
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

    def test_get_evidence_from_artifact_success(self, client, mock_user, mock_memory_service, artifact_id):
        """Test getting evidence from artifact with results."""
        evidence1 = create_mock_evidence(mock_user.id, source_id=str(artifact_id))
        evidence2 = create_mock_evidence(mock_user.id, source_id=str(artifact_id))
        mock_memory_service.get_evidence_for_artifact = AsyncMock(return_value=[evidence1, evidence2])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/evidence/artifact/{artifact_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "pagination" in data
            assert len(data["items"]) == 2
            assert data["items"][0]["claim_type"] == "entity_attribute"
            assert data["items"][1]["claim_type"] == "entity_attribute"
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_from_artifact_invalid_uuid(self, client, mock_user, mock_memory_service):
        """Test getting evidence from artifact with invalid UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                "/api/v1/evidence/artifact/not-a-uuid",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_from_artifact_unauthorized(self, client, artifact_id):
        """Test getting evidence from artifact without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get(f"/api/v1/evidence/artifact/{artifact_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_from_artifact_multiple_sources(self, client, mock_user, mock_memory_service, artifact_id):
        """Test getting evidence from artifact with mixed source types."""
        evidence1 = create_mock_evidence(
            mock_user.id,
            source_type="email",
            source_integration="gmail",
            source_id=str(artifact_id),
        )
        evidence2 = create_mock_evidence(
            mock_user.id,
            source_type="calendar",
            source_integration="google_calendar",
            source_id=str(artifact_id),
        )
        mock_memory_service.get_evidence_for_artifact = AsyncMock(return_value=[evidence1, evidence2])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/evidence/artifact/{artifact_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["items"]) == 2
            source_types = {item["source_artifact_type"] for item in data["items"]}
            assert "email" in source_types
            assert "calendar" in source_types
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_from_artifact_claim_id_matches(self, client, mock_user, mock_memory_service, artifact_id):
        """Test that evidence from artifact has matching claim_id."""
        evidence = create_mock_evidence(mock_user.id, source_id=str(artifact_id))
        mock_memory_service.get_evidence_for_artifact = AsyncMock(return_value=[evidence])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.get(
                f"/api/v1/evidence/artifact/{artifact_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["items"]) == 1
            # claim_id should match the artifact_id
            assert data["items"][0]["claim_id"] == str(artifact_id)
        finally:
            app.dependency_overrides.clear()

    # =========================================================================
    # POST /api/v1/evidence/verifications
    # =========================================================================

    def test_verify_claim_not_implemented(self, client, mock_user, mock_memory_service):
        """Test claim verification returns not implemented."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim": "John Doe works at Acme Inc.",
                    "entity_ids": [],
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 501
            data = response.json()
            assert "not yet implemented" in data["detail"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_with_entity_ids(self, client, mock_user, mock_memory_service):
        """Test claim verification with entity IDs."""
        entity_id = uuid4()
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim": "John Doe is an engineer",
                    "entity_ids": [str(entity_id)],
                },
                headers={"Authorization": "Bearer test-token"},
            )

            # Still not implemented
            assert response.status_code == 501
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_missing_claim(self, client, mock_user, mock_memory_service):
        """Test claim verification with missing claim field."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "entity_ids": [],
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_unauthorized(self, client):
        """Test claim verification without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim": "Test claim",
                    "entity_ids": [],
                },
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestEvidenceSchemas:
    """Tests for evidence response schemas."""

    def test_evidence_link_response_format(self):
        """Test EvidenceLinkResponse schema structure."""
        from backend.api.v1.schemas.evidence import EvidenceLinkResponse

        assert EvidenceLinkResponse is not None

    def test_evidence_verify_request_format(self):
        """Test EvidenceVerifyRequest schema structure."""
        from backend.api.v1.schemas.evidence import EvidenceVerifyRequest

        assert EvidenceVerifyRequest is not None

    def test_evidence_verify_response_format(self):
        """Test EvidenceVerifyResponse schema structure."""
        from backend.api.v1.schemas.evidence import EvidenceVerifyResponse

        assert EvidenceVerifyResponse is not None
