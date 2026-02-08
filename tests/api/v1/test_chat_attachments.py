"""Tests for chat attachment upload endpoint.

Tests marked with # Requires database require the test database:
    docker compose -f docker-compose.test.yml up -d
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.main import app


async def mock_db_session():
    """Yield a mock DB session for tests that only validate request schemas."""
    yield AsyncMock()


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


class TestUploadAttachment:
    """Tests for POST /api/v1/chat/attachments endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    # Requires database
    @patch("backend.services.attachment_service._get_supabase_storage")
    def test_upload_text_file(self, mock_storage, authenticated_client):
        """Test uploading a valid text file succeeds."""
        mock_bucket = MagicMock()
        mock_storage.return_value = mock_bucket

        response = authenticated_client.post(
            "/api/v1/chat/attachments",
            files={"file": ("test.txt", b"hello world", "text/plain")},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["filename"] == "test.txt"
        assert data["mime_type"] == "text/plain"
        assert data["size_bytes"] == 11
        assert "id" in data

    def test_upload_disallowed_mime(self, client, mock_user):
        """Test that uploading a disallowed MIME type returns 400."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db_session] = mock_db_session
        try:
            response = client.post(
                "/api/v1/chat/attachments",
                files={"file": ("malware.exe", b"MZ\x90\x00", "application/x-msdownload")},
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 400
            assert "not allowed" in response.json()["message"].lower()
        finally:
            app.dependency_overrides.clear()

    @patch("backend.services.attachment_service.get_settings")
    def test_upload_oversized_file(self, mock_settings, client, mock_user):
        """Test that uploading a file exceeding max size returns 400."""
        settings_instance = MagicMock()
        settings_instance.max_attachment_size_mb = 1
        mock_settings.return_value = settings_instance

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db_session] = mock_db_session
        try:
            # Create content larger than 1 MB
            oversized_content = b"x" * (2 * 1024 * 1024)
            response = client.post(
                "/api/v1/chat/attachments",
                files={"file": ("big.txt", oversized_content, "text/plain")},
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 400
            assert "too large" in response.json()["message"].lower()
        finally:
            app.dependency_overrides.clear()

    @patch("backend.services.attachment_service._get_supabase_storage")
    def test_upload_magic_bytes_mismatch(self, mock_storage, client, mock_user):
        """Test that mismatched magic bytes (JPEG header but text content) returns 400."""
        mock_bucket = MagicMock()
        mock_storage.return_value = mock_bucket

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db_session] = mock_db_session
        try:
            # Declare image/jpeg but send plain text bytes
            response = client.post(
                "/api/v1/chat/attachments",
                files={"file": ("photo.jpg", b"not a jpeg file", "image/jpeg")},
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == 400
            assert "does not match" in response.json()["message"].lower()
        finally:
            app.dependency_overrides.clear()

    def test_upload_unauthorized(self, client):
        """Test that uploading without authentication returns 401."""
        app.dependency_overrides[get_current_user] = create_auth_error
        try:
            response = client.post(
                "/api/v1/chat/attachments",
                files={"file": ("test.txt", b"hello", "text/plain")},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    # Requires database
    @patch("backend.services.attachment_service._get_supabase_storage")
    def test_upload_csv_file(self, mock_storage, authenticated_client):
        """Test uploading a valid CSV file succeeds."""
        mock_bucket = MagicMock()
        mock_storage.return_value = mock_bucket

        csv_content = b"name,email\nJohn,john@example.com\n"
        response = authenticated_client.post(
            "/api/v1/chat/attachments",
            files={"file": ("data.csv", csv_content, "text/csv")},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["filename"] == "data.csv"
        assert data["mime_type"] == "text/csv"

    # Requires database
    @patch("backend.services.attachment_service._get_supabase_storage")
    def test_upload_pdf_with_valid_magic_bytes(self, mock_storage, authenticated_client):
        """Test uploading a PDF with valid magic bytes succeeds."""
        mock_bucket = MagicMock()
        mock_storage.return_value = mock_bucket

        # PDF magic bytes
        pdf_content = b"%PDF-1.4 fake pdf content for testing"
        response = authenticated_client.post(
            "/api/v1/chat/attachments",
            files={"file": ("document.pdf", pdf_content, "application/pdf")},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["filename"] == "document.pdf"
        assert data["mime_type"] == "application/pdf"

    # Requires database
    @patch("backend.services.attachment_service._get_supabase_storage")
    def test_upload_png_with_valid_magic_bytes(self, mock_storage, authenticated_client):
        """Test uploading a PNG with valid magic bytes succeeds."""
        mock_bucket = MagicMock()
        mock_storage.return_value = mock_bucket

        # PNG magic bytes
        png_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        response = authenticated_client.post(
            "/api/v1/chat/attachments",
            files={"file": ("image.png", png_content, "image/png")},
            headers={"Authorization": "Bearer test-token"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["filename"] == "image.png"
        assert data["mime_type"] == "image/png"
