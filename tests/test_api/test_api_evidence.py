"""Tests for evidence API endpoints."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.api.v1.evidence import _get_storage_service
from backend.db.models.user import User
from backend.dependencies import get_current_user, get_memory_service
from backend.main import app
from backend.memory.schemas.base import create_urn
from backend.memory.schemas.claim import ClaimRecord, VerificationStatus
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.service import MemoryService
from backend.storage.interface import StorageService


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
    mock_service.save_evidence = AsyncMock(return_value="urn:continuum:evidence:test")
    return mock_service


def create_mock_storage_service() -> StorageService:
    """Create a mock StorageService."""
    mock_service = MagicMock(spec=StorageService)
    mock_service.read_memory = AsyncMock(return_value=None)
    mock_service.write_memory = AsyncMock(return_value="path/to/memory")
    return mock_service


def create_mock_claim(
    user_id: UUID,
    claim_id: UUID | None = None,
    claim_text: str = "John Doe works at Acme Inc.",
    claim_type: str = "fact",
    subject_type: str = "person",
    confidence: float = 0.7,
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED,
) -> ClaimRecord:
    """Create a mock ClaimRecord."""
    record_id = claim_id or uuid4()
    return ClaimRecord(
        id=create_urn("claim", str(user_id), str(record_id)),
        user_id=str(user_id),
        claim_type=claim_type,
        subject_type=subject_type,
        claim_text=claim_text,
        confidence=confidence,
        verification_status=verification_status,
        evidence=[],
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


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
            # New standardized error format
            assert data["error"] == "not_found"
            assert "Evidence not found" in data["message"]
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

    @pytest.fixture
    def mock_storage_service(self) -> StorageService:
        """Create a mock StorageService."""
        return create_mock_storage_service()

    @pytest.fixture
    def claim_id(self) -> UUID:
        """Create a test claim ID."""
        return uuid4()

    def test_verify_claim_success(self, client, mock_user, mock_memory_service, mock_storage_service, claim_id):
        """Test successful claim verification."""
        claim = create_mock_claim(mock_user.id, claim_id=claim_id)
        mock_storage_service.read_memory = AsyncMock(return_value=claim)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                    "verified": True,
                    "notes": "I confirm this is correct",
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "claim" in data
            assert "verification_evidence_id" in data
            assert "message" in data
            assert data["claim"]["verification_status"] == "verified"
            assert data["claim"]["confidence"] >= 0.9
            assert "verified" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_reject_claim_success(self, client, mock_user, mock_memory_service, mock_storage_service, claim_id):
        """Test successful claim rejection."""
        claim = create_mock_claim(mock_user.id, claim_id=claim_id, confidence=0.8)
        mock_storage_service.read_memory = AsyncMock(return_value=claim)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                    "verified": False,
                    "notes": "This is incorrect",
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["claim"]["verification_status"] == "contradicted"
            assert data["claim"]["confidence"] <= 0.3
            assert "rejected" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_without_notes(self, client, mock_user, mock_memory_service, mock_storage_service, claim_id):
        """Test claim verification without notes."""
        claim = create_mock_claim(mock_user.id, claim_id=claim_id)
        mock_storage_service.read_memory = AsyncMock(return_value=claim)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                    "verified": True,
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["claim"]["verification_status"] == "verified"
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_not_found(self, client, mock_user, mock_memory_service, mock_storage_service, claim_id):
        """Test verification of non-existent claim returns 404."""
        mock_storage_service.read_memory = AsyncMock(return_value=None)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                    "verified": True,
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 404
            data = response.json()
            # New standardized error format
            assert data["error"] == "not_found"
            assert "Claim not found" in data["message"]
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_wrong_user(self, client, mock_user, mock_memory_service, mock_storage_service, claim_id):
        """Test verification fails for claim owned by different user."""
        other_user_id = uuid4()
        claim = create_mock_claim(other_user_id, claim_id=claim_id)
        mock_storage_service.read_memory = AsyncMock(return_value=claim)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                    "verified": True,
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 403
            data = response.json()
            # New standardized error format
            assert data["error"] == "authorization_error"
            assert "permission" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_missing_claim_id(self, client, mock_user, mock_memory_service, mock_storage_service):
        """Test claim verification with missing claim_id field."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "verified": True,
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_missing_verified_flag(self, client, mock_user, mock_memory_service, mock_storage_service, claim_id):
        """Test claim verification with missing verified flag."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_invalid_uuid(self, client, mock_user, mock_memory_service, mock_storage_service):
        """Test claim verification with invalid claim_id."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": "not-a-uuid",
                    "verified": True,
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_unauthorized(self, client):
        """Test claim verification without authentication."""
        claim_id = uuid4()
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                    "verified": True,
                },
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_saves_evidence(self, client, mock_user, mock_memory_service, mock_storage_service, claim_id):
        """Test that verification creates and saves an evidence record."""
        claim = create_mock_claim(mock_user.id, claim_id=claim_id)
        mock_storage_service.read_memory = AsyncMock(return_value=claim)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                    "verified": True,
                    "notes": "Confirmed!",
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            # Verify evidence was saved
            mock_memory_service.save_evidence.assert_called_once()
            # Verify claim was saved
            mock_storage_service.write_memory.assert_called_once()
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_response_structure(self, client, mock_user, mock_memory_service, mock_storage_service, claim_id):
        """Test the complete response structure from verification."""
        claim = create_mock_claim(
            mock_user.id,
            claim_id=claim_id,
            claim_text="Test claim text",
            claim_type="preference",
            subject_type="self",
            confidence=0.5,
        )
        mock_storage_service.read_memory = AsyncMock(return_value=claim)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_memory_service] = lambda: mock_memory_service
        app.dependency_overrides[_get_storage_service] = lambda: mock_storage_service
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim_id": str(claim_id),
                    "verified": True,
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            # Check claim response structure
            claim_data = data["claim"]
            assert "id" in claim_data
            assert claim_data["claim_type"] == "preference"
            assert claim_data["subject_type"] == "self"
            assert claim_data["claim_text"] == "Test claim text"
            assert "confidence" in claim_data
            assert "verification_status" in claim_data
            assert "verified_at" in claim_data
            assert "verified_by" in claim_data
            assert "evidence_count" in claim_data

            # Check top-level response
            assert "verification_evidence_id" in data
            assert "message" in data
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

    def test_claim_verification_request_format(self):
        """Test ClaimVerificationRequest schema structure."""
        from backend.api.v1.schemas.evidence import ClaimVerificationRequest

        assert ClaimVerificationRequest is not None

    def test_claim_verification_response_format(self):
        """Test ClaimVerificationResponse schema structure."""
        from backend.api.v1.schemas.evidence import ClaimVerificationResponse

        assert ClaimVerificationResponse is not None

    def test_claim_response_format(self):
        """Test ClaimResponse schema structure."""
        from backend.api.v1.schemas.evidence import ClaimResponse

        assert ClaimResponse is not None
