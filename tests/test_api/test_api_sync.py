"""Tests for sync management API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.db.models.data_source import DataSource
from backend.db.models.user import User
from backend.main import app
from backend.services.sync_worker import SyncResult


class TestSyncEndpoints:
    """Tests for /api/v1/sync endpoints."""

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
    def sample_data_sources(self, mock_user):
        """Create sample data sources."""
        return [
            DataSource(
                id=uuid4(),
                user_id=mock_user.id,
                source_type="google_gmail",
                sync_status="completed",
                last_sync_at=datetime.now(timezone.utc),
                credentials_encrypted=b"encrypted",
                created_at=datetime.now(timezone.utc),
            ),
            DataSource(
                id=uuid4(),
                user_id=mock_user.id,
                source_type="google_calendar",
                sync_status="pending",
                credentials_encrypted=b"encrypted",
                created_at=datetime.now(timezone.utc),
            ),
        ]

    # POST /api/v1/sync (trigger)
    @pytest.mark.asyncio
    async def test_trigger_sync_success(self, client, mock_user):
        """Test successful sync trigger."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                with patch("backend.api.v1.sync.get_sync_worker") as mock_get_worker:
                    # Mock sync worker
                    worker = MagicMock()
                    worker.sync_user_sources = AsyncMock(return_value=[
                        SyncResult(
                            source_type="google_gmail",
                            success=True,
                            items_synced=25,
                            error=None,
                        ),
                        SyncResult(
                            source_type="google_calendar",
                            success=True,
                            items_synced=10,
                            error=None,
                        ),
                    ])
                    mock_get_worker.return_value = worker

                    response = client.post(
                        "/api/v1/sync",
                        headers={"Authorization": "Bearer test-token"},
                    )

        assert response.status_code == 200
        data = response.json()

        assert "message" in data
        assert "sourcesSynced" in data
        assert "results" in data
        assert data["sourcesSynced"] == 2
        assert len(data["results"]) == 2

        # Check first result
        first_result = data["results"][0]
        assert first_result["sourceType"] == "google_gmail"
        assert first_result["success"] is True
        assert first_result["itemsSynced"] == 25
        assert first_result["error"] is None

    @pytest.mark.asyncio
    async def test_trigger_sync_with_source_types(self, client, mock_user):
        """Test sync trigger with specific source types."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                with patch("backend.api.v1.sync.get_sync_worker") as mock_get_worker:
                    worker = MagicMock()
                    worker.sync_user_sources = AsyncMock(return_value=[
                        SyncResult(
                            source_type="google_gmail",
                            success=True,
                            items_synced=15,
                            error=None,
                        ),
                    ])
                    mock_get_worker.return_value = worker

                    response = client.post(
                        "/api/v1/sync",
                        json={"sourceTypes": ["google_gmail"]},
                        headers={"Authorization": "Bearer test-token"},
                    )

        assert response.status_code == 200
        data = response.json()
        assert data["sourcesSynced"] == 1

        # Verify worker was called with correct source types
        worker.sync_user_sources.assert_called_once()
        call_kwargs = worker.sync_user_sources.call_args[1]
        assert call_kwargs["source_types"] == ["google_gmail"]

    @pytest.mark.asyncio
    async def test_trigger_sync_invalid_source_type(self, client, mock_user):
        """Test sync trigger with invalid source type."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                response = client.post(
                    "/api/v1/sync",
                    json={"sourceTypes": ["invalid_source"]},
                    headers={"Authorization": "Bearer test-token"},
                )

        assert response.status_code == 400
        data = response.json()
        assert "invalid" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_trigger_sync_partial_failure(self, client, mock_user):
        """Test sync with some sources failing."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                with patch("backend.api.v1.sync.get_sync_worker") as mock_get_worker:
                    worker = MagicMock()
                    worker.sync_user_sources = AsyncMock(return_value=[
                        SyncResult(
                            source_type="google_gmail",
                            success=True,
                            items_synced=20,
                            error=None,
                        ),
                        SyncResult(
                            source_type="google_calendar",
                            success=False,
                            items_synced=0,
                            error="API rate limit exceeded",
                        ),
                    ])
                    mock_get_worker.return_value = worker

                    response = client.post(
                        "/api/v1/sync",
                        headers={"Authorization": "Bearer test-token"},
                    )

        assert response.status_code == 200
        data = response.json()

        # Message should indicate partial success
        assert "1/2" in data["message"]

        # Check failed result
        failed_result = next(r for r in data["results"] if not r["success"])
        assert failed_result["sourceType"] == "google_calendar"
        assert failed_result["error"] == "API rate limit exceeded"
        assert failed_result["itemsSynced"] == 0

    @pytest.mark.asyncio
    async def test_trigger_sync_no_sources(self, client, mock_user):
        """Test sync with no connected sources."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                with patch("backend.api.v1.sync.get_sync_worker") as mock_get_worker:
                    worker = MagicMock()
                    worker.sync_user_sources = AsyncMock(return_value=[])
                    mock_get_worker.return_value = worker

                    response = client.post(
                        "/api/v1/sync",
                        headers={"Authorization": "Bearer test-token"},
                    )

        assert response.status_code == 200
        data = response.json()
        assert "no connected sources" in data["message"].lower()
        assert data["sourcesSynced"] == 0

    @pytest.mark.asyncio
    async def test_trigger_sync_worker_error(self, client, mock_user):
        """Test handling of sync worker errors."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                with patch("backend.api.v1.sync.get_sync_worker") as mock_get_worker:
                    worker = MagicMock()
                    worker.sync_user_sources = AsyncMock(
                        side_effect=Exception("Worker crashed")
                    )
                    mock_get_worker.return_value = worker

                    response = client.post(
                        "/api/v1/sync",
                        headers={"Authorization": "Bearer test-token"},
                    )

        assert response.status_code == 500
        data = response.json()
        assert "sync failed" in data["detail"].lower()

    def test_trigger_sync_unauthorized(self, client):
        """Test sync trigger without authentication."""
        from backend.core.exceptions import AuthenticationError

        with patch(
            "backend.dependencies.get_current_user",
            side_effect=AuthenticationError("No token"),
        ):
            response = client.post("/api/v1/sync")

        assert response.status_code == 401

    # GET /api/v1/sync/status
    @pytest.mark.asyncio
    async def test_get_sync_status_success(self, client, mock_user, sample_data_sources):
        """Test successful sync status retrieval."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                # Mock query result
                result = MagicMock()
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = sample_data_sources
                result.scalars.return_value = scalars_mock
                mock_session.execute = AsyncMock(return_value=result)

                response = client.get(
                    "/api/v1/sync/status",
                    headers={"Authorization": "Bearer test-token"},
                )

        assert response.status_code == 200
        data = response.json()

        assert "sources" in data
        assert "totalSources" in data
        assert "sourcesSynced" in data
        assert "sourcesPending" in data
        assert "sourcesError" in data

        assert data["totalSources"] == 2
        assert data["sourcesSynced"] == 1  # One completed
        assert data["sourcesPending"] == 1  # One pending

        # Check source details
        assert len(data["sources"]) == 2
        first_source = data["sources"][0]
        assert "sourceType" in first_source
        assert "syncStatus" in first_source
        assert "lastSyncAt" in first_source

    @pytest.mark.asyncio
    async def test_get_sync_status_with_errors(self, client, mock_user):
        """Test sync status with error sources."""
        error_source = DataSource(
            id=uuid4(),
            user_id=mock_user.id,
            source_type="google_gmail",
            sync_status="error",
            sync_error="Authentication failed",
            credentials_encrypted=b"encrypted",
            created_at=datetime.now(timezone.utc),
        )

        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                result = MagicMock()
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = [error_source]
                result.scalars.return_value = scalars_mock
                mock_session.execute = AsyncMock(return_value=result)

                response = client.get(
                    "/api/v1/sync/status",
                    headers={"Authorization": "Bearer test-token"},
                )

        assert response.status_code == 200
        data = response.json()

        assert data["sourcesError"] == 1
        error_result = data["sources"][0]
        assert error_result["syncStatus"] == "error"
        assert error_result["syncError"] == "Authentication failed"

    @pytest.mark.asyncio
    async def test_get_sync_status_no_sources(self, client, mock_user):
        """Test sync status with no connected sources."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                result = MagicMock()
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = []
                result.scalars.return_value = scalars_mock
                mock_session.execute = AsyncMock(return_value=result)

                response = client.get(
                    "/api/v1/sync/status",
                    headers={"Authorization": "Bearer test-token"},
                )

        assert response.status_code == 200
        data = response.json()
        assert data["totalSources"] == 0
        assert len(data["sources"]) == 0

    def test_get_sync_status_unauthorized(self, client):
        """Test getting sync status without authentication."""
        from backend.core.exceptions import AuthenticationError

        with patch(
            "backend.dependencies.get_current_user",
            side_effect=AuthenticationError("No token"),
        ):
            response = client.get("/api/v1/sync/status")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_sync_status_logs_metrics(self, client, mock_user, sample_data_sources):
        """Test that sync status logs metrics."""
        with patch("backend.dependencies.get_current_user", return_value=mock_user):
            with patch("backend.api.v1.sync.get_db_session") as mock_get_db:
                mock_session = AsyncMock()
                mock_get_db.return_value = mock_session

                result = MagicMock()
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = sample_data_sources
                result.scalars.return_value = scalars_mock
                mock_session.execute = AsyncMock(return_value=result)

                with patch("backend.api.v1.sync.logger") as mock_logger:
                    response = client.get(
                        "/api/v1/sync/status",
                        headers={"Authorization": "Bearer test-token"},
                    )

                    assert response.status_code == 200

                    # Verify logger was called with metrics
                    mock_logger.info.assert_called_once()
                    call_args = mock_logger.info.call_args
                    assert "Sync status retrieved" in call_args[0][0]
                    assert call_args[1]["total_sources"] == 2


class TestSyncSchemas:
    """Tests for sync request/response schemas."""

    def test_sync_trigger_request_optional_source_types(self):
        """Test SyncTriggerRequest with optional source types."""
        from backend.api.v1.schemas.sync import SyncTriggerRequest

        # Should work with None
        request1 = SyncTriggerRequest()
        assert request1.source_types is None

        # Should work with list
        request2 = SyncTriggerRequest(source_types=["google_gmail"])
        assert request2.source_types == ["google_gmail"]

    def test_sync_result_schema(self):
        """Test SourceSyncResult schema."""
        from backend.api.v1.schemas.sync import SourceSyncResult

        result = SourceSyncResult(
            source_type="google_gmail",
            success=True,
            items_synced=50,
            error=None,
        )

        data = result.model_dump(by_alias=True)
        assert data["sourceType"] == "google_gmail"
        assert data["itemsSynced"] == 50

    def test_source_status_response_schema(self):
        """Test SourceStatusResponse schema."""
        from backend.api.v1.schemas.sync import SourceStatusResponse

        status = SourceStatusResponse(
            source_type="google_calendar",
            sync_status="completed",
            last_sync_at=datetime.now(timezone.utc),
            sync_error=None,
        )

        data = status.model_dump(by_alias=True)
        assert data["sourceType"] == "google_calendar"
        assert data["syncStatus"] == "completed"
