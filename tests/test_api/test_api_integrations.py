"""Tests for data source integration API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.data_source import DataSource
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.db.session import get_db_session
from backend.config import get_settings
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
    def sample_data_sources(self, mock_user):
        """Create sample data sources."""
        return [
            DataSource(
                id=uuid4(),
                user_id=mock_user.id,
                source_type="google_gmail",
                sync_status="completed",
                last_sync_at=datetime.now(timezone.utc),
                credentials_encrypted=b"encrypted_credentials",
                created_at=datetime.now(timezone.utc),
                extraction_status="completed",
                items_extracted=10,
            ),
            DataSource(
                id=uuid4(),
                user_id=mock_user.id,
                source_type="google_calendar",
                sync_status="pending",
                credentials_encrypted=b"encrypted_credentials",
                created_at=datetime.now(timezone.utc),
                extraction_status="pending",
                items_extracted=0,
            ),
        ]

    # GET /api/v1/integrations (list)
    def test_list_integrations_success(self, client, mock_user, sample_data_sources):
        """Test successful listing of integrations."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_repo.count = AsyncMock(return_value=2)
                mock_repo.get_by_user = AsyncMock(return_value=sample_data_sources)
                MockRepo.return_value = mock_repo

                response = client.get(
                    "/api/v1/integrations",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            assert "items" in data
            assert "pagination" in data
            assert len(data["items"]) == 2

            # Check first item structure (uses camelCase due to serialization_alias)
            first_item = data["items"][0]
            assert "id" in first_item
            assert "sourceType" in first_item
            assert "syncStatus" in first_item
            assert "createdAt" in first_item
        finally:
            app.dependency_overrides.clear()

    def test_list_integrations_with_pagination(self, client, mock_user):
        """Test integration listing with pagination."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_repo.count = AsyncMock(return_value=50)
                mock_repo.get_by_user = AsyncMock(return_value=[])
                MockRepo.return_value = mock_repo

                response = client.get(
                    "/api/v1/integrations",
                    params={"page": 2, "page_size": 20},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert data["pagination"]["page"] == 2
            assert data["pagination"]["pageSize"] == 20
            assert data["pagination"]["total"] == 50
            assert data["pagination"]["hasMore"] is True
        finally:
            app.dependency_overrides.clear()

    def test_list_integrations_empty(self, client, mock_user):
        """Test listing when user has no integrations."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_repo.count = AsyncMock(return_value=0)
                mock_repo.get_by_user = AsyncMock(return_value=[])
                MockRepo.return_value = mock_repo

                response = client.get(
                    "/api/v1/integrations",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert len(data["items"]) == 0
            assert data["pagination"]["total"] == 0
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
    def test_get_google_auth_url_success(self, client, mock_user):
        """Test getting Google OAuth URL."""
        mock_settings = MagicMock()
        mock_settings.google_client_id = "test-client-id"
        mock_settings.google_client_secret = "test-secret"

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_settings] = lambda: mock_settings
        try:
            with patch("backend.api.v1.integrations_google.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                auth_service.generate_auth_url.return_value = (
                    "https://accounts.google.com/oauth?...",
                    "state-token",
                )
                mock_auth.return_value = auth_service

                response = client.get(
                    "/api/v1/integrations/google/auth-url",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert "authUrl" in data
            assert data["authUrl"].startswith("https://accounts.google.com/oauth")
        finally:
            app.dependency_overrides.clear()

    def test_get_google_auth_url_with_services(self, client, mock_user):
        """Test getting auth URL with specific services."""
        mock_settings = MagicMock()
        mock_settings.google_client_id = "test-client-id"
        mock_settings.google_client_secret = "test-secret"

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_settings] = lambda: mock_settings
        try:
            with patch("backend.api.v1.integrations_google.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                auth_service.generate_auth_url.return_value = (
                    "https://accounts.google.com/oauth?...",
                    "state-token",
                )
                mock_auth.return_value = auth_service

                response = client.get(
                    "/api/v1/integrations/google/auth-url",
                    params={"services": ["gmail", "calendar"]},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_get_google_auth_url_not_configured(self, client, mock_user):
        """Test getting auth URL when Google OAuth is not configured."""
        mock_settings = MagicMock()
        mock_settings.google_client_id = None
        mock_settings.google_client_secret = None

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_settings] = lambda: mock_settings
        try:
            response = client.get(
                "/api/v1/integrations/google/auth-url",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 503
            data = response.json()
            # New standardized error format
            assert data["error"] == "service_unavailable"
            assert "not configured" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/integrations/google/callback
    def test_google_oauth_callback_success(self, client, mock_user):
        """Test successful Google OAuth callback."""
        mock_settings = MagicMock()

        app.dependency_overrides[get_settings] = lambda: mock_settings
        try:
            with patch("backend.api.v1.integrations_google.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                auth_service.exchange_code.return_value = (
                    {"user_id": str(mock_user.id), "services": ["gmail"]},
                    MagicMock(),  # credentials
                )
                auth_service.encrypt_credentials.return_value = b"encrypted"
                auth_service.get_callback_redirect_url.return_value = "http://app.com/success"
                mock_auth.return_value = auth_service

                with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                    mock_repo = MagicMock()
                    mock_repo.get_by_type = AsyncMock(return_value=None)
                    mock_repo.create_data_source = AsyncMock(return_value=MagicMock())
                    MockRepo.return_value = mock_repo

                    with patch("backend.api.v1.integrations_google.trigger_background_sync") as mock_sync:
                        mock_sync.return_value = None  # async function

                        response = client.get(
                            "/api/v1/integrations/google/callback",
                            params={"code": "auth-code", "state": "state-token"},
                            follow_redirects=False,
                        )

                        # Verify background sync was triggered
                        mock_sync.assert_called_once()

            assert response.status_code == 307  # Redirect
            assert response.headers["location"] == "http://app.com/success"
        finally:
            app.dependency_overrides.clear()

    def test_google_oauth_callback_updates_existing_source(self, client, mock_user):
        """Test callback updates existing data source."""
        mock_settings = MagicMock()

        existing_source = DataSource(
            id=uuid4(),
            user_id=mock_user.id,
            source_type="google_gmail",
            credentials_encrypted=b"old_encrypted",
            sync_status="error",
        )

        app.dependency_overrides[get_settings] = lambda: mock_settings
        try:
            with patch("backend.api.v1.integrations_google.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                auth_service.exchange_code.return_value = (
                    {"user_id": str(mock_user.id), "services": ["gmail"]},
                    MagicMock(),
                )
                auth_service.encrypt_credentials.return_value = b"new_encrypted"
                auth_service.get_callback_redirect_url.return_value = "http://app.com/success"
                mock_auth.return_value = auth_service

                with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                    mock_repo = MagicMock()
                    mock_repo.get_by_type = AsyncMock(return_value=existing_source)
                    mock_repo.update_credentials = AsyncMock()
                    MockRepo.return_value = mock_repo

                    with patch("backend.api.v1.integrations_google.trigger_background_sync") as mock_sync:
                        mock_sync.return_value = None

                        response = client.get(
                            "/api/v1/integrations/google/callback",
                            params={"code": "auth-code", "state": "state-token"},
                            follow_redirects=False,
                        )

            assert response.status_code == 307
            # Verify update_credentials was called
            mock_repo.update_credentials.assert_called_once()
        finally:
            app.dependency_overrides.clear()

    def test_google_oauth_callback_triggers_background_sync(self, client, mock_user):
        """Test that OAuth callback triggers background sync with correct source types."""
        mock_settings = MagicMock()

        app.dependency_overrides[get_settings] = lambda: mock_settings
        try:
            with patch("backend.api.v1.integrations_google.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                # Test with multiple services
                auth_service.exchange_code.return_value = (
                    {"user_id": str(mock_user.id), "services": ["gmail", "calendar", "contacts"]},
                    MagicMock(),
                )
                auth_service.encrypt_credentials.return_value = b"encrypted"
                auth_service.get_callback_redirect_url.return_value = "http://app.com/success"
                mock_auth.return_value = auth_service

                with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                    mock_repo = MagicMock()
                    mock_repo.get_by_type = AsyncMock(return_value=None)
                    mock_repo.create_data_source = AsyncMock(return_value=MagicMock())
                    MockRepo.return_value = mock_repo

                    with patch("backend.api.v1.integrations_google.trigger_background_sync") as mock_sync:
                        mock_sync.return_value = None

                        response = client.get(
                            "/api/v1/integrations/google/callback",
                            params={"code": "auth-code", "state": "state-token"},
                            follow_redirects=False,
                        )

                        # Verify background sync was called with correct source types
                        mock_sync.assert_called_once()
                        call_kwargs = mock_sync.call_args[1]
                        assert call_kwargs["user_id"] == mock_user.id
                        assert set(call_kwargs["source_types"]) == {
                            "google_gmail",
                            "google_calendar",
                            "google_contacts",
                        }

            assert response.status_code == 307
        finally:
            app.dependency_overrides.clear()

    def test_google_oauth_callback_invalid_state(self, client):
        """Test callback with invalid state parameter."""
        mock_settings = MagicMock()

        app.dependency_overrides[get_settings] = lambda: mock_settings
        try:
            with patch("backend.api.v1.integrations_google.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                auth_service.exchange_code.side_effect = ValueError("Invalid state")
                auth_service.get_callback_redirect_url.return_value = "http://app.com/error"
                mock_auth.return_value = auth_service

                response = client.get(
                    "/api/v1/integrations/google/callback",
                    params={"code": "auth-code", "state": "invalid-state"},
                    follow_redirects=False,
                )

            assert response.status_code == 307
            assert "error" in response.headers["location"]
        finally:
            app.dependency_overrides.clear()

    def test_google_oauth_callback_exchange_error(self, client):
        """Test callback when code exchange fails."""
        mock_settings = MagicMock()

        app.dependency_overrides[get_settings] = lambda: mock_settings
        try:
            with patch("backend.api.v1.integrations_google.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                auth_service.exchange_code.side_effect = Exception("Exchange failed")
                auth_service.get_callback_redirect_url.return_value = "http://app.com/error"
                mock_auth.return_value = auth_service

                response = client.get(
                    "/api/v1/integrations/google/callback",
                    params={"code": "bad-code", "state": "state-token"},
                    follow_redirects=False,
                )

            assert response.status_code == 307
            assert "error" in response.headers["location"]
        finally:
            app.dependency_overrides.clear()

    def test_google_oauth_callback_missing_params(self, client):
        """Test callback without required parameters."""
        response = client.get(
            "/api/v1/integrations/google/callback",
            params={},  # Missing code and state
        )

        # FastAPI validation should reject missing required params
        assert response.status_code == 422


class TestDataSourceResponse:
    """Tests for DataSourceResponse schema."""

    def test_data_source_response_serialization(self):
        """Test DataSourceResponse serializes correctly."""
        from backend.api.v1.integrations import DataSourceResponse

        source = DataSourceResponse(
            id=uuid4(),
            source_type="google_gmail",
            last_sync_at=datetime.now(timezone.utc),
            sync_status="completed",
            created_at=datetime.now(timezone.utc),
        )

        # model_dump() by default doesn't use aliases
        data = source.model_dump()
        assert "source_type" in data
        assert "last_sync_at" in data
        assert "sync_status" in data
        assert "created_at" in data

        # model_dump(by_alias=True) uses aliases
        data_aliased = source.model_dump(by_alias=True)
        assert "sourceType" in data_aliased
        assert "lastSyncAt" in data_aliased
        assert "syncStatus" in data_aliased
        assert "createdAt" in data_aliased

    def test_data_source_response_null_last_sync(self):
        """Test DataSourceResponse with null last_sync_at."""
        from backend.api.v1.integrations import DataSourceResponse

        source = DataSourceResponse(
            id=uuid4(),
            source_type="google_gmail",
            last_sync_at=None,
            sync_status="pending",
            created_at=datetime.now(timezone.utc),
        )

        data = source.model_dump()
        assert data["last_sync_at"] is None
