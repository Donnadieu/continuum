"""Tests for LinkedIn integration API endpoints."""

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
from backend.api.v1.integrations_linkedin import (
    LinkedInConnection,
    parse_linkedin_connections_csv,
    parse_linkedin_profile,
    create_raw_artifact_from_connection,
    create_raw_artifact_from_profile,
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


class TestLinkedInConnectionsParsing:
    """Tests for LinkedIn connections CSV parsing."""

    def test_parse_basic_csv(self):
        """Test parsing a basic LinkedIn connections CSV."""
        csv_content = """First Name,Last Name,Email Address,Company,Position,Connected On
John,Doe,john@example.com,Acme Corp,Software Engineer,15 Jan 2024
Jane,Smith,jane@example.com,Tech Inc,Product Manager,20 Feb 2024"""

        connections = parse_linkedin_connections_csv(csv_content)

        assert len(connections) == 2

        assert connections[0].first_name == "John"
        assert connections[0].last_name == "Doe"
        assert connections[0].email == "john@example.com"
        assert connections[0].company == "Acme Corp"
        assert connections[0].position == "Software Engineer"
        assert connections[0].connected_on is not None

        assert connections[1].first_name == "Jane"
        assert connections[1].last_name == "Smith"

    def test_parse_csv_with_missing_fields(self):
        """Test parsing CSV with missing optional fields."""
        csv_content = """First Name,Last Name,Email Address,Company,Position,Connected On
John,Doe,,,Software Engineer,
Jane,Smith,jane@example.com,Tech Inc,,"""

        connections = parse_linkedin_connections_csv(csv_content)

        assert len(connections) == 2

        assert connections[0].first_name == "John"
        assert connections[0].email is None
        assert connections[0].company is None

        assert connections[1].first_name == "Jane"
        assert connections[1].position is None

    def test_parse_csv_with_notes_header(self):
        """Test parsing CSV with LinkedIn export notes at the beginning."""
        csv_content = """Notes
This is a LinkedIn export file

First Name,Last Name,Email Address,Company,Position,Connected On
John,Doe,john@example.com,Acme Corp,Engineer,15 Jan 2024"""

        connections = parse_linkedin_connections_csv(csv_content)

        assert len(connections) == 1
        assert connections[0].first_name == "John"

    def test_parse_csv_alternative_column_names(self):
        """Test parsing CSV with alternative column name formats."""
        csv_content = """first name,last name,email,company,title
Alice,Johnson,alice@example.com,StartupXYZ,CTO"""

        connections = parse_linkedin_connections_csv(csv_content)

        assert len(connections) == 1
        assert connections[0].first_name == "Alice"
        assert connections[0].last_name == "Johnson"
        assert connections[0].email == "alice@example.com"
        assert connections[0].company == "StartupXYZ"
        assert connections[0].position == "CTO"

    def test_parse_csv_invalid_email(self):
        """Test that invalid emails are filtered out."""
        csv_content = """First Name,Last Name,Email Address,Company,Position
John,Doe,not-an-email,Acme,Engineer"""

        connections = parse_linkedin_connections_csv(csv_content)

        assert len(connections) == 1
        assert connections[0].email is None

    def test_parse_csv_empty_rows(self):
        """Test that empty rows are skipped."""
        csv_content = """First Name,Last Name,Email Address,Company,Position
John,Doe,john@example.com,Acme,Engineer
,,,,,
Jane,Smith,jane@example.com,Tech,Manager"""

        connections = parse_linkedin_connections_csv(csv_content)

        assert len(connections) == 2

    def test_parse_csv_various_date_formats(self):
        """Test parsing various date formats LinkedIn might use."""
        csv_content = """First Name,Last Name,Connected On
John,Doe,15 Jan 2024
Jane,Smith,"Jan 15, 2024"
Bob,Wilson,2024-01-15
Alice,Brown,01/15/2024"""

        connections = parse_linkedin_connections_csv(csv_content)

        assert len(connections) == 4
        for conn in connections:
            assert conn.connected_on is not None, f"{conn.first_name} {conn.last_name} date not parsed"
            assert conn.connected_on.year == 2024
            assert conn.connected_on.month == 1
            assert conn.connected_on.day == 15

    def test_parse_empty_csv(self):
        """Test parsing empty CSV content."""
        connections = parse_linkedin_connections_csv("")
        assert len(connections) == 0

    def test_parse_csv_whitespace_handling(self):
        """Test that whitespace is trimmed from fields."""
        csv_content = """First Name,Last Name,Email Address,Company
  John  ,  Doe  ,  john@example.com  ,  Acme Corp  """

        connections = parse_linkedin_connections_csv(csv_content)

        assert len(connections) == 1
        assert connections[0].first_name == "John"
        assert connections[0].last_name == "Doe"
        assert connections[0].email == "john@example.com"
        assert connections[0].company == "Acme Corp"


class TestLinkedInProfileParsing:
    """Tests for LinkedIn profile parsing."""

    def test_parse_profile_with_labels(self):
        """Test parsing profile with labeled fields."""
        content = """Name: John Doe
Headline: Software Engineer at Acme Corp
Company: Acme Corp
Position: Senior Engineer
Location: San Francisco, CA
About: Experienced developer with 10+ years."""

        profile = parse_linkedin_profile(content)

        assert profile["name"] == "John Doe"
        assert profile["headline"] == "Software Engineer at Acme Corp"
        assert profile["company"] == "Acme Corp"
        assert profile["position"] == "Senior Engineer"
        assert profile["location"] == "San Francisco, CA"
        assert profile["about"] == "Experienced developer with 10+ years."

    def test_parse_profile_plain_text(self):
        """Test parsing plain text profile content."""
        content = """John Doe
Software Engineer
San Francisco, CA"""

        profile = parse_linkedin_profile(content)

        # First line should be captured as name
        assert profile["name"] == "John Doe"

    def test_parse_profile_with_html(self):
        """Test parsing profile content with HTML tags."""
        content = """<div class="profile">
<h1>John Doe</h1>
<p>Company: Acme Corp</p>
<p>Position: Engineer</p>
</div>"""

        profile = parse_linkedin_profile(content)

        # HTML should be stripped and name extracted
        assert profile["name"] == "John Doe"
        assert profile["company"] == "Acme Corp"
        assert profile["position"] == "Engineer"

    def test_parse_profile_alternative_labels(self):
        """Test parsing with alternative label names."""
        content = """Title: Engineering Lead
Organization: Tech Startup
Role: Lead Developer
Summary: Building great products."""

        profile = parse_linkedin_profile(content)

        assert profile["headline"] == "Engineering Lead"
        assert profile["company"] == "Tech Startup"
        assert profile["position"] == "Lead Developer"
        assert profile["about"] == "Building great products."

    def test_parse_empty_profile(self):
        """Test parsing empty profile content."""
        profile = parse_linkedin_profile("")

        assert profile["name"] is None
        assert profile["company"] is None


class TestRawArtifactCreation:
    """Tests for raw artifact creation from parsed data."""

    def test_create_artifact_from_connection(self):
        """Test creating raw artifact from LinkedIn connection."""
        user_id = str(uuid4())
        connection = LinkedInConnection(
            first_name="John",
            last_name="Doe",
            email="john@example.com",
            company="Acme Corp",
            position="Engineer",
            connected_on=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )

        artifact = create_raw_artifact_from_connection(connection, user_id)

        assert artifact["source_type"] == "linkedin_import"
        assert artifact["source_integration"] == "linkedin"
        assert "John Doe" in artifact["content"]
        assert "Acme Corp" in artifact["content"]
        assert artifact["metadata"]["full_name"] == "John Doe"
        assert artifact["metadata"]["email"] == "john@example.com"
        assert artifact["metadata"]["company"] == "Acme Corp"
        assert artifact["user_id"] == user_id

    def test_create_artifact_from_profile(self):
        """Test creating raw artifact from LinkedIn profile."""
        user_id = str(uuid4())
        profile = {
            "name": "Jane Smith",
            "headline": "CTO at StartupXYZ",
            "company": "StartupXYZ",
            "position": "CTO",
            "location": "New York, NY",
            "about": "Tech leader and innovator.",
        }

        artifact = create_raw_artifact_from_profile(profile, user_id)

        assert artifact["source_type"] == "linkedin_import"
        assert artifact["source_integration"] == "linkedin"
        assert "Jane Smith" in artifact["content"]
        assert "StartupXYZ" in artifact["content"]
        assert artifact["metadata"]["name"] == "Jane Smith"
        assert artifact["user_id"] == user_id

    def test_create_artifact_with_minimal_data(self):
        """Test creating artifact with minimal connection data."""
        user_id = str(uuid4())
        connection = LinkedInConnection(
            first_name="John",
            last_name="Doe",
        )

        artifact = create_raw_artifact_from_connection(connection, user_id)

        assert artifact["metadata"]["full_name"] == "John Doe"
        assert artifact["metadata"]["email"] is None
        assert artifact["metadata"]["company"] is None


class TestLinkedInEndpoints:
    """Tests for LinkedIn import API endpoints."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_import_linkedin_connections_success(self, client, mock_user):
        """Test successful LinkedIn connections import."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        csv_content = """First Name,Last Name,Email Address,Company,Position
John,Doe,john@example.com,Acme Corp,Engineer
Jane,Smith,jane@example.com,Tech Inc,Manager"""

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=uuid4(),
                    user_id=mock_user.id,
                    source_type="linkedin_import",
                    sync_status="completed",
                    created_at=datetime.now(timezone.utc),
                    extraction_status="pending",
                    items_extracted=0,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_linkedin.get_storage_service"
                ) as mock_storage:
                    storage_mock = MagicMock()
                    storage_mock.write_raw_data = AsyncMock()
                    mock_storage.return_value = storage_mock

                    with patch(
                        "backend.api.v1.integrations_linkedin.store_and_trigger_extraction"
                    ) as mock_trigger:
                        mock_trigger.return_value = None

                        response = client.post(
                            "/api/v1/integrations/linkedin/import",
                            json={
                                "content": csv_content,
                                "import_type": "connections",
                            },
                            headers={"Authorization": "Bearer test-token"},
                        )

                assert response.status_code == 200
                data = response.json()
                assert data["sourceType"] == "linkedin_import"
                assert data["syncStatus"] == "completed"

                # Verify extraction was triggered
                mock_trigger.assert_called_once()
                call_kwargs = mock_trigger.call_args[1]
                assert len(call_kwargs["raw_items"]) == 2  # Two connections

        finally:
            app.dependency_overrides.clear()

    def test_import_linkedin_profile_success(self, client, mock_user):
        """Test successful LinkedIn profile import."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        profile_content = """Name: John Doe
Company: Acme Corp
Position: Senior Engineer
Location: San Francisco, CA"""

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=uuid4(),
                    user_id=mock_user.id,
                    source_type="linkedin_import",
                    sync_status="completed",
                    created_at=datetime.now(timezone.utc),
                    extraction_status="pending",
                    items_extracted=0,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_linkedin.get_storage_service"
                ) as mock_storage:
                    storage_mock = MagicMock()
                    storage_mock.write_raw_data = AsyncMock()
                    mock_storage.return_value = storage_mock

                    with patch(
                        "backend.api.v1.integrations_linkedin.store_and_trigger_extraction"
                    ) as mock_trigger:
                        mock_trigger.return_value = None

                        response = client.post(
                            "/api/v1/integrations/linkedin/import",
                            json={
                                "content": profile_content,
                                "import_type": "profile",
                            },
                            headers={"Authorization": "Bearer test-token"},
                        )

                assert response.status_code == 200
                data = response.json()
                assert data["sourceType"] == "linkedin_import"

                # Verify extraction was triggered with profile data
                mock_trigger.assert_called_once()
                call_kwargs = mock_trigger.call_args[1]
                assert len(call_kwargs["raw_items"]) == 1  # One profile

        finally:
            app.dependency_overrides.clear()

    def test_import_linkedin_updates_existing_source(self, client, mock_user):
        """Test that importing updates an existing data source."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        existing_source = DataSource(
            id=uuid4(),
            user_id=mock_user.id,
            source_type="linkedin_import",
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
                    "backend.api.v1.integrations_linkedin.get_storage_service"
                ) as mock_storage:
                    storage_mock = MagicMock()
                    storage_mock.write_raw_data = AsyncMock()
                    mock_storage.return_value = storage_mock

                    with patch(
                        "backend.api.v1.integrations_linkedin.store_and_trigger_extraction"
                    ) as mock_trigger:
                        mock_trigger.return_value = None

                        response = client.post(
                            "/api/v1/integrations/linkedin/import",
                            json={
                                "content": "First Name,Last Name\nJohn,Doe",
                                "import_type": "connections",
                            },
                            headers={"Authorization": "Bearer test-token"},
                        )

                assert response.status_code == 200
                mock_repo.mark_sync_complete.assert_called_once()
                mock_repo.create_data_source.assert_not_called()

        finally:
            app.dependency_overrides.clear()

    def test_import_linkedin_empty_content(self, client, mock_user):
        """Test importing empty content."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=uuid4(),
                    user_id=mock_user.id,
                    source_type="linkedin_import",
                    sync_status="completed",
                    created_at=datetime.now(timezone.utc),
                    extraction_status="pending",
                    items_extracted=0,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_linkedin.store_and_trigger_extraction"
                ) as mock_trigger:
                    response = client.post(
                        "/api/v1/integrations/linkedin/import",
                        json={
                            "content": "",
                            "import_type": "connections",
                        },
                        headers={"Authorization": "Bearer test-token"},
                    )

                # Should succeed but not trigger extraction
                assert response.status_code == 200
                mock_trigger.assert_not_called()

        finally:
            app.dependency_overrides.clear()

    def test_import_linkedin_unauthorized(self, client):
        """Test importing without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error

        try:
            response = client.post(
                "/api/v1/integrations/linkedin/import",
                json={
                    "content": "test",
                    "import_type": "profile",
                },
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_import_linkedin_missing_content(self, client, mock_user):
        """Test importing without content field."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        try:
            response = client.post(
                "/api/v1/integrations/linkedin/import",
                json={"import_type": "profile"},
                headers={"Authorization": "Bearer test-token"},
            )
            # Should fail validation - content is required
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_import_linkedin_default_import_type(self, client, mock_user):
        """Test that import_type defaults to 'profile'."""
        app.dependency_overrides[get_current_user] = lambda: mock_user

        profile_content = "John Doe\nSoftware Engineer"

        try:
            with patch("backend.db.repositories.DataSourceRepository") as MockRepo:
                mock_repo = MagicMock()
                mock_data_source = DataSource(
                    id=uuid4(),
                    user_id=mock_user.id,
                    source_type="linkedin_import",
                    sync_status="completed",
                    created_at=datetime.now(timezone.utc),
                    extraction_status="pending",
                    items_extracted=0,
                )
                mock_repo.get_by_type = AsyncMock(return_value=None)
                mock_repo.create_data_source = AsyncMock(return_value=mock_data_source)
                MockRepo.return_value = mock_repo

                with patch(
                    "backend.api.v1.integrations_linkedin.store_and_trigger_extraction"
                ) as mock_trigger:
                    mock_trigger.return_value = None

                    response = client.post(
                        "/api/v1/integrations/linkedin/import",
                        json={"content": profile_content},  # No import_type specified
                        headers={"Authorization": "Bearer test-token"},
                    )

                assert response.status_code == 200
                # Profile type should be used by default
                mock_trigger.assert_called_once()

        finally:
            app.dependency_overrides.clear()


class TestLinkedInSchemas:
    """Tests for LinkedIn-related schemas."""

    def test_linkedin_connection_model(self):
        """Test LinkedInConnection model creation."""
        conn = LinkedInConnection(
            first_name="John",
            last_name="Doe",
            email="john@example.com",
            company="Acme",
            position="Engineer",
            connected_on=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )

        assert conn.first_name == "John"
        assert conn.last_name == "Doe"
        assert conn.email == "john@example.com"
        assert conn.company == "Acme"
        assert conn.position == "Engineer"
        assert conn.connected_on.year == 2024

    def test_linkedin_connection_optional_fields(self):
        """Test LinkedInConnection with only required fields."""
        conn = LinkedInConnection(
            first_name="John",
            last_name="Doe",
        )

        assert conn.first_name == "John"
        assert conn.last_name == "Doe"
        assert conn.email is None
        assert conn.company is None
        assert conn.position is None
        assert conn.connected_on is None

    def test_data_source_response_serialization(self):
        """Test DataSourceResponse serialization with LinkedIn data."""
        from backend.api.v1.integrations_linkedin import DataSourceResponse

        response = DataSourceResponse(
            id=uuid4(),
            source_type="linkedin_import",
            sync_status="completed",
            created_at=datetime.now(timezone.utc),
            extraction_status="pending",
            items_extracted=10,
        )

        data = response.model_dump(by_alias=True)
        assert data["sourceType"] == "linkedin_import"
        assert data["extractionStatus"] == "pending"
        assert data["itemsExtracted"] == 10
