"""Tests for contacts sync pagination and incremental sync.

These tests verify that the sync_contacts function correctly:
- Fetches all pages when multiple pages of contacts exist
- Saves sync token only after all pages are fetched
- Handles more than 100 contacts correctly
- Uses sync token for incremental sync
- Skips deleted contacts during incremental sync
"""

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from googleapiclient.errors import HttpError

from backend.services.sync.contacts_sync import (
    MAX_PAGE_SIZE,
    _process_contacts,
    sync_contacts,
)


@pytest.fixture
def mock_storage():
    """Create a mock storage service."""
    storage = MagicMock()
    storage.write_memory = AsyncMock(return_value="memories/path.json")
    return storage


@pytest.fixture
def mock_credentials():
    """Create mock Google OAuth credentials."""
    creds = MagicMock()
    creds.token = "test-token"
    creds.refresh_token = "test-refresh-token"
    return creds


@pytest.fixture
def sample_contact():
    """Create a sample contact from Google People API."""
    return {
        "resourceName": "people/c12345",
        "metadata": {"sources": [{"type": "CONTACT"}]},
        "names": [{"displayName": "John Doe", "givenName": "John", "familyName": "Doe"}],
        "emailAddresses": [{"value": "john@example.com", "type": "work"}],
        "phoneNumbers": [{"value": "+1-555-555-5555", "type": "mobile"}],
        "organizations": [{"name": "Acme Corp", "title": "Engineer"}],
    }


def create_contacts(count: int, start_id: int = 1) -> list[dict[str, Any]]:
    """Create a list of sample contacts."""
    contacts = []
    for i in range(count):
        contacts.append({
            "resourceName": f"people/c{start_id + i}",
            "metadata": {"sources": [{"type": "CONTACT"}]},
            "names": [{"displayName": f"Contact {start_id + i}"}],
            "emailAddresses": [{"value": f"contact{start_id + i}@example.com"}],
            "phoneNumbers": [{"value": f"+1-555-555-{(start_id + i) % 10000:04d}"}],
            "organizations": [{"name": f"Company {start_id + i}", "title": "Employee"}],
        })
    return contacts


class TestSyncContactsPagination:
    """Tests for sync_contacts pagination behavior."""

    @pytest.mark.asyncio
    async def test_single_page_fetches_all_contacts(
        self, mock_storage, mock_credentials, sample_contact
    ):
        """Test that a single page response is handled correctly."""
        user_id = uuid4()

        # Mock single page response with sync token
        mock_connections_list = MagicMock()
        mock_connections_list.execute.return_value = {
            "connections": [sample_contact],
            "nextSyncToken": "sync_token_123",
        }

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_contacts(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        assert items_synced == 1
        assert cursor == "sync_token_123"
        assert len(raw_items) == 1
        assert raw_items[0]["id"] == "people/c12345"

    @pytest.mark.asyncio
    async def test_pagination_fetches_all_pages(
        self, mock_storage, mock_credentials
    ):
        """Test that pagination loop fetches all pages of contacts."""
        user_id = uuid4()

        # Create contacts for 3 pages
        page1_contacts = create_contacts(1000, start_id=1)
        page2_contacts = create_contacts(1000, start_id=1001)
        page3_contacts = create_contacts(500, start_id=2001)  # Last page with fewer contacts

        # Track the execute calls
        call_count = 0

        def mock_execute():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return {"connections": page1_contacts, "nextPageToken": "page2_token"}
            elif call_count == 2:
                return {"connections": page2_contacts, "nextPageToken": "page3_token"}
            else:
                return {"connections": page3_contacts, "nextSyncToken": "final_sync_token"}

        mock_connections_list = MagicMock()
        mock_connections_list.execute.side_effect = mock_execute

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_contacts(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        # Should have fetched all 2500 contacts across 3 pages
        assert items_synced == 2500
        assert len(raw_items) == 2500
        # Sync token should only come from the final page
        assert cursor == "final_sync_token"
        # Verify all 3 pages were fetched
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_sync_token_captured_only_after_all_pages(
        self, mock_storage, mock_credentials
    ):
        """Test that sync token is captured only from the final page."""
        user_id = uuid4()

        # Page 1 has no sync token (there's more pages)
        page1_contacts = create_contacts(10, start_id=1)
        # Page 2 has the sync token (final page)
        page2_contacts = create_contacts(5, start_id=11)

        call_count = 0

        def mock_execute():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # First page has nextPageToken but no sync token
                return {"connections": page1_contacts, "nextPageToken": "next_page"}
            else:
                # Final page has sync token, no nextPageToken
                return {"connections": page2_contacts, "nextSyncToken": "final_token"}

        mock_connections_list = MagicMock()
        mock_connections_list.execute.side_effect = mock_execute

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_contacts(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        assert items_synced == 15
        # Must capture token from final page only
        assert cursor == "final_token"

    @pytest.mark.asyncio
    async def test_handles_more_than_100_contacts(
        self, mock_storage, mock_credentials
    ):
        """Test that sync correctly handles more than 100 contacts."""
        user_id = uuid4()

        # Create 350 contacts (more than 100, requires pagination)
        all_contacts = create_contacts(350)
        page1_contacts = all_contacts[:200]  # First 200
        page2_contacts = all_contacts[200:]  # Remaining 150

        call_count = 0

        def mock_execute():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return {"connections": page1_contacts, "nextPageToken": "page2_token"}
            else:
                return {"connections": page2_contacts, "nextSyncToken": "token_350"}

        mock_connections_list = MagicMock()
        mock_connections_list.execute.side_effect = mock_execute

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_contacts(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        # All 350 contacts should be synced
        assert items_synced == 350
        assert len(raw_items) == 350
        assert cursor == "token_350"

        # Verify we collected contacts from both pages
        contact_ids = [c["id"] for c in raw_items]
        assert "people/c1" in contact_ids
        assert "people/c350" in contact_ids


class TestSyncContactsIncrementalSync:
    """Tests for incremental sync using sync tokens."""

    @pytest.mark.asyncio
    async def test_incremental_sync_uses_sync_token(
        self, mock_storage, mock_credentials, sample_contact
    ):
        """Test that incremental sync uses the provided sync token."""
        user_id = uuid4()
        existing_sync_token = "previous_sync_token_abc"

        mock_connections_list = MagicMock()
        mock_connections_list.execute.return_value = {
            "connections": [sample_contact],
            "nextSyncToken": "new_sync_token_xyz",
        }

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_contacts(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=existing_sync_token,  # Pass existing token
            )

        # Verify connections.list was called with syncToken parameter
        mock_connections.list.assert_called_once()
        call_kwargs = mock_connections.list.call_args[1]
        assert call_kwargs["syncToken"] == existing_sync_token
        assert call_kwargs["resourceName"] == "people/me"
        assert call_kwargs["pageSize"] == MAX_PAGE_SIZE
        assert call_kwargs["requestSyncToken"] is True

        assert items_synced == 1
        assert cursor == "new_sync_token_xyz"

    @pytest.mark.asyncio
    async def test_full_sync_does_not_use_sync_token(
        self, mock_storage, mock_credentials, sample_contact
    ):
        """Test that full sync (no cursor) does not use syncToken parameter."""
        user_id = uuid4()

        mock_connections_list = MagicMock()
        mock_connections_list.execute.return_value = {
            "connections": [sample_contact],
            "nextSyncToken": "sync_token_full",
        }

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_contacts(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,  # No cursor - full sync
            )

        # Verify connections.list was called without syncToken
        mock_connections.list.assert_called_once()
        call_kwargs = mock_connections.list.call_args[1]
        assert "syncToken" not in call_kwargs
        assert call_kwargs["requestSyncToken"] is True
        assert call_kwargs["personFields"] == "names,emailAddresses,phoneNumbers,organizations"


class TestProcessContacts:
    """Tests for _process_contacts helper function."""

    @pytest.mark.asyncio
    async def test_process_contacts_extracts_correct_fields(
        self, mock_storage, sample_contact
    ):
        """Test that contact processing extracts the correct fields."""
        user_id = uuid4()

        items_synced, raw_items = await _process_contacts(
            [sample_contact], user_id, mock_storage
        )

        assert items_synced == 1
        assert len(raw_items) == 1

        raw_item = raw_items[0]
        assert raw_item["id"] == "people/c12345"
        assert raw_item["display_name"] == "John Doe"
        assert raw_item["email_addresses"] == ["john@example.com"]
        assert raw_item["phone_numbers"] == ["+1-555-555-5555"]
        assert raw_item["organizations"] == [{"name": "Acme Corp", "title": "Engineer"}]
        assert raw_item["source_type"] == "google_contacts"
        assert raw_item["source_integration"] == "contacts"

    @pytest.mark.asyncio
    async def test_process_contacts_skips_deleted(self, mock_storage):
        """Test that deleted contacts are skipped during incremental sync."""
        user_id = uuid4()

        deleted_contact = {
            "resourceName": "people/deleted123",
            "metadata": {"deleted": True},
        }

        active_contact = {
            "resourceName": "people/active456",
            "metadata": {"sources": [{"type": "CONTACT"}]},
            "names": [{"displayName": "Active User"}],
            "emailAddresses": [{"value": "active@example.com"}],
        }

        items_synced, raw_items = await _process_contacts(
            [deleted_contact, active_contact], user_id, mock_storage
        )

        # Only the active contact should be processed
        assert items_synced == 1
        assert len(raw_items) == 1
        assert raw_items[0]["id"] == "people/active456"

    @pytest.mark.asyncio
    async def test_process_contacts_handles_missing_fields(self, mock_storage):
        """Test that contacts with missing optional fields are handled."""
        user_id = uuid4()

        minimal_contact = {
            "resourceName": "people/minimal123",
            "metadata": {"sources": [{"type": "CONTACT"}]},
            # No names, emails, phones, or organizations
        }

        items_synced, raw_items = await _process_contacts(
            [minimal_contact], user_id, mock_storage
        )

        assert items_synced == 1
        assert len(raw_items) == 1
        raw_item = raw_items[0]
        assert raw_item["id"] == "people/minimal123"
        assert raw_item["display_name"] is None
        assert raw_item["email_addresses"] == []
        assert raw_item["phone_numbers"] == []
        assert raw_item["organizations"] == []

    @pytest.mark.asyncio
    async def test_process_contacts_empty_list(self, mock_storage):
        """Test that empty contact list is handled."""
        user_id = uuid4()

        items_synced, raw_items = await _process_contacts([], user_id, mock_storage)

        assert items_synced == 0
        assert len(raw_items) == 0
        mock_storage.write_memory.assert_not_called()


class TestMaxPageSize:
    """Tests for MAX_PAGE_SIZE constant."""

    def test_max_page_size_is_1000(self):
        """Test that MAX_PAGE_SIZE is set to API maximum."""
        assert MAX_PAGE_SIZE == 1000


class TestIntegration:
    """Integration tests for contacts sync flow."""

    @pytest.mark.asyncio
    async def test_end_to_end_sync_with_fixtures(
        self, mock_storage, mock_credentials
    ):
        """Test end-to-end sync flow with realistic data."""
        user_id = uuid4()

        # Create realistic fixture data
        fixture_contacts = [
            {
                "resourceName": "people/c001",
                "metadata": {"sources": [{"type": "CONTACT"}]},
                "names": [{"displayName": "Alice Smith", "givenName": "Alice", "familyName": "Smith"}],
                "emailAddresses": [
                    {"value": "alice@work.com", "type": "work"},
                    {"value": "alice@personal.com", "type": "home"},
                ],
                "phoneNumbers": [{"value": "+1-555-111-1111", "type": "mobile"}],
                "organizations": [{"name": "Tech Corp", "title": "Software Engineer"}],
            },
            {
                "resourceName": "people/c002",
                "metadata": {"sources": [{"type": "CONTACT"}]},
                "names": [{"displayName": "Bob Johnson"}],
                "emailAddresses": [{"value": "bob@example.com"}],
                "phoneNumbers": [],
                "organizations": [],
            },
            {
                "resourceName": "people/c003",
                "metadata": {"sources": [{"type": "CONTACT"}]},
                "names": [{"displayName": "Carol Williams"}],
                "emailAddresses": [],
                "phoneNumbers": [{"value": "+1-555-333-3333"}],
                "organizations": [{"name": "Design Studio", "title": "Designer"}],
            },
        ]

        mock_connections_list = MagicMock()
        mock_connections_list.execute.return_value = {
            "connections": fixture_contacts,
            "nextSyncToken": "integration_test_token",
        }

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_contacts(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor=None,
            )

        # Verify all contacts synced
        assert items_synced == 3
        assert cursor == "integration_test_token"
        assert len(raw_items) == 3

        # Verify storage was called for each contact
        assert mock_storage.write_memory.call_count == 3

        # Verify raw_items have correct structure
        for raw_item in raw_items:
            assert "id" in raw_item
            assert "display_name" in raw_item
            assert "source_type" in raw_item
            assert raw_item["source_type"] == "google_contacts"
            assert raw_item["source_integration"] == "contacts"

        # Verify first contact has multiple emails
        alice = next(r for r in raw_items if r["display_name"] == "Alice Smith")
        assert len(alice["email_addresses"]) == 2
        assert "alice@work.com" in alice["email_addresses"]
        assert "alice@personal.com" in alice["email_addresses"]


class TestSyncContacts410Error:
    """Tests for 410 error handling in contacts sync."""

    @pytest.mark.asyncio
    async def test_410_error_triggers_full_resync(
        self, mock_storage, mock_credentials, sample_contact
    ):
        """Test that 410 error triggers a full resync with cursor=None."""
        user_id = uuid4()
        call_count = 0

        def mock_execute():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # First call with sync token raises 410
                resp = MagicMock()
                resp.status = 410
                raise HttpError(resp, b"Sync token expired")
            else:
                # Retry without sync token succeeds
                return {
                    "connections": [sample_contact],
                    "nextSyncToken": "new_sync_token",
                }

        mock_connections_list = MagicMock()
        mock_connections_list.execute.side_effect = mock_execute

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            items_synced, cursor, raw_items = await sync_contacts(
                user_id=user_id,
                credentials=mock_credentials,
                storage=mock_storage,
                cursor="old_expired_token",
            )

        # Should have succeeded after retry
        assert items_synced == 1
        assert cursor == "new_sync_token"
        assert len(raw_items) == 1
        # Should have been called twice (first with token, then without)
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_non_410_error_is_raised(
        self, mock_storage, mock_credentials
    ):
        """Test that non-410 errors are re-raised."""
        user_id = uuid4()

        resp = MagicMock()
        resp.status = 500

        mock_connections_list = MagicMock()
        mock_connections_list.execute.side_effect = HttpError(resp, b"Internal error")

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            with pytest.raises(HttpError) as exc_info:
                await sync_contacts(
                    user_id=user_id,
                    credentials=mock_credentials,
                    storage=mock_storage,
                    cursor=None,
                )

        assert exc_info.value.status_code == 500

    @pytest.mark.asyncio
    async def test_persistent_410_does_not_cause_infinite_loop(
        self, mock_storage, mock_credentials
    ):
        """Test that persistent 410 error does not cause infinite recursion."""
        user_id = uuid4()
        call_count = 0

        def mock_execute():
            nonlocal call_count
            call_count += 1
            # Always raise 410
            resp = MagicMock()
            resp.status = 410
            raise HttpError(resp, b"Sync token expired")

        mock_connections_list = MagicMock()
        mock_connections_list.execute.side_effect = mock_execute

        mock_connections = MagicMock()
        mock_connections.list.return_value = mock_connections_list

        mock_people = MagicMock()
        mock_people.connections.return_value = mock_connections

        mock_service = MagicMock()
        mock_service.people.return_value = mock_people

        with patch("backend.services.sync.contacts_sync.build", return_value=mock_service):
            with pytest.raises(HttpError) as exc_info:
                await sync_contacts(
                    user_id=user_id,
                    credentials=mock_credentials,
                    storage=mock_storage,
                    cursor="token",
                )

        # Should only be called twice (original + one retry), then raise
        assert call_count == 2
        assert exc_info.value.status_code == 410
