"""Tests for Manual Notes integration API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.data_source import DataSource
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.main import app
from backend.api.v1.integrations_manual import (
    create_raw_artifact_from_note,
)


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


class TestRawArtifactCreation:
    """Tests for raw artifact creation from manual notes."""

    def test_create_artifact_from_note_basic(self):
        """Test creating raw artifact from a basic note."""
        user_id = str(uuid4())
        content = "This is a test note about John Doe who works at Acme Corp."

        artifact = create_raw_artifact_from_note(content, user_id)

        assert artifact["source_type"] == "manual_notes"
        assert artifact["source_integration"] == "manual"
        assert artifact["content"] == content
        assert artifact["body"] == content
        assert artifact["metadata"]["title"] is None
        assert artifact["metadata"]["char_count"] == len(content)
        assert artifact["user_id"] == user_id
        assert "id" in artifact
        assert "created_at" in artifact

    def test_create_artifact_from_note_with_title(self):
        """Test creating raw artifact with a title."""
        user_id = str(uuid4())
        content = "Met with Jane at the coffee shop yesterday."
        title = "Meeting Notes"

        artifact = create_raw_artifact_from_note(content, user_id, title)

        assert artifact["source_type"] == "manual_notes"
        assert artifact["metadata"]["title"] == "Meeting Notes"
        assert "Manual Note: Meeting Notes" in artifact["content"]
        assert content in artifact["content"]
        # Title adds prefix with blank line separator
        expected_content = f"Manual Note: {title}\n\n{content}"
        assert artifact["content"] == expected_content
        assert artifact["body"] == expected_content

    def test_create_artifact_from_note_empty_content(self):
        """Test creating raw artifact with empty content."""
        user_id = str(uuid4())
        content = ""

        artifact = create_raw_artifact_from_note(content, user_id)

        assert artifact["content"] == ""
        assert artifact["metadata"]["char_count"] == 0

    def test_create_artifact_from_note_multiline(self):
        """Test creating raw artifact with multiline content."""
        user_id = str(uuid4())
        content = """First line of notes.
Second line with more details.
Third line mentioning Bob Smith."""

        artifact = create_raw_artifact_from_note(content, user_id)

        assert artifact["content"] == content
        assert artifact["metadata"]["char_count"] == len(content)

    def test_create_artifact_generates_unique_ids(self):
        """Test that each artifact gets a unique ID."""
        user_id = str(uuid4())
        content = "Same content"

        artifact1 = create_raw_artifact_from_note(content, user_id)
        artifact2 = create_raw_artifact_from_note(content, user_id)

        assert artifact1["id"] != artifact2["id"]


class TestManualNotesEndpoints:
    """Tests for Manual Notes API endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_add_manual_notes_success(self, client, mock_user):
        """Test successfully adding manual notes."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=uuid4(),
                    user_id=mock_user.id,
                    source_type="manual_notes",
                    sync_status="completed",
                    created_at=datetime.now(timezone.utc),
                    extraction_status="pending",
                    items_extracted=0,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_manual.get_storage_service"
                ) as mock_storage:
                    storage_mock = MagicMock()
                    storage_mock.write_raw_data = AsyncMock()
                    mock_storage.return_value = storage_mock

                    with patch(
                        "backend.api.v1.integrations_manual.store_and_trigger_extraction"
                    ) as mock_trigger:
                        mock_trigger.return_value = None

                        response = client.post(
                            "/api/v1/integrations/manual-notes",
                            json={
                                "content": "This note mentions my friend Alice Johnson.",
                            },
                            headers={"Authorization": "Bearer test-token"},
                        )

                assert response.status_code == 200
                data = response.json()
                assert data["sourceType"] == "manual_notes"
                assert data["syncStatus"] == "completed"

                # Verify extraction was triggered
                mock_trigger.assert_called_once()
                call_kwargs = mock_trigger.call_args[1]
                assert len(call_kwargs["raw_items"]) == 1
                assert "Alice Johnson" in call_kwargs["raw_items"][0]["content"]

        finally:
            app.dependency_overrides.clear()

    def test_add_manual_notes_with_title(self, client, mock_user):
        """Test adding manual notes with a title."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=uuid4(),
                    user_id=mock_user.id,
                    source_type="manual_notes",
                    sync_status="completed",
                    created_at=datetime.now(timezone.utc),
                    extraction_status="pending",
                    items_extracted=0,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_manual.store_and_trigger_extraction"
                ) as mock_trigger:
                    mock_trigger.return_value = None

                    response = client.post(
                        "/api/v1/integrations/manual-notes",
                        json={
                            "content": "Discussion about project timeline.",
                            "title": "Project Meeting Notes",
                        },
                        headers={"Authorization": "Bearer test-token"},
                    )

                assert response.status_code == 200

                # Verify extraction was triggered with titled content
                mock_trigger.assert_called_once()
                call_kwargs = mock_trigger.call_args[1]
                raw_item = call_kwargs["raw_items"][0]
                assert "Manual Note: Project Meeting Notes" in raw_item["content"]
                assert "Discussion about project timeline." in raw_item["content"]

        finally:
            app.dependency_overrides.clear()

    def test_add_manual_notes_updates_existing_source(self, client, mock_user):
        """Test that adding notes updates an existing data source."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        existing_source = DataSource(
            id=uuid4(),
            user_id=mock_user.id,
            source_type="manual_notes",
            sync_status="completed",
            created_at=datetime.now(timezone.utc),
            extraction_status="completed",
            items_extracted=5,
        )

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_repo.get_by_type = AsyncMock(return_value=existing_source)
                mock_repo.mark_sync_complete = AsyncMock(return_value=existing_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_manual.store_and_trigger_extraction"
                ) as mock_trigger:
                    mock_trigger.return_value = None

                    response = client.post(
                        "/api/v1/integrations/manual-notes",
                        json={"content": "Another note to add."},
                        headers={"Authorization": "Bearer test-token"},
                    )

                assert response.status_code == 200
                mock_repo.mark_sync_complete.assert_called_once()
                mock_repo.create_data_source.assert_not_called()

        finally:
            app.dependency_overrides.clear()

    def test_add_manual_notes_unauthorized(self, client):
        """Test adding notes without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error

        try:
            response = client.post(
                "/api/v1/integrations/manual-notes",
                json={"content": "Test note content"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_add_manual_notes_missing_content(self, client, mock_user):
        """Test adding notes without content field."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        try:
            response = client.post(
                "/api/v1/integrations/manual-notes",
                json={},
                headers={"Authorization": "Bearer test-token"},
            )
            # Should fail validation - content is required
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_add_manual_notes_empty_content(self, client, mock_user):
        """Test adding notes with empty content."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=uuid4(),
                    user_id=mock_user.id,
                    source_type="manual_notes",
                    sync_status="completed",
                    created_at=datetime.now(timezone.utc),
                    extraction_status="pending",
                    items_extracted=0,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_manual.store_and_trigger_extraction"
                ) as mock_trigger:
                    mock_trigger.return_value = None

                    response = client.post(
                        "/api/v1/integrations/manual-notes",
                        json={"content": ""},
                        headers={"Authorization": "Bearer test-token"},
                    )

                # Should succeed but trigger extraction with empty content
                # (extraction will just not find anything)
                assert response.status_code == 200
                mock_trigger.assert_called_once()

        finally:
            app.dependency_overrides.clear()

    def test_add_manual_notes_long_content(self, client, mock_user):
        """Test adding notes with long content."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        long_content = "This is a long note. " * 500  # About 10000 characters

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=uuid4(),
                    user_id=mock_user.id,
                    source_type="manual_notes",
                    sync_status="completed",
                    created_at=datetime.now(timezone.utc),
                    extraction_status="pending",
                    items_extracted=0,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_manual.store_and_trigger_extraction"
                ) as mock_trigger:
                    mock_trigger.return_value = None

                    response = client.post(
                        "/api/v1/integrations/manual-notes",
                        json={"content": long_content},
                        headers={"Authorization": "Bearer test-token"},
                    )

                assert response.status_code == 200
                mock_trigger.assert_called_once()
                call_kwargs = mock_trigger.call_args[1]
                assert len(call_kwargs["raw_items"][0]["content"]) == len(long_content)

        finally:
            app.dependency_overrides.clear()

    def test_add_manual_notes_response_structure(self, client, mock_user):
        """Test the complete response structure."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        source_id = uuid4()
        created_at = datetime.now(timezone.utc)

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=source_id,
                    user_id=mock_user.id,
                    source_type="manual_notes",
                    sync_status="completed",
                    created_at=created_at,
                    extraction_status="pending",
                    items_extracted=0,
                    last_extraction_at=None,
                    extraction_error=None,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_manual.store_and_trigger_extraction"
                ) as mock_trigger:
                    mock_trigger.return_value = None

                    response = client.post(
                        "/api/v1/integrations/manual-notes",
                        json={"content": "Test note"},
                        headers={"Authorization": "Bearer test-token"},
                    )

                assert response.status_code == 200
                data = response.json()

                # Verify all expected fields are present
                assert "id" in data
                assert data["id"] == str(source_id)
                assert data["sourceType"] == "manual_notes"
                assert data["syncStatus"] == "completed"
                assert "createdAt" in data
                assert data["extractionStatus"] == "pending"
                assert data["itemsExtracted"] == 0

        finally:
            app.dependency_overrides.clear()


class TestStoreAndTriggerExtraction:
    """Tests for the store_and_trigger_extraction function."""

    @pytest.mark.asyncio
    async def test_stores_raw_data(self):
        """Test that raw data is stored via storage service."""
        from backend.api.v1.integrations_manual import store_and_trigger_extraction

        user_id = uuid4()
        data_source_id = uuid4()
        raw_items = [
            {
                "id": str(uuid4()),
                "content": "Test content",
                "source_type": "manual_notes",
            }
        ]

        mock_storage = MagicMock()
        mock_storage.write_raw_data = AsyncMock()

        # Patch the import path where _run_extraction_background is imported from
        with patch(
            "backend.services.sync._run_extraction_background"
        ) as mock_extraction:
            mock_extraction.return_value = None

            await store_and_trigger_extraction(
                user_id=user_id,
                data_source_id=data_source_id,
                raw_items=raw_items,
                storage=mock_storage,
            )

        # Verify storage was called
        mock_storage.write_raw_data.assert_called_once()
        call_kwargs = mock_storage.write_raw_data.call_args[1]
        assert call_kwargs["user_id"] == user_id
        assert call_kwargs["data_type"] == "manual_notes"

    @pytest.mark.asyncio
    async def test_stores_multiple_items(self):
        """Test storing multiple raw items."""
        from backend.api.v1.integrations_manual import store_and_trigger_extraction

        user_id = uuid4()
        data_source_id = uuid4()
        raw_items = [
            {"id": str(uuid4()), "content": "First note"},
            {"id": str(uuid4()), "content": "Second note"},
            {"id": str(uuid4()), "content": "Third note"},
        ]

        mock_storage = MagicMock()
        mock_storage.write_raw_data = AsyncMock()

        # Patch the import path where _run_extraction_background is imported from
        with patch(
            "backend.services.sync._run_extraction_background"
        ) as mock_extraction:
            mock_extraction.return_value = None

            await store_and_trigger_extraction(
                user_id=user_id,
                data_source_id=data_source_id,
                raw_items=raw_items,
                storage=mock_storage,
            )

        # Verify storage was called for each item
        assert mock_storage.write_raw_data.call_count == 3


class TestManualNotesSchemas:
    """Tests for manual notes schemas."""

    def test_data_source_response_serialization(self):
        """Test DataSourceResponse serialization."""
        from backend.api.v1.integrations_manual import DataSourceResponse

        response = DataSourceResponse(
            id=uuid4(),
            source_type="manual_notes",
            sync_status="completed",
            created_at=datetime.now(timezone.utc),
            extraction_status="pending",
            items_extracted=0,
        )

        data = response.model_dump(by_alias=True)
        assert data["sourceType"] == "manual_notes"
        assert data["extractionStatus"] == "pending"
        assert data["itemsExtracted"] == 0

    def test_data_source_response_with_all_fields(self):
        """Test DataSourceResponse with all optional fields."""
        from backend.api.v1.integrations_manual import DataSourceResponse

        now = datetime.now(timezone.utc)
        response = DataSourceResponse(
            id=uuid4(),
            source_type="manual_notes",
            sync_status="completed",
            created_at=now,
            last_sync_at=now,
            extraction_status="completed",
            last_extraction_at=now,
            extraction_error=None,
            items_extracted=5,
        )

        data = response.model_dump(by_alias=True)
        assert data["sourceType"] == "manual_notes"
        assert data["syncStatus"] == "completed"
        assert data["extractionStatus"] == "completed"
        assert data["itemsExtracted"] == 5
        assert data["lastSyncAt"] is not None
        assert data["lastExtractionAt"] is not None
