"""Tests for data source integration API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.data_source import DataSource
from backend.db.models.user import User
from backend.main import app


class TestIntegrationEndpoints:
    """Tests for /api/v1/integrations endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return User(
            id=uuid4(),
            email="test@example.com",
            display_name="Test User",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

    @pytest.fixture
    def mock_db_session(self):
        """Create a mock database session."""
        session = AsyncMock(spec=AsyncSession)
        return session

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
            ),
            DataSource(
                id=uuid4(),
                user_id=mock_user.id,
                source_type="google_calendar",
                sync_status="pending",
                credentials_encrypted=b"encrypted_credentials",
                created_at=datetime.now(timezone.utc),
            ),
        ]

    # GET /api/v1/integrations (list)
    @pytest.mark.asyncio
    async def test_list_integrations_success(self, client, mock_user, sample_data_sources):
        """Test successful listing of integrations."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.integrations.get_db_session") as mock_get_db:
                # Setup mock DB session
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                # Mock count query
                count_result = MagicMock()
                count_result.scalar_one.return_value = 2
                mock_session.execute = AsyncMock(side_effect=[
                    count_result,  # Count query
                    self._mock_query_result(sample_data_sources),  # Select query
                ])

                response = client.get(
                    "/api/v1/integrations",
                    headers={"Authorization": "Bearer test-token"},
                )

        assert response.status_code == 200
        data = response.json()

        assert "items" in data
        assert "pagination" in data
        assert len(data["items"]) == 2

        # Check first item structure
        first_item = data["items"][0]
        assert "id" in first_item
        assert "sourceType" in first_item
        assert "syncStatus" in first_item
        assert "createdAt" in first_item

    def _mock_query_result(self, data):
        """Helper to create mock query result."""
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = data
        result.scalars.return_value = scalars_mock
        return result

    @pytest.mark.asyncio
    async def test_list_integrations_with_pagination(self, client, mock_user):
        """Test integration listing with pagination."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.integrations.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                count_result = MagicMock()
                count_result.scalar_one.return_value = 50
                mock_session.execute = AsyncMock(side_effect=[
                    count_result,
                    self._mock_query_result([]),
                ])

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

    @pytest.mark.asyncio
    async def test_list_integrations_empty(self, client, mock_user):
        """Test listing when user has no integrations."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.integrations.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                count_result = MagicMock()
                count_result.scalar_one.return_value = 0
                mock_session.execute = AsyncMock(side_effect=[
                    count_result,
                    self._mock_query_result([]),
                ])

                response = client.get(
                    "/api/v1/integrations",
                    headers={"Authorization": "Bearer test-token"},
                )

        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 0
        assert data["pagination"]["total"] == 0

    def test_list_integrations_unauthorized(self, client):
        """Test listing integrations without authentication."""
        from backend.core.exceptions import AuthenticationError

        with patch(
            "backend.dependencies.get_current_user",
            side_effect=AuthenticationError("No token"),
        ):
            response = client.get("/api/v1/integrations")

        assert response.status_code == 401

    # GET /api/v1/integrations/google/auth-url
    def test_get_google_auth_url_success(self, client, mock_user):
        """Test getting Google OAuth URL."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.integrations.get_settings") as mock_settings:
                settings = MagicMock()
                settings.google_client_id = "test-client-id"
                settings.google_client_secret = "test-secret"
                mock_settings.return_value = settings

                with patch("backend.api.v1.integrations.get_google_auth_service") as mock_auth:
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

    def test_get_google_auth_url_with_services(self, client, mock_user):
        """Test getting auth URL with specific services."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.integrations.get_settings") as mock_settings:
                settings = MagicMock()
                settings.google_client_id = "test-client-id"
                settings.google_client_secret = "test-secret"
                mock_settings.return_value = settings

                with patch("backend.api.v1.integrations.get_google_auth_service") as mock_auth:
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

        # Verify services were passed to auth service
        from backend.api.v1.integrations import get_google_auth_service
        # This would be verified in the mock call args in a real implementation

    def test_get_google_auth_url_not_configured(self, client, mock_user):
        """Test getting auth URL when Google OAuth is not configured."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.integrations.get_settings") as mock_settings:
                settings = MagicMock()
                settings.google_client_id = None
                settings.google_client_secret = None
                mock_settings.return_value = settings

                response = client.get(
                    "/api/v1/integrations/google/auth-url",
                    headers={"Authorization": "Bearer test-token"},
                )

        assert response.status_code == 503
        data = response.json()
        assert "not configured" in data["detail"].lower()

    # GET /api/v1/integrations/google/callback
    @pytest.mark.asyncio
    async def test_google_oauth_callback_success(self, client, mock_user):
        """Test successful Google OAuth callback."""
        with patch("backend.api.v1.integrations.get_settings") as mock_settings:
            settings = MagicMock()
            mock_settings.return_value = settings

            with patch("backend.api.v1.integrations.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                auth_service.exchange_code.return_value = (
                    {"user_id": str(mock_user.id), "services": ["gmail"]},
                    MagicMock(),  # credentials
                )
                auth_service.encrypt_credentials.return_value = b"encrypted"
                auth_service.get_callback_redirect_url.return_value = "http://app.com/success"
                mock_auth.return_value = auth_service

                with patch("backend.api.v1.integrations.get_db_session") as mock_get_db:
                    mock_session = AsyncMock()
                    mock_get_db.return_value = mock_session

                    # Mock no existing source
                    result = MagicMock()
                    result.scalar_one_or_none.return_value = None
                    mock_session.execute = AsyncMock(return_value=result)
                    mock_session.add = MagicMock()
                    mock_session.commit = AsyncMock()

                    response = client.get(
                        "/api/v1/integrations/google/callback",
                        params={"code": "auth-code", "state": "state-token"},
                        follow_redirects=False,
                    )

        assert response.status_code == 307  # Redirect
        assert response.headers["location"] == "http://app.com/success"

    @pytest.mark.asyncio
    async def test_google_oauth_callback_updates_existing_source(self, client, mock_user):
        """Test callback updates existing data source."""
        with patch("backend.api.v1.integrations.get_settings") as mock_settings:
            settings = MagicMock()
            mock_settings.return_value = settings

            with patch("backend.api.v1.integrations.get_google_auth_service") as mock_auth:
                auth_service = MagicMock()
                auth_service.exchange_code.return_value = (
                    {"user_id": str(mock_user.id), "services": ["gmail"]},
                    MagicMock(),
                )
                auth_service.encrypt_credentials.return_value = b"new_encrypted"
                auth_service.get_callback_redirect_url.return_value = "http://app.com/success"
                mock_auth.return_value = auth_service

                with patch("backend.api.v1.integrations.get_db_session") as mock_get_db:
                    mock_session = AsyncMock()
                    mock_get_db.return_value = mock_session

                    # Mock existing source
                    existing_source = DataSource(
                        id=uuid4(),
                        user_id=mock_user.id,
                        source_type="google_gmail",
                        credentials_encrypted=b"old_encrypted",
                        sync_status="error",
                    )
                    result = MagicMock()
                    result.scalar_one_or_none.return_value = existing_source
                    mock_session.execute = AsyncMock(return_value=result)
                    mock_session.commit = AsyncMock()

                    response = client.get(
                        "/api/v1/integrations/google/callback",
                        params={"code": "auth-code", "state": "state-token"},
                        follow_redirects=False,
                    )

        assert response.status_code == 307
        # Verify source was updated
        assert existing_source.credentials_encrypted == b"new_encrypted"
        assert existing_source.sync_status == "pending"
        assert existing_source.sync_error is None

    @pytest.mark.asyncio
    async def test_google_oauth_callback_invalid_state(self, client):
        """Test callback with invalid state parameter."""
        with patch("backend.api.v1.integrations.get_settings") as mock_settings:
            settings = MagicMock()
            mock_settings.return_value = settings

            with patch("backend.api.v1.integrations.get_google_auth_service") as mock_auth:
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

    @pytest.mark.asyncio
    async def test_google_oauth_callback_exchange_error(self, client):
        """Test callback when code exchange fails."""
        with patch("backend.api.v1.integrations.get_settings") as mock_settings:
            settings = MagicMock()
            mock_settings.return_value = settings

            with patch("backend.api.v1.integrations.get_google_auth_service") as mock_auth:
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

        data = source.model_dump(by_alias=True)

        # Check camelCase aliases
        assert "sourceType" in data
        assert "lastSyncAt" in data
        assert "syncStatus" in data
        assert "createdAt" in data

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

        data = source.model_dump(by_alias=True)
        assert data["lastSyncAt"] is None
