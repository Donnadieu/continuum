"""Tests for API endpoints including evidence and additional coverage."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.core.exceptions import AuthenticationError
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

    # GET /api/v1/evidence/{evidence_id}
    def test_get_evidence_not_found(self, client, mock_user, evidence_id):
        """Test getting non-existent evidence."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                f"/api/v1/evidence/{evidence_id}",
                headers={"Authorization": "Bearer test-token"},
            )
            # Currently returns 404 (not yet implemented)
            assert response.status_code == 404
            data = response.json()
            # New standardized error format
            assert data["error"] == "not_found"
            assert "not found" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_invalid_uuid(self, client, mock_user):
        """Test getting evidence with invalid UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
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

    # GET /api/v1/evidence/artifact/{artifact_id}
    def test_get_evidence_from_artifact_success(self, client, mock_user, artifact_id):
        """Test getting evidence from artifact returns empty list in paginated format."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                f"/api/v1/evidence/artifact/{artifact_id}",
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 200
            data = response.json()
            # New paginated response format from US-019
            assert "items" in data
            assert "pagination" in data
            assert isinstance(data["items"], list)
            assert len(data["items"]) == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_from_artifact_invalid_uuid(self, client, mock_user):
        """Test getting evidence with invalid artifact UUID."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/evidence/artifact/invalid-uuid",
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_get_evidence_from_artifact_unauthorized(self, client, artifact_id):
        """Test getting artifact evidence without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get(f"/api/v1/evidence/artifact/{artifact_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # POST /api/v1/evidence/verifications
    # Note: Endpoint was implemented in US-031 with new schema: {claim_id: UUID, verified: bool, notes?: str}
    def test_verify_claim_old_schema_rejected(self, client, mock_user):
        """Test claim verification with old schema is rejected (422 validation error)."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={
                    "claim": "John works at Acme Corp",
                    "entity_ids": [str(uuid4())],
                },
                headers={"Authorization": "Bearer test-token"},
            )
            # Old schema is rejected with validation error
            assert response.status_code == 422
            data = response.json()
            # New standardized error format
            assert data["error"] == "validation_error"
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_missing_required_fields(self, client, mock_user):
        """Test claim verification with missing required fields."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={},
                headers={"Authorization": "Bearer test-token"},
            )
            # Missing claim_id and verified fields
            assert response.status_code == 422
            data = response.json()
            # New standardized error format
            assert data["error"] == "validation_error"
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_missing_claim_id_field(self, client, mock_user):
        """Test verification request without claim_id field."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={"verified": True},
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
            data = response.json()
            # New standardized error format
            assert data["error"] == "validation_error"
        finally:
            app.dependency_overrides.clear()

    def test_verify_claim_unauthorized(self, client):
        """Test claim verification without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                "/api/v1/evidence/verifications",
                json={"claim": "Test claim"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestChatEndpoints:
    """Tests for /api/v1/chat endpoints.

    These tests use the authenticated_client fixture which provides:
    - A test user created in the database
    - Database session dependency properly overridden
    - User authentication dependency properly overridden

    Tests marked with # Requires database require the test database to be running:
    docker compose -f docker-compose.test.yml up -d
    """

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a basic test client (no auth/db overrides)."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user for tests that don't need database."""
        return create_mock_user()

    # POST /api/v1/chat - validation tests (no DB needed)
    def test_chat_missing_message(self, client, mock_user):
        """Test chat without message field returns 422."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/chat/stream",
                json={},
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_chat_unauthorized(self, client):
        """Test chat without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                "/api/v1/chat/stream",
                json={"message": "Hello"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/chat/conversations - tests with database
    # Requires database
    def test_list_conversations_empty(self, authenticated_client):
        """Test listing conversations returns empty list for new user."""
        response = authenticated_client.get(
            "/api/v1/chat/conversations",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "pagination" in data
        assert data["pagination"]["total"] == 0
        assert data["items"] == []

    def test_list_conversations_unauthorized(self, client):
        """Test listing conversations without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/chat/conversations")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/chat/conversations/{conversation_id}
    # Requires database
    def test_get_conversation_not_found(self, authenticated_client):
        """Test getting non-existent conversation returns 404."""
        conversation_id = uuid4()
        response = authenticated_client.get(
            f"/api/v1/chat/conversations/{conversation_id}",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 404

    def test_get_conversation_invalid_uuid(self, client, mock_user):
        """Test getting conversation with invalid UUID returns 422."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.get(
                "/api/v1/chat/conversations/not-a-uuid",
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    # DELETE /api/v1/chat/conversations/{conversation_id}
    # Requires database
    def test_delete_conversation_not_found(self, authenticated_client):
        """Test deleting non-existent conversation returns 404."""
        conversation_id = uuid4()
        response = authenticated_client.delete(
            f"/api/v1/chat/conversations/{conversation_id}",
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 404


class TestOnboardingEndpoints:
    """Tests for /api/v1/onboarding endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        user = create_mock_user()
        user.onboarding_completed_at = None
        return user

    # GET /api/v1/onboarding/status
    def test_get_onboarding_status_incomplete(self, client, mock_user):
        """Test getting onboarding status for incomplete user."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_ds:
                mock_ds_instance = MagicMock()
                mock_ds_instance.get_all_for_user = AsyncMock(return_value=[])
                mock_ds.return_value = mock_ds_instance

                with patch("backend.db.repositories.UserRepository") as mock_user_repo:
                    mock_user_instance = MagicMock()
                    mock_user_instance.is_onboarding_complete = AsyncMock(return_value=False)
                    mock_user_repo.return_value = mock_user_instance

                    response = client.get(
                        "/api/v1/onboarding/status",
                        headers={"Authorization": "Bearer test-token"},
                    )

            assert response.status_code == 200
            data = response.json()
            assert "onboardingCompleted" in data
            assert data["onboardingCompleted"] is False
        finally:
            app.dependency_overrides.clear()

    def test_get_onboarding_status_unauthorized(self, client):
        """Test getting onboarding status without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/onboarding/status")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # POST /api/v1/onboarding/completions
    def test_complete_onboarding_no_sources(self, client, mock_user):
        """Test completing onboarding fails without data sources."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_ds:
                mock_ds_instance = MagicMock()
                mock_ds_instance.has_any_source = AsyncMock(return_value=False)
                mock_ds.return_value = mock_ds_instance

                response = client.post(
                    "/api/v1/onboarding/completions",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 400
            data = response.json()
            # New standardized error format
            assert data["error"] == "bad_request"
            assert "data source" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_complete_onboarding_unauthorized(self, client):
        """Test completing onboarding without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post("/api/v1/onboarding/completions")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestIntegrationEndpoints:
    """Tests for /api/v1/integrations endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def source_id(self) -> UUID:
        """Create a test data source ID."""
        return uuid4()

    # GET /api/v1/integrations
    def test_list_integrations_success(self, client, mock_user):
        """Test listing integrations."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.count = AsyncMock(return_value=0)
                mock_repo_instance.get_by_user = AsyncMock(return_value=[])
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    "/api/v1/integrations",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "pagination" in data
            assert isinstance(data["items"], list)
        finally:
            app.dependency_overrides.clear()

    def test_list_integrations_unauthorized(self, client):
        """Test listing integrations without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/integrations")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/integrations/google/auth-url
    def test_get_google_auth_url(self, client, mock_user):
        """Test getting Google OAuth URL."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch(
                "backend.api.v1.integrations.get_google_auth_service"
            ) as mock_get_auth:
                mock_auth_instance = MagicMock()
                mock_auth_instance.generate_auth_url.return_value = (
                    "https://accounts.google.com/oauth...",
                    "state_token",
                )
                mock_get_auth.return_value = mock_auth_instance

                response = client.get(
                    "/api/v1/integrations/google/auth-url",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert "authUrl" in data
            assert "https://accounts.google.com" in data["authUrl"]
        finally:
            app.dependency_overrides.clear()

    # DELETE /api/v1/integrations/{source_id}
    def test_delete_integration_requires_auth(self, client, mock_user, source_id):
        """Test deleting integration requires valid source."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_id = AsyncMock(return_value=None)
                mock_repo.return_value = mock_repo_instance

                response = client.delete(
                    f"/api/v1/integrations/{source_id}",
                    headers={"Authorization": "Bearer test-token"},
                )
            # Endpoint is now implemented - returns 404 for non-existent source
            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()

    def test_delete_integration_unauthorized(self, client, source_id):
        """Test deleting integration without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.delete(f"/api/v1/integrations/{source_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/integrations/{source_id}/status
    def test_get_integration_status_not_found(self, client, mock_user, source_id):
        """Test getting status for non-existent source returns 404."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_id_for_user = AsyncMock(return_value=None)
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    f"/api/v1/integrations/{source_id}/status",
                    headers={"Authorization": "Bearer test-token"},
                )
            # Endpoint is now implemented - returns 404 for non-existent source
            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()

    # POST /api/v1/integrations/{source_id}/sync
    def test_trigger_sync_not_found(self, client, mock_user, source_id):
        """Test triggering sync for non-existent source returns 404."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_id_for_user = AsyncMock(return_value=None)
                mock_repo.return_value = mock_repo_instance

                response = client.post(
                    f"/api/v1/integrations/{source_id}/sync",
                    headers={"Authorization": "Bearer test-token"},
                )
            # Endpoint is now implemented - returns 404 for non-existent source
            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()

    # POST /api/v1/integrations/manual-notes
    def test_add_manual_notes_success(self, client, mock_user):
        """Test adding manual notes."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_type = AsyncMock(return_value=None)
                mock_repo_instance.create_data_source = AsyncMock(
                    return_value=MagicMock(
                        id=uuid4(),
                        source_type="manual_notes",
                        last_sync_at=None,
                        sync_status="completed",
                        created_at=datetime.now(timezone.utc),
                        extraction_status=None,
                        extraction_error=None,
                        last_extraction_at=None,
                        items_extracted=None,
                    )
                )
                mock_repo.return_value = mock_repo_instance

                response = client.post(
                    "/api/v1/integrations/manual-notes",
                    json={"content": "These are my manual notes about something important."},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert "id" in data
            assert data["sourceType"] == "manual_notes"
        finally:
            app.dependency_overrides.clear()

    # POST /api/v1/integrations/linkedin/import
    def test_import_linkedin_success(self, client, mock_user):
        """Test importing LinkedIn data."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_type = AsyncMock(return_value=None)
                mock_repo_instance.create_data_source = AsyncMock(
                    return_value=MagicMock(
                        id=uuid4(),
                        source_type="linkedin_import",
                        last_sync_at=None,
                        sync_status="completed",
                        created_at=datetime.now(timezone.utc),
                        extraction_status=None,
                        extraction_error=None,
                        last_extraction_at=None,
                        items_extracted=None,
                    )
                )
                mock_repo.return_value = mock_repo_instance

                response = client.post(
                    "/api/v1/integrations/linkedin/import",
                    json={"content": "John Doe - Software Engineer at Acme Corp"},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert "id" in data
            assert data["sourceType"] == "linkedin_import"
        finally:
            app.dependency_overrides.clear()


class TestHealthEndpoint:
    """Tests for health check endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    def test_health_check(self, client):
        """Test health check endpoint returns 200."""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert data["status"] == "healthy"

    def test_health_check_no_auth_required(self, client):
        """Test health check doesn't require authentication."""
        response = client.get("/health")

        assert response.status_code == 200


class TestAPISchemas:
    """Tests for API schema validation."""

    def test_evidence_link_response_schema(self):
        """Test EvidenceLinkResponse schema."""
        from backend.api.v1.schemas.evidence import EvidenceLinkResponse

        # Verify schema exists and has expected fields
        assert hasattr(EvidenceLinkResponse, "model_fields")
        fields = EvidenceLinkResponse.model_fields
        assert "id" in fields
        assert "claim_type" in fields
        assert "confidence_score" in fields

    def test_evidence_verify_request_schema(self):
        """Test EvidenceVerifyRequest schema."""
        from backend.api.v1.schemas.evidence import EvidenceVerifyRequest

        # Create valid request
        request = EvidenceVerifyRequest(
            claim="Test claim",
            entity_ids=[uuid4(), uuid4()],
        )

        assert request.claim == "Test claim"
        assert len(request.entity_ids) == 2

    def test_evidence_verify_request_default_entities(self):
        """Test EvidenceVerifyRequest with default empty entities."""
        from backend.api.v1.schemas.evidence import EvidenceVerifyRequest

        request = EvidenceVerifyRequest(claim="Test claim")

        assert request.claim == "Test claim"
        assert request.entity_ids == []

    def test_entity_response_schema(self):
        """Test EntityResponse schema exists."""
        from backend.api.v1.schemas.entities import EntityResponse

        assert EntityResponse is not None
        assert hasattr(EntityResponse, "model_fields")

    def test_sync_schemas(self):
        """Test sync-related schemas."""
        from backend.api.v1.schemas.sync import (
            SyncTriggerRequest,
            SyncTriggerResponse,
            SourceSyncResult,
            SyncStatusResponse,
        )

        # SyncTriggerRequest
        request = SyncTriggerRequest()
        assert request.source_types is None

        request_with_types = SyncTriggerRequest(source_types=["google_gmail"])
        assert request_with_types.source_types == ["google_gmail"]

        # SourceSyncResult
        result = SourceSyncResult(
            source_type="google_calendar",
            success=True,
            items_synced=50,
        )
        assert result.source_type == "google_calendar"
        assert result.success is True
