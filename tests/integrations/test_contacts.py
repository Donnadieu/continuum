"""Tests for Google Contacts sync service.

Tests the ContactsSyncService with mocked Google People API responses.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest

from backend.integrations.google.contacts import (
    ContactRecord,
    ContactsSyncService,
    SyncResult,
    get_contacts_sync_service,
)


# Sample Google People API response data
SAMPLE_GOOGLE_CONTACT = {
    'resourceName': 'people/c123456789',
    'etag': '%EgoBAgkLLTc4MjU5NDEyOQ==',
    'names': [
        {
            'displayName': 'John Doe',
            'familyName': 'Doe',
            'givenName': 'John',
            'metadata': {'primary': True}
        }
    ],
    'emailAddresses': [
        {
            'value': 'john.doe@example.com',
            'type': 'work',
            'metadata': {'primary': True}
        },
        {
            'value': 'johnd@personal.com',
            'type': 'home',
            'metadata': {'primary': False}
        }
    ],
    'phoneNumbers': [
        {
            'value': '+1-555-123-4567',
            'type': 'mobile',
            'metadata': {'primary': True}
        }
    ],
    'organizations': [
        {
            'name': 'Acme Corp',
            'title': 'Software Engineer',
            'department': 'Engineering',
            'type': 'work',
            'current': True
        }
    ],
    'photos': [
        {
            'url': 'https://lh3.googleusercontent.com/photo.jpg',
            'metadata': {'primary': True}
        }
    ],
    'birthdays': [
        {
            'date': {
                'year': 1990,
                'month': 5,
                'day': 15
            }
        }
    ],
    'addresses': [
        {
            'formattedValue': '123 Main St, San Francisco, CA 94105',
            'streetAddress': '123 Main St',
            'city': 'San Francisco',
            'region': 'CA',
            'postalCode': '94105',
            'country': 'USA',
            'type': 'home'
        }
    ]
}

SAMPLE_GOOGLE_CONTACT_MINIMAL = {
    'resourceName': 'people/c987654321',
    'names': [
        {
            'displayName': 'Jane Smith',
            'givenName': 'Jane',
        }
    ],
    'emailAddresses': [
        {
            'value': 'jane@example.com'
        }
    ]
}


@pytest.fixture
def test_user_id() -> UUID:
    """Generate a test user ID."""
    return uuid4()


@pytest.fixture
def mock_storage_service():
    """Create a mock storage service."""
    storage = MagicMock()
    storage._get_storage.return_value = MagicMock()
    storage.write_raw_data = AsyncMock(return_value="test/path.json")
    storage.write_event_log = AsyncMock(return_value="test/event.json")
    return storage


@pytest.fixture
def mock_credentials():
    """Create mock Google OAuth credentials."""
    creds = MagicMock()
    creds.valid = True
    creds.expired = False
    return creds


class TestContactRecord:
    """Tests for ContactRecord model."""

    def test_contact_record_creation(self, test_user_id: UUID):
        """Test creating a ContactRecord with all fields."""
        contact = ContactRecord(
            **{'@id': f'urn:continuum:contact:{test_user_id}:c123'},
            user_id=str(test_user_id),
            google_resource_name='people/c123',
            display_name='John Doe',
            given_name='John',
            family_name='Doe',
            email_addresses=[{'value': 'john@example.com', 'type': 'work'}],
            phone_numbers=[{'value': '+1-555-1234', 'type': 'mobile'}],
            organizations=[{'name': 'Acme', 'title': 'Engineer'}],
        )

        assert contact.display_name == 'John Doe'
        assert contact.given_name == 'John'
        assert contact.family_name == 'Doe'
        assert len(contact.email_addresses) == 1
        assert contact.email_addresses[0]['value'] == 'john@example.com'

    def test_contact_record_minimal(self, test_user_id: UUID):
        """Test creating a ContactRecord with minimal fields."""
        contact = ContactRecord(
            **{'@id': f'urn:continuum:contact:{test_user_id}:c456'},
            user_id=str(test_user_id),
            google_resource_name='people/c456',
        )

        assert contact.display_name is None
        assert contact.email_addresses == []
        assert contact.phone_numbers == []

    def test_contact_record_json_ld_fields(self, test_user_id: UUID):
        """Test that JSON-LD fields are properly serialized."""
        contact = ContactRecord(
            **{'@id': f'urn:continuum:contact:{test_user_id}:c789'},
            user_id=str(test_user_id),
            google_resource_name='people/c789',
            display_name='Test User',
        )

        # Serialize with aliases
        json_data = contact.model_dump(by_alias=True)

        assert '@context' in json_data
        assert '@type' in json_data
        assert '@id' in json_data
        assert json_data['@type'] == 'Contact'
        assert 'continuum' in json_data['@context']


class TestContactsSyncService:
    """Tests for ContactsSyncService."""

    def test_extract_contact_id(self, mock_storage_service):
        """Test extracting contact ID from resource name."""
        service = ContactsSyncService(storage_service=mock_storage_service)

        assert service._extract_contact_id('people/c123456') == 'c123456'
        assert service._extract_contact_id('people/c987654321') == 'c987654321'
        assert service._extract_contact_id('c123') == 'c123'

    def test_parse_google_contact_full(self, test_user_id: UUID, mock_storage_service):
        """Test parsing a full Google contact."""
        service = ContactsSyncService(storage_service=mock_storage_service)

        contact = service._parse_google_contact(SAMPLE_GOOGLE_CONTACT, test_user_id)

        assert contact.display_name == 'John Doe'
        assert contact.given_name == 'John'
        assert contact.family_name == 'Doe'
        assert contact.google_resource_name == 'people/c123456789'

        # Check emails
        assert len(contact.email_addresses) == 2
        assert contact.email_addresses[0]['value'] == 'john.doe@example.com'
        assert contact.email_addresses[0]['type'] == 'work'
        assert contact.email_addresses[0]['primary'] is True

        # Check phones
        assert len(contact.phone_numbers) == 1
        assert contact.phone_numbers[0]['value'] == '+1-555-123-4567'

        # Check organizations
        assert len(contact.organizations) == 1
        assert contact.organizations[0]['name'] == 'Acme Corp'
        assert contact.organizations[0]['title'] == 'Software Engineer'

        # Check photo
        assert contact.photo_url == 'https://lh3.googleusercontent.com/photo.jpg'

        # Check birthday
        assert contact.birthday == '1990-05-15'

        # Check addresses
        assert len(contact.addresses) == 1
        assert contact.addresses[0]['city'] == 'San Francisco'

        # Check etag
        assert contact.source_etag == '%EgoBAgkLLTc4MjU5NDEyOQ=='

        # Check URN format
        assert 'urn:continuum:contact:' in contact.id
        assert str(test_user_id) in contact.id

    def test_parse_google_contact_minimal(self, test_user_id: UUID, mock_storage_service):
        """Test parsing a minimal Google contact."""
        service = ContactsSyncService(storage_service=mock_storage_service)

        contact = service._parse_google_contact(SAMPLE_GOOGLE_CONTACT_MINIMAL, test_user_id)

        assert contact.display_name == 'Jane Smith'
        assert contact.given_name == 'Jane'
        assert contact.family_name is None  # Not in sample
        assert len(contact.email_addresses) == 1
        assert contact.phone_numbers == []
        assert contact.organizations == []
        assert contact.photo_url is None
        assert contact.birthday is None

    def test_parse_google_contact_empty(self, test_user_id: UUID, mock_storage_service):
        """Test parsing a Google contact with no data."""
        service = ContactsSyncService(storage_service=mock_storage_service)

        empty_contact = {
            'resourceName': 'people/cempty'
        }

        contact = service._parse_google_contact(empty_contact, test_user_id)

        assert contact.google_resource_name == 'people/cempty'
        assert contact.display_name is None
        assert contact.email_addresses == []

    @pytest.mark.asyncio
    async def test_store_contact(self, test_user_id: UUID, mock_storage_service):
        """Test storing a contact to storage."""
        # Set up mock to return expected path
        expected_path = f'users/{test_user_id}/raw/contact/c123.json'
        mock_storage_service.write_raw_data = AsyncMock(return_value=expected_path)

        service = ContactsSyncService(storage_service=mock_storage_service)

        contact = ContactRecord(
            **{'@id': f'urn:continuum:contact:{test_user_id}:c123'},
            user_id=str(test_user_id),
            google_resource_name='people/c123',
            display_name='Test Contact',
            email_addresses=[{'value': 'test@example.com', 'type': 'work'}],
            phone_numbers=[{'value': '+1-555-1234', 'type': 'mobile'}],
            organizations=[{'name': 'Test Corp', 'title': 'Engineer'}],
        )

        # Call store
        path, raw_item = await service._store_contact(contact, test_user_id)

        # Verify storage was called with correct arguments
        mock_storage_service.write_raw_data.assert_called_once()
        call_kwargs = mock_storage_service.write_raw_data.call_args[1]
        assert call_kwargs["user_id"] == test_user_id
        assert call_kwargs["data_type"] == "contact"
        assert call_kwargs["data_id"] == "c123"

        # Verify path format
        assert expected_path == path

        # Verify raw_item structure
        assert raw_item["id"] == "c123"
        assert raw_item["display_name"] == "Test Contact"
        assert raw_item["email_addresses"] == [{'value': 'test@example.com', 'type': 'work'}]
        assert raw_item["phone_numbers"] == [{'value': '+1-555-1234', 'type': 'mobile'}]
        assert raw_item["organizations"] == [{'name': 'Test Corp', 'title': 'Engineer'}]
        assert raw_item["source_type"] == "google_contacts"
        assert raw_item["source_integration"] == "contacts"

    @pytest.mark.asyncio
    async def test_sync_contacts_success(
        self,
        test_user_id: UUID,
        mock_storage_service,
        mock_credentials,
    ):
        """Test successful contacts sync."""
        service = ContactsSyncService(storage_service=mock_storage_service)

        # Mock Google People API
        mock_response = {
            'connections': [SAMPLE_GOOGLE_CONTACT, SAMPLE_GOOGLE_CONTACT_MINIMAL],
            'totalPeople': 2,
        }

        with patch.object(service, '_build_people_service') as mock_build:
            mock_service = MagicMock()
            mock_people = MagicMock()
            mock_connections = MagicMock()
            mock_list = MagicMock()

            mock_build.return_value = mock_service
            mock_service.people.return_value = mock_people
            mock_people.connections.return_value = mock_connections
            mock_connections.list.return_value = mock_list
            mock_list.execute.return_value = mock_response

            result = await service.sync_contacts(test_user_id, mock_credentials)

        assert result.total_contacts == 2
        assert result.synced_contacts == 2
        assert result.failed_contacts == 0
        assert len(result.errors) == 0

        # Verify raw_items
        assert len(result.raw_items) == 2
        # First contact (full data)
        assert result.raw_items[0]["id"] == "c123456789"
        assert result.raw_items[0]["display_name"] == "John Doe"
        assert result.raw_items[0]["source_type"] == "google_contacts"
        assert result.raw_items[0]["source_integration"] == "contacts"
        assert len(result.raw_items[0]["email_addresses"]) == 2
        assert len(result.raw_items[0]["phone_numbers"]) == 1
        assert len(result.raw_items[0]["organizations"]) == 1
        # Second contact (minimal data)
        assert result.raw_items[1]["id"] == "c987654321"
        assert result.raw_items[1]["display_name"] == "Jane Smith"

    @pytest.mark.asyncio
    async def test_sync_contacts_partial_failure(
        self,
        test_user_id: UUID,
        mock_storage_service,
        mock_credentials,
    ):
        """Test contacts sync with some failures."""
        service = ContactsSyncService(storage_service=mock_storage_service)

        # Make storage fail on second contact
        call_count = 0

        async def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise Exception("Storage error")
            return "test/path.json"

        mock_storage_service.write_raw_data = AsyncMock(side_effect=side_effect)

        mock_response = {
            'connections': [SAMPLE_GOOGLE_CONTACT, SAMPLE_GOOGLE_CONTACT_MINIMAL],
        }

        with patch.object(service, '_build_people_service') as mock_build:
            mock_service = MagicMock()
            mock_people = MagicMock()
            mock_connections = MagicMock()
            mock_list = MagicMock()

            mock_build.return_value = mock_service
            mock_service.people.return_value = mock_people
            mock_people.connections.return_value = mock_connections
            mock_connections.list.return_value = mock_list
            mock_list.execute.return_value = mock_response

            result = await service.sync_contacts(test_user_id, mock_credentials)

        assert result.total_contacts == 2
        assert result.synced_contacts == 1
        assert result.failed_contacts == 1
        assert len(result.errors) == 1
        assert 'Storage error' in result.errors[0]
        # Only successful contact should have raw_items
        assert len(result.raw_items) == 1
        assert result.raw_items[0]["id"] == "c123456789"

    @pytest.mark.asyncio
    async def test_sync_contacts_api_failure(
        self,
        test_user_id: UUID,
        mock_storage_service,
        mock_credentials,
    ):
        """Test contacts sync when API fails."""
        service = ContactsSyncService(storage_service=mock_storage_service)

        with patch.object(service, '_build_people_service') as mock_build:
            mock_service = MagicMock()
            mock_people = MagicMock()
            mock_connections = MagicMock()
            mock_list = MagicMock()

            mock_build.return_value = mock_service
            mock_service.people.return_value = mock_people
            mock_people.connections.return_value = mock_connections
            mock_connections.list.return_value = mock_list
            mock_list.execute.side_effect = Exception("API quota exceeded")

            result = await service.sync_contacts(test_user_id, mock_credentials)

        assert result.total_contacts == 0
        assert result.synced_contacts == 0
        assert len(result.errors) == 1
        assert 'API quota exceeded' in result.errors[0]

    @pytest.mark.asyncio
    async def test_sync_all_pagination(
        self,
        test_user_id: UUID,
        mock_storage_service,
        mock_credentials,
    ):
        """Test sync_all with pagination."""
        service = ContactsSyncService(storage_service=mock_storage_service)

        # First page
        page1_response = {
            'connections': [SAMPLE_GOOGLE_CONTACT],
            'nextPageToken': 'token123',
        }

        # Second page (no more pages)
        page2_response = {
            'connections': [SAMPLE_GOOGLE_CONTACT_MINIMAL],
        }

        call_count = 0

        def mock_execute():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return page1_response
            return page2_response

        with patch.object(service, '_build_people_service') as mock_build:
            mock_service = MagicMock()
            mock_people = MagicMock()
            mock_connections = MagicMock()
            mock_list = MagicMock()

            mock_build.return_value = mock_service
            mock_service.people.return_value = mock_people
            mock_people.connections.return_value = mock_connections
            mock_connections.list.return_value = mock_list
            mock_list.execute.side_effect = mock_execute

            result = await service.sync_all(test_user_id, mock_credentials)

        assert result.total_contacts == 2
        assert result.synced_contacts == 2
        assert call_count == 2  # Two API calls for two pages
        # Verify raw_items collected across pages
        assert len(result.raw_items) == 2
        assert result.raw_items[0]["id"] == "c123456789"
        assert result.raw_items[1]["id"] == "c987654321"


class TestSyncResult:
    """Tests for SyncResult model."""

    def test_sync_result_defaults(self):
        """Test SyncResult default values."""
        result = SyncResult()

        assert result.total_contacts == 0
        assert result.synced_contacts == 0
        assert result.failed_contacts == 0
        assert result.errors == []
        assert result.raw_items == []

    def test_sync_result_with_values(self):
        """Test SyncResult with values."""
        raw_items = [
            {
                "id": "c123",
                "display_name": "Test User",
                "email_addresses": [{"value": "test@example.com"}],
                "phone_numbers": [],
                "organizations": [],
                "source_type": "google_contacts",
                "source_integration": "contacts",
            }
        ]
        result = SyncResult(
            total_contacts=10,
            synced_contacts=8,
            failed_contacts=2,
            errors=['Error 1', 'Error 2'],
            raw_items=raw_items
        )

        assert result.total_contacts == 10
        assert result.synced_contacts == 8
        assert result.failed_contacts == 2
        assert len(result.errors) == 2
        assert len(result.raw_items) == 1
        assert result.raw_items[0]["id"] == "c123"
        assert result.raw_items[0]["source_type"] == "google_contacts"


class TestFactoryFunction:
    """Tests for factory functions."""

    def test_get_contacts_sync_service(self):
        """Test get_contacts_sync_service factory."""
        with patch('backend.integrations.google.contacts.get_storage_service') as mock_get_storage:
            mock_get_storage.return_value = MagicMock()

            service = get_contacts_sync_service()

            assert isinstance(service, ContactsSyncService)
            mock_get_storage.assert_called_once()

    def test_get_contacts_sync_service_with_override(self):
        """Test get_contacts_sync_service with storage override."""
        mock_storage = MagicMock()

        service = get_contacts_sync_service(storage_service=mock_storage)

        assert isinstance(service, ContactsSyncService)
        assert service._storage is mock_storage
