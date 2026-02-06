"""Tests for sync management API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.data_source import DataSource
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.main import app
from backend.services.sync import SyncResult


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


class TestSyncEndpoints:
    """Tests for /api/v1/sync endpoints."""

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
    def test_trigger_sync_success(self, client, mock_user):
        """Test successful sync trigger."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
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
                    json={},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            assert "message" in data
            assert "sources_synced" in data
            assert "results" in data
            assert data["sources_synced"] == 2
            assert len(data["results"]) == 2

            # Check first result
            first_result = data["results"][0]
            assert first_result["source_type"] == "google_gmail"
            assert first_result["success"] is True
            assert first_result["items_synced"] == 25
            assert first_result["error"] is None
        finally:
            app.dependency_overrides.clear()

    def test_trigger_sync_with_source_types(self, client, mock_user):
        """Test sync trigger with specific source types."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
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
                    json={"source_types": ["google_gmail"]},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert data["sources_synced"] == 1

            # Verify worker was called with correct source types
            worker.sync_user_sources.assert_called_once()
            call_kwargs = worker.sync_user_sources.call_args[1]
            assert call_kwargs["source_types"] == ["google_gmail"]
        finally:
            app.dependency_overrides.clear()

    def test_trigger_sync_invalid_source_type(self, client, mock_user):
        """Test sync trigger with invalid source type."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            response = client.post(
                "/api/v1/sync",
                json={"source_types": ["invalid_source"]},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 400
            data = response.json()
            # New standardized error format
            assert data["error"] == "bad_request"
            assert "invalid" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_trigger_sync_partial_failure(self, client, mock_user):
        """Test sync with some sources failing."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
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
                    json={},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            # Message should indicate partial success
            assert "1/2" in data["message"]

            # Check failed result
            failed_result = next(r for r in data["results"] if not r["success"])
            assert failed_result["source_type"] == "google_calendar"
            assert failed_result["error"] == "API rate limit exceeded"
            assert failed_result["items_synced"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_trigger_sync_no_sources(self, client, mock_user):
        """Test sync with no connected sources."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.api.v1.sync.get_sync_worker") as mock_get_worker:
                worker = MagicMock()
                worker.sync_user_sources = AsyncMock(return_value=[])
                mock_get_worker.return_value = worker

                response = client.post(
                    "/api/v1/sync",
                    json={},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert "no connected sources" in data["message"].lower()
            assert data["sources_synced"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_trigger_sync_worker_error(self, client, mock_user):
        """Test handling of sync worker errors."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.api.v1.sync.get_sync_worker") as mock_get_worker:
                worker = MagicMock()
                worker.sync_user_sources = AsyncMock(
                    side_effect=Exception("Worker crashed")
                )
                mock_get_worker.return_value = worker

                response = client.post(
                    "/api/v1/sync",
                    json={},
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 500
            data = response.json()
            # New standardized error format
            assert data["error"] == "internal_error"
            assert "sync failed" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_trigger_sync_unauthorized(self, client):
        """Test sync trigger without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post("/api/v1/sync", json={})
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # GET /api/v1/sync/status
    def test_get_sync_status_success(self, client, mock_user, sample_data_sources):
        """Test successful sync status retrieval."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=sample_data_sources)
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    "/api/v1/sync/status",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            assert "sources" in data
            assert "total_sources" in data
            assert "sources_synced" in data
            assert "sources_pending" in data
            assert "sources_error" in data

            assert data["total_sources"] == 2
            assert data["sources_synced"] == 1  # One completed
            assert data["sources_pending"] == 1  # One pending

            # Check source details
            assert len(data["sources"]) == 2
            first_source = data["sources"][0]
            assert "source_type" in first_source
            assert "sync_status" in first_source
            assert "last_sync_at" in first_source
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_status_with_errors(self, client, mock_user):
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

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=[error_source])
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    "/api/v1/sync/status",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            assert data["sources_error"] == 1
            error_result = data["sources"][0]
            assert error_result["sync_status"] == "error"
            assert error_result["sync_error"] == "Authentication failed"
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_status_no_sources(self, client, mock_user):
        """Test sync status with no connected sources."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=[])
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    "/api/v1/sync/status",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()
            assert data["total_sources"] == 0
            assert len(data["sources"]) == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_status_unauthorized(self, client):
        """Test getting sync status without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/sync/status")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_status_logs_metrics(self, client, mock_user, sample_data_sources):
        """Test that sync status logs metrics."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=sample_data_sources)
                mock_repo.return_value = mock_repo_instance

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
        finally:
            app.dependency_overrides.clear()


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

        data = result.model_dump()
        assert data["source_type"] == "google_gmail"
        assert data["items_synced"] == 50

    def test_source_status_response_schema(self):
        """Test SourceStatusResponse schema."""
        from backend.api.v1.schemas.sync import SourceStatusResponse

        status = SourceStatusResponse(
            source_type="google_calendar",
            sync_status="completed",
            last_sync_at=datetime.now(timezone.utc),
            sync_error=None,
        )

        data = status.model_dump()
        assert data["source_type"] == "google_calendar"
        assert data["sync_status"] == "completed"

    def test_sync_progress_response_schema(self):
        """Test SyncProgressResponse schema."""
        from backend.api.v1.schemas.sync import SyncProgressResponse

        # Test with all complete
        progress = SyncProgressResponse(
            allComplete=True,
            sourcesPending=0,
            sourcesSyncing=0,
            sourcesCompleted=3,
            sourcesError=0,
        )

        data = progress.model_dump()
        assert data["allComplete"] is True
        assert data["sourcesPending"] == 0
        assert data["sourcesSyncing"] == 0
        assert data["sourcesCompleted"] == 3
        assert data["sourcesError"] == 0

        # Test with in progress
        progress2 = SyncProgressResponse(
            allComplete=False,
            sourcesPending=1,
            sourcesSyncing=2,
            sourcesCompleted=1,
            sourcesError=0,
        )

        data2 = progress2.model_dump()
        assert data2["allComplete"] is False
        assert data2["sourcesPending"] == 1
        assert data2["sourcesSyncing"] == 2


class TestSyncProgressEndpoint:
    """Tests for /api/v1/sync/progress endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_get_sync_progress_all_complete(self, client, mock_user):
        """Test progress endpoint when all sources are complete."""
        completed_sources = [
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
                sync_status="completed",
                last_sync_at=datetime.now(timezone.utc),
                credentials_encrypted=b"encrypted",
                created_at=datetime.now(timezone.utc),
            ),
        ]

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=completed_sources)
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    "/api/v1/sync/progress",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            assert data["allComplete"] is True
            assert data["sourcesPending"] == 0
            assert data["sourcesSyncing"] == 0
            assert data["sourcesCompleted"] == 2
            assert data["sourcesError"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_progress_in_progress(self, client, mock_user):
        """Test progress endpoint when sync is in progress."""
        mixed_sources = [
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
                sync_status="syncing",
                credentials_encrypted=b"encrypted",
                created_at=datetime.now(timezone.utc),
            ),
            DataSource(
                id=uuid4(),
                user_id=mock_user.id,
                source_type="google_contacts",
                sync_status="pending",
                credentials_encrypted=b"encrypted",
                created_at=datetime.now(timezone.utc),
            ),
        ]

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=mixed_sources)
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    "/api/v1/sync/progress",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            assert data["allComplete"] is False
            assert data["sourcesPending"] == 1
            assert data["sourcesSyncing"] == 1
            assert data["sourcesCompleted"] == 1
            assert data["sourcesError"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_progress_with_errors(self, client, mock_user):
        """Test progress endpoint when some sources have errors."""
        sources_with_error = [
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
                sync_status="error",
                sync_error="API rate limit exceeded",
                credentials_encrypted=b"encrypted",
                created_at=datetime.now(timezone.utc),
            ),
        ]

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=sources_with_error)
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    "/api/v1/sync/progress",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            # allComplete is True because no pending/syncing sources remain
            assert data["allComplete"] is True
            assert data["sourcesPending"] == 0
            assert data["sourcesSyncing"] == 0
            assert data["sourcesCompleted"] == 1
            assert data["sourcesError"] == 1
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_progress_no_sources(self, client, mock_user):
        """Test progress endpoint with no connected sources."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=[])
                mock_repo.return_value = mock_repo_instance

                response = client.get(
                    "/api/v1/sync/progress",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            # allComplete is True because no pending/syncing sources
            assert data["allComplete"] is True
            assert data["sourcesPending"] == 0
            assert data["sourcesSyncing"] == 0
            assert data["sourcesCompleted"] == 0
            assert data["sourcesError"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_progress_unauthorized(self, client):
        """Test progress endpoint without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/sync/progress")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_sync_progress_logs_metrics(self, client, mock_user):
        """Test that progress endpoint logs metrics."""
        completed_sources = [
            DataSource(
                id=uuid4(),
                user_id=mock_user.id,
                source_type="google_gmail",
                sync_status="completed",
                last_sync_at=datetime.now(timezone.utc),
                credentials_encrypted=b"encrypted",
                created_at=datetime.now(timezone.utc),
            ),
        ]

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_all_for_user = AsyncMock(return_value=completed_sources)
                mock_repo.return_value = mock_repo_instance

                with patch("backend.api.v1.sync.logger") as mock_logger:
                    response = client.get(
                        "/api/v1/sync/progress",
                        headers={"Authorization": "Bearer test-token"},
                    )

                    assert response.status_code == 200

                    # Verify logger was called with metrics
                    mock_logger.info.assert_called_once()
                    call_args = mock_logger.info.call_args
                    assert "Sync progress retrieved" in call_args[0][0]
                    assert call_args[1]["all_complete"] is True
                    assert call_args[1]["completed"] == 1
        finally:
            app.dependency_overrides.clear()


class TestRetryExtractionEndpoint:
    """Tests for POST /api/v1/sync/retry-extraction/{source_id} endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_retry_extraction_success(self, client, mock_user):
        """Test successful extraction retry."""
        source_id = uuid4()
        error_source = DataSource(
            id=source_id,
            user_id=mock_user.id,
            source_type="google_gmail",
            sync_status="completed",
            extraction_status="error",
            extraction_error="Neo4j connection failed",
            credentials_encrypted=b"encrypted",
            created_at=datetime.now(timezone.utc),
        )

        # Mock db session that handles both repo calls and direct execute
        mock_db = MagicMock()
        mock_update_result = MagicMock()
        mock_update_result.rowcount = 1
        mock_db.execute = AsyncMock(return_value=mock_update_result)
        mock_db.commit = AsyncMock()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db_session] = lambda: mock_db
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo, \
                 patch("backend.api.v1.sync.trigger_background_sync", new_callable=AsyncMock):
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_id_for_user = AsyncMock(return_value=error_source)
                mock_repo.return_value = mock_repo_instance

                response = client.post(
                    f"/api/v1/sync/retry-extraction/{source_id}",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 200
            data = response.json()

            assert data["status"] == "queued_for_retry"
            assert data["source_id"] == str(source_id)
            assert data["source_type"] == "google_gmail"
        finally:
            app.dependency_overrides.clear()

    def test_retry_extraction_source_not_found(self, client, mock_user):
        """Test retry extraction when source doesn't exist or belongs to another user."""
        source_id = uuid4()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_id_for_user = AsyncMock(return_value=None)
                mock_repo.return_value = mock_repo_instance

                response = client.post(
                    f"/api/v1/sync/retry-extraction/{source_id}",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 404
            data = response.json()
            assert data["error"] == "not_found"
            assert "not found" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_retry_extraction_not_in_error_state(self, client, mock_user):
        """Test retry extraction when extraction is not in error state."""
        source_id = uuid4()
        completed_source = DataSource(
            id=source_id,
            user_id=mock_user.id,
            source_type="google_gmail",
            sync_status="completed",
            extraction_status="completed",
            credentials_encrypted=b"encrypted",
            created_at=datetime.now(timezone.utc),
        )

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_id_for_user = AsyncMock(return_value=completed_source)
                mock_repo.return_value = mock_repo_instance

                response = client.post(
                    f"/api/v1/sync/retry-extraction/{source_id}",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 400
            data = response.json()
            assert data["error"] == "bad_request"
            assert "not in error state" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_retry_extraction_pending_state(self, client, mock_user):
        """Test retry extraction when extraction is in pending state."""
        source_id = uuid4()
        pending_source = DataSource(
            id=source_id,
            user_id=mock_user.id,
            source_type="google_calendar",
            sync_status="completed",
            extraction_status="pending",
            credentials_encrypted=b"encrypted",
            created_at=datetime.now(timezone.utc),
        )

        app.dependency_overrides[get_current_user] = lambda: mock_user
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo:
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_id_for_user = AsyncMock(return_value=pending_source)
                mock_repo.return_value = mock_repo_instance

                response = client.post(
                    f"/api/v1/sync/retry-extraction/{source_id}",
                    headers={"Authorization": "Bearer test-token"},
                )

            assert response.status_code == 400
            data = response.json()
            assert "not in error state" in data["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_retry_extraction_unauthorized(self, client):
        """Test retry extraction without authentication."""
        source_id = uuid4()
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(f"/api/v1/sync/retry-extraction/{source_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_retry_extraction_logs_action(self, client, mock_user):
        """Test that retry extraction logs the action."""
        source_id = uuid4()
        error_source = DataSource(
            id=source_id,
            user_id=mock_user.id,
            source_type="google_contacts",
            sync_status="completed",
            extraction_status="error",
            extraction_error="Storage timeout",
            credentials_encrypted=b"encrypted",
            created_at=datetime.now(timezone.utc),
        )

        # Mock db session that handles the atomic UPDATE
        mock_db = MagicMock()
        mock_update_result = MagicMock()
        mock_update_result.rowcount = 1
        mock_db.execute = AsyncMock(return_value=mock_update_result)
        mock_db.commit = AsyncMock()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db_session] = lambda: mock_db
        try:
            with patch("backend.db.repositories.DataSourceRepository") as mock_repo, \
                 patch("backend.api.v1.sync.trigger_background_sync", new_callable=AsyncMock):
                mock_repo_instance = MagicMock()
                mock_repo_instance.get_by_id_for_user = AsyncMock(return_value=error_source)
                mock_repo.return_value = mock_repo_instance

                with patch("backend.api.v1.sync.logger") as mock_logger:
                    response = client.post(
                        f"/api/v1/sync/retry-extraction/{source_id}",
                        headers={"Authorization": "Bearer test-token"},
                    )

                    assert response.status_code == 200

                    # Verify logger was called with retry info
                    mock_logger.info.assert_called_once()
                    call_args = mock_logger.info.call_args
                    assert "Manual extraction retry triggered" in call_args[0][0]
                    assert call_args[1]["source_id"] == str(source_id)
                    assert call_args[1]["source_type"] == "google_contacts"
        finally:
            app.dependency_overrides.clear()


class TestRetryExtractionResponseSchema:
    """Tests for RetryExtractionResponse schema."""

    def test_retry_extraction_response_schema(self):
        """Test RetryExtractionResponse schema."""
        from backend.api.v1.schemas.sync import RetryExtractionResponse

        response = RetryExtractionResponse(
            status="queued_for_retry",
            source_id="abc-123",
            source_type="google_gmail",
        )

        data = response.model_dump()
        assert data["status"] == "queued_for_retry"
        assert data["source_id"] == "abc-123"
        assert data["source_type"] == "google_gmail"
