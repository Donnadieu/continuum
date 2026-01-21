"""Tests for export API endpoints."""

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.api.v1.export import MEMORY_TYPES, RAW_TYPES
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.main import app
from backend.storage.interface import StorageError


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


class TestExportSummaryEndpoint:
    """Tests for GET /api/v1/export/summary endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_get_export_summary_success(self, client, mock_user):
        """Test successful export summary retrieval."""
        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(return_value=[uuid4(), uuid4()])

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/summary",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                data = response.json()

                # Check all memory types are present
                for memory_type in MEMORY_TYPES:
                    assert memory_type in data
                    assert isinstance(data[memory_type], int)
            finally:
                app.dependency_overrides.clear()

    def test_get_export_summary_empty_storage(self, client, mock_user):
        """Test export summary with no records."""
        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(return_value=[])

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/summary",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                data = response.json()

                # All counts should be 0
                for memory_type in MEMORY_TYPES:
                    assert data[memory_type] == 0
            finally:
                app.dependency_overrides.clear()

    def test_get_export_summary_storage_error(self, client, mock_user):
        """Test export summary handles storage errors gracefully."""
        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(
            side_effect=StorageError("Connection failed", "list_memories")
        )

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/summary",
                    headers={"Authorization": "Bearer test-token"},
                )

                # Should still return 200 with 0 counts
                assert response.status_code == 200
                data = response.json()
                for memory_type in MEMORY_TYPES:
                    assert data[memory_type] == 0
            finally:
                app.dependency_overrides.clear()

    def test_get_export_summary_unauthorized(self, client):
        """Test export summary without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/export/summary")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestFullExportEndpoint:
    """Tests for GET /api/v1/export/full endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_full_export_success(self, client, mock_user):
        """Test successful full export streaming."""
        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(return_value=[])

        async def mock_export_user_data(user_id):
            # Empty generator
            return
            yield  # Makes this an async generator

        mock_storage.export_user_data = mock_export_user_data

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/full",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                assert response.headers["content-type"] == "application/json"
                assert "attachment" in response.headers.get("content-disposition", "")
                assert "continuum_export_" in response.headers.get(
                    "content-disposition", ""
                )

                # Parse the response to verify JSON structure
                data = response.json()
                assert "metadata" in data
                assert "memories" in data
                assert data["metadata"]["user_id"] == str(mock_user.id)
                assert "exported_at" in data["metadata"]
                assert data["metadata"]["memory_types"] == MEMORY_TYPES
            finally:
                app.dependency_overrides.clear()

    def test_full_export_with_data(self, client, mock_user):
        """Test full export with actual memory records."""
        memory_id = uuid4()
        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(
            side_effect=lambda user_id, memory_type: (
                [memory_id] if memory_type == "people" else []
            )
        )

        test_record = {"id": str(memory_id), "name": "Test Person", "type": "people"}

        async def mock_export_user_data(user_id):
            yield (
                f"users/{user_id}/memories/people/{memory_id}.json",
                json.dumps(test_record).encode(),
            )

        mock_storage.export_user_data = mock_export_user_data

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/full",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                data = response.json()
                assert data["metadata"]["total_records"] == 1
            finally:
                app.dependency_overrides.clear()

    def test_full_export_unauthorized(self, client):
        """Test full export without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/export/full")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestMemoryTypeExportEndpoint:
    """Tests for GET /api/v1/export/memories/{memory_type} endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_export_memory_type_success(self, client, mock_user):
        """Test successful memory type export."""
        memory_id = uuid4()
        test_record = {"id": str(memory_id), "name": "Test Person"}

        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(return_value=[memory_id])

        async def mock_export_user_data(user_id):
            yield (
                f"users/{user_id}/memories/people/{memory_id}.json",
                json.dumps(test_record).encode(),
            )

        mock_storage.export_user_data = mock_export_user_data

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/memories/people",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                data = response.json()
                assert data["type"] == "people"
                assert data["count"] == 1
                assert len(data["records"]) == 1
                assert data["records"][0]["id"] == str(memory_id)
            finally:
                app.dependency_overrides.clear()

    def test_export_memory_type_empty(self, client, mock_user):
        """Test memory type export with no records."""
        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(return_value=[])

        async def mock_export_user_data(user_id):
            return
            yield

        mock_storage.export_user_data = mock_export_user_data

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/memories/episodes",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                data = response.json()
                assert data["type"] == "episodes"
                assert data["count"] == 0
                assert data["records"] == []
            finally:
                app.dependency_overrides.clear()

    def test_export_memory_type_invalid(self, client, mock_user):
        """Test export with invalid memory type."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        try:
            response = client.get(
                "/api/v1/export/memories/invalid_type",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 400
            data = response.json()
            # New standardized error format
            assert data["error"] == "bad_request"
            assert "Invalid memory type" in data["message"]
            # Verify valid types are listed in error
            for valid_type in MEMORY_TYPES:
                assert valid_type in data["message"]
        finally:
            app.dependency_overrides.clear()

    def test_export_memory_type_all_valid_types(self, client, mock_user):
        """Test that all valid memory types are accepted."""
        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(return_value=[])

        async def mock_export_user_data(user_id):
            return
            yield

        mock_storage.export_user_data = mock_export_user_data

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                for memory_type in MEMORY_TYPES:
                    response = client.get(
                        f"/api/v1/export/memories/{memory_type}",
                        headers={"Authorization": "Bearer test-token"},
                    )
                    assert response.status_code == 200, f"Failed for type: {memory_type}"
            finally:
                app.dependency_overrides.clear()

    def test_export_memory_type_storage_error(self, client, mock_user):
        """Test memory type export handles storage errors."""
        mock_storage = MagicMock()
        mock_storage.list_memories = AsyncMock(
            side_effect=StorageError("Connection failed", "list_memories")
        )

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/memories/people",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 500
                data = response.json()
                # New standardized error format
                assert data["error"] == "internal_error"
                assert "Failed to retrieve" in data["message"]
            finally:
                app.dependency_overrides.clear()

    def test_export_memory_type_unauthorized(self, client):
        """Test memory type export without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/export/memories/people")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestRawExportEndpoint:
    """Tests for GET /api/v1/export/raw endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_raw_export_success(self, client, mock_user):
        """Test successful raw data export streaming."""
        mock_storage = MagicMock()

        async def mock_export_user_data(user_id):
            return
            yield

        mock_storage.export_user_data = mock_export_user_data

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/raw",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                assert response.headers["content-type"] == "application/json"
                assert "attachment" in response.headers.get("content-disposition", "")
                assert "continuum_raw_export_" in response.headers.get(
                    "content-disposition", ""
                )

                data = response.json()
                assert "metadata" in data
                assert "raw_data" in data
                assert data["metadata"]["user_id"] == str(mock_user.id)
                assert data["metadata"]["raw_types"] == RAW_TYPES
            finally:
                app.dependency_overrides.clear()

    def test_raw_export_with_data(self, client, mock_user):
        """Test raw export with actual raw data records."""
        test_email = {
            "id": "email-123",
            "subject": "Test Email",
            "from": "sender@example.com",
        }
        test_calendar = {
            "id": "event-456",
            "title": "Test Meeting",
            "start": "2024-01-15T10:00:00Z",
        }

        mock_storage = MagicMock()

        async def mock_export_user_data(user_id):
            yield (
                f"users/{user_id}/raw/email/email-123.json",
                json.dumps(test_email).encode(),
            )
            yield (
                f"users/{user_id}/raw/calendar/event-456.json",
                json.dumps(test_calendar).encode(),
            )

        mock_storage.export_user_data = mock_export_user_data

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/raw",
                    headers={"Authorization": "Bearer test-token"},
                )

                assert response.status_code == 200
                data = response.json()

                assert len(data["raw_data"]["email"]) == 1
                assert data["raw_data"]["email"][0]["id"] == "email-123"

                assert len(data["raw_data"]["calendar"]) == 1
                assert data["raw_data"]["calendar"][0]["id"] == "event-456"

                assert len(data["raw_data"]["contact"]) == 0
            finally:
                app.dependency_overrides.clear()

    def test_raw_export_storage_error(self, client, mock_user):
        """Test raw export handles storage errors gracefully."""
        mock_storage = MagicMock()

        async def mock_export_user_data(user_id):
            raise StorageError("Connection failed", "export_user_data")
            yield

        mock_storage.export_user_data = mock_export_user_data

        app.dependency_overrides[get_current_user] = lambda: mock_user

        with patch(
            "backend.api.v1.export.get_storage_service",
            return_value=mock_storage,
        ):
            try:
                response = client.get(
                    "/api/v1/export/raw",
                    headers={"Authorization": "Bearer test-token"},
                )

                # Streaming response may return 200 even if errors occur during streaming
                # but the JSON should be empty arrays
                assert response.status_code == 200
            finally:
                app.dependency_overrides.clear()

    def test_raw_export_unauthorized(self, client):
        """Test raw export without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.get("/api/v1/export/raw")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestExportSchemas:
    """Tests for export response schemas."""

    def test_export_summary_schema(self):
        """Test ExportSummary schema structure."""
        from backend.api.v1.schemas.export import ExportSummary

        summary = ExportSummary(
            people=10,
            episodes=5,
            relationships=15,
            preferences=3,
            decisions=8,
            knowledge=20,
            evidence=25,
            claims=12,
        )

        assert summary.people == 10
        assert summary.episodes == 5
        assert summary.relationships == 15
        assert summary.preferences == 3
        assert summary.decisions == 8
        assert summary.knowledge == 20
        assert summary.evidence == 25
        assert summary.claims == 12

    def test_export_summary_defaults(self):
        """Test ExportSummary default values."""
        from backend.api.v1.schemas.export import ExportSummary

        summary = ExportSummary()
        assert summary.people == 0
        assert summary.episodes == 0
        assert summary.relationships == 0
        assert summary.preferences == 0
        assert summary.decisions == 0
        assert summary.knowledge == 0
        assert summary.evidence == 0
        assert summary.claims == 0

    def test_memory_type_export_schema(self):
        """Test MemoryTypeExport schema structure."""
        from backend.api.v1.schemas.export import MemoryTypeExport

        export = MemoryTypeExport(
            type="people",
            count=2,
            records=[{"id": "1", "name": "Alice"}, {"id": "2", "name": "Bob"}],
        )

        assert export.type == "people"
        assert export.count == 2
        assert len(export.records) == 2

    def test_export_metadata_schema(self):
        """Test ExportMetadata schema structure."""
        from backend.api.v1.schemas.export import ExportMetadata

        metadata = ExportMetadata(
            user_id="user-123",
            exported_at="2024-01-15T10:00:00Z",
            memory_types=["people", "episodes"],
            total_records=15,
        )

        assert metadata.user_id == "user-123"
        assert metadata.exported_at == "2024-01-15T10:00:00Z"
        assert metadata.memory_types == ["people", "episodes"]
        assert metadata.total_records == 15
