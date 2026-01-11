"""Tests for Gmail sync service."""

import base64
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
from googleapiclient.errors import HttpError

from backend.integrations.google.gmail import (
    DEFAULT_BATCH_SIZE,
    GmailSyncError,
    GmailSyncService,
    get_gmail_sync_service,
)


class TestGmailSyncService:
    """Tests for GmailSyncService."""

    @pytest.fixture
    def mock_credentials(self):
        """Create mock Google credentials."""
        return MagicMock()

    @pytest.fixture
    def user_id(self) -> UUID:
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def mock_storage(self):
        """Create a mock storage service."""
        storage = MagicMock()
        storage.write_raw_data = AsyncMock(return_value="test/path.json")
        storage.write_event_log = AsyncMock(return_value="test/event.json")
        return storage

    @pytest.fixture
    def mock_memory_service(self):
        """Create a mock memory service."""
        memory = MagicMock()
        memory.save_evidence = AsyncMock(return_value="test-evidence-urn")
        return memory

    @pytest.fixture
    def service(self, mock_credentials, user_id, mock_storage, mock_memory_service):
        """Create a GmailSyncService with mocked dependencies."""
        with patch("backend.integrations.google.gmail.build") as mock_build:
            mock_gmail = MagicMock()
            mock_build.return_value = mock_gmail

            svc = GmailSyncService(
                mock_credentials, user_id, mock_storage, mock_memory_service
            )
            svc._service = mock_gmail
            return svc

    def _create_mock_message(
        self,
        message_id: str = "msg123",
        subject: str = "Test Subject",
        from_addr: str = "sender@example.com",
        to_addr: str = "recipient@example.com",
        body: str = "Hello, this is a test email.",
        thread_id: str = "thread123",
    ) -> dict:
        """Create a mock Gmail message object."""
        # Encode body as base64url
        encoded_body = base64.urlsafe_b64encode(body.encode()).decode().rstrip("=")
        
        return {
            "id": message_id,
            "threadId": thread_id,
            "labelIds": ["INBOX", "UNREAD"],
            "snippet": body[:50],
            "historyId": "12345",
            "internalDate": "1704067200000",
            "sizeEstimate": 1024,
            "payload": {
                "headers": [
                    {"name": "From", "value": from_addr},
                    {"name": "To", "value": to_addr},
                    {"name": "Subject", "value": subject},
                    {"name": "Date", "value": "Mon, 1 Jan 2024 00:00:00 +0000"},
                    {"name": "Message-ID", "value": f"<{message_id}@example.com>"},
                ],
                "body": {"data": encoded_body},
            },
        }

    @pytest.mark.asyncio
    async def test_sync_messages_success(
        self, service, mock_storage, mock_memory_service, user_id
    ):
        """Test successful message sync."""
        # Setup mock responses
        mock_message = self._create_mock_message()

        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg123", "threadId": "thread123"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        # Execute sync
        paths, raw_items = await service.sync_messages(max_results=10)

        # Verify storage was called
        assert len(paths) == 1
        mock_storage.write_raw_data.assert_called_once()
        call_args = mock_storage.write_raw_data.call_args
        assert call_args[1]["user_id"] == user_id
        assert call_args[1]["data_type"] == "email"

        # Verify EvidenceRecord was created via MemoryService
        mock_memory_service.save_evidence.assert_called_once()
        save_call_args = mock_memory_service.save_evidence.call_args
        assert save_call_args[0][0] == user_id  # user_id
        evidence = save_call_args[0][1]
        assert evidence.source_type == "email"
        assert evidence.source_integration == "gmail"
        assert evidence.source_id == "msg123"

        # Verify raw_items returned for extraction
        assert len(raw_items) == 1
        assert raw_items[0]["id"] == "msg123"
        assert raw_items[0]["subject"] == "Test Subject"
        assert raw_items[0]["from"] == "sender@example.com"
        assert raw_items[0]["to"] == "recipient@example.com"
        assert raw_items[0]["source_type"] == "google_gmail"
        assert raw_items[0]["source_integration"] == "gmail"

    @pytest.mark.asyncio
    async def test_sync_messages_with_query(self, service):
        """Test message sync with search query."""
        service._service.users().messages().list().execute.return_value = {"messages": []}

        await service.sync_messages(query="from:test@example.com")

        # Verify query was passed - use call_args to check the last call
        list_call = service._service.users().messages().list
        list_call.assert_called()
        # Find the call that has our query
        call_kwargs = list_call.call_args[1]
        assert call_kwargs.get("q") == "from:test@example.com"

    @pytest.mark.asyncio
    async def test_sync_messages_with_labels(self, service):
        """Test message sync with label filter."""
        service._service.users().messages().list().execute.return_value = {"messages": []}

        await service.sync_messages(label_ids=["INBOX", "IMPORTANT"])

        # Verify labels were passed
        list_call = service._service.users().messages().list
        list_call.assert_called()
        call_kwargs = list_call.call_args[1]
        assert call_kwargs.get("labelIds") == ["INBOX", "IMPORTANT"]

    @pytest.mark.asyncio
    async def test_sync_messages_empty_list(self, service):
        """Test sync with no messages found."""
        service._service.users().messages().list().execute.return_value = {"messages": []}

        paths, raw_items = await service.sync_messages()

        assert paths == []
        assert raw_items == []

    @pytest.mark.asyncio
    async def test_sync_messages_api_error(self, service):
        """Test handling of API errors during sync."""
        mock_response = MagicMock()
        mock_response.status = 403
        error = HttpError(mock_response, b"Rate limit exceeded")
        
        service._service.users().messages().list().execute.side_effect = error
        
        with pytest.raises(GmailSyncError) as exc_info:
            await service.sync_messages()
        
        assert exc_info.value.operation == "sync_messages"
        assert exc_info.value.details.get("status_code") == 403

    @pytest.mark.asyncio
    async def test_sync_messages_individual_message_error(self, service, mock_storage):
        """Test that individual message failures don't stop entire sync."""
        # Setup: first message succeeds, second fails
        service._service.users().messages().list().execute.return_value = {
            "messages": [
                {"id": "msg1", "threadId": "t1"},
                {"id": "msg2", "threadId": "t2"},
            ]
        }

        call_count = [0]

        def get_side_effect(**kwargs):
            mock = MagicMock()
            call_count[0] += 1
            if call_count[0] == 1:
                mock.execute.return_value = self._create_mock_message(message_id="msg1")
            else:
                mock.execute.side_effect = Exception("Failed to fetch message")
            return mock

        service._service.users().messages().get.side_effect = get_side_effect

        # Should not raise, should return partial results
        paths, raw_items = await service.sync_messages()
        assert len(paths) == 1
        assert len(raw_items) == 1

    def test_extract_body_simple(self, service):
        """Test body extraction from simple message."""
        payload = {
            "body": {
                "data": base64.urlsafe_b64encode(b"Simple body text").decode()
            }
        }
        
        body = service._extract_body(payload)
        
        assert body == "Simple body text"

    def test_extract_body_multipart(self, service):
        """Test body extraction from multipart message."""
        plain_text = base64.urlsafe_b64encode(b"Plain text version").decode()
        html_text = base64.urlsafe_b64encode(b"<html>HTML version</html>").decode()
        
        payload = {
            "parts": [
                {"mimeType": "text/plain", "body": {"data": plain_text}},
                {"mimeType": "text/html", "body": {"data": html_text}},
            ]
        }
        
        body = service._extract_body(payload)
        
        # Should prefer plain text
        assert body == "Plain text version"

    def test_extract_body_nested_multipart(self, service):
        """Test body extraction from nested multipart message."""
        plain_text = base64.urlsafe_b64encode(b"Nested plain text").decode()
        
        payload = {
            "parts": [
                {
                    "mimeType": "multipart/alternative",
                    "parts": [
                        {"mimeType": "text/plain", "body": {"data": plain_text}},
                    ],
                }
            ]
        }
        
        body = service._extract_body(payload)
        
        assert body == "Nested plain text"

    def test_extract_body_html_fallback(self, service):
        """Test body extraction falls back to HTML when no plain text."""
        html_text = base64.urlsafe_b64encode(b"<html>Only HTML</html>").decode()
        
        payload = {
            "parts": [
                {"mimeType": "text/html", "body": {"data": html_text}},
            ]
        }
        
        body = service._extract_body(payload)
        
        assert body == "<html>Only HTML</html>"

    def test_extract_body_empty(self, service):
        """Test body extraction with no body data."""
        payload = {}
        
        body = service._extract_body(payload)
        
        assert body == ""

    def test_decode_body_valid(self, service):
        """Test base64url decoding of body data."""
        encoded = base64.urlsafe_b64encode(b"Test message").decode()
        
        result = service._decode_body(encoded)
        
        assert result == "Test message"

    def test_decode_body_invalid(self, service):
        """Test handling of invalid base64 data returns empty string on exception."""
        # Single character can't be valid base64 and will raise binascii.Error
        result = service._decode_body("!")

        assert result == ""

    def test_get_sync_token(self, service):
        """Test getting sync token (history ID)."""
        service._service.users().getProfile().execute.return_value = {
            "emailAddress": "test@example.com",
            "historyId": "98765",
        }
        
        token = service.get_sync_token()
        
        assert token == "98765"

    def test_get_sync_token_api_error(self, service):
        """Test sync token error handling."""
        mock_response = MagicMock()
        mock_response.status = 401
        error = HttpError(mock_response, b"Unauthorized")
        
        service._service.users().getProfile().execute.side_effect = error
        
        with pytest.raises(GmailSyncError) as exc_info:
            service.get_sync_token()
        
        assert exc_info.value.operation == "get_sync_token"

    @pytest.mark.asyncio
    async def test_sync_incremental_success(self, service, mock_storage, user_id):
        """Test successful incremental sync."""
        mock_message = self._create_mock_message(message_id="newmsg")

        service._service.users().history().list().execute.return_value = {
            "history": [
                {
                    "messagesAdded": [
                        {"message": {"id": "newmsg", "threadId": "t1"}}
                    ]
                }
            ]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        paths, raw_items = await service.sync_incremental("12345")

        assert len(paths) == 1
        assert len(raw_items) == 1
        assert raw_items[0]["id"] == "newmsg"
        # sync_incremental calls _store_message which calls write_raw_data
        mock_storage.write_raw_data.assert_called_once()

    @pytest.mark.asyncio
    async def test_sync_incremental_no_new_messages(self, service):
        """Test incremental sync with no new messages."""
        service._service.users().history().list().execute.return_value = {
            "history": []
        }

        paths, raw_items = await service.sync_incremental("12345")

        assert paths == []
        assert raw_items == []

    @pytest.mark.asyncio
    async def test_sync_incremental_with_labels(self, service):
        """Test incremental sync with label filter."""
        service._service.users().history().list().execute.return_value = {"history": []}

        await service.sync_incremental("12345", label_ids=["INBOX"])

        list_call = service._service.users().history().list
        # Check that the call with correct kwargs happened
        list_call.assert_called_with(
            userId="me",
            startHistoryId="12345",
            historyTypes=["messageAdded"],
            labelIds=["INBOX"],
        )

    @pytest.mark.asyncio
    async def test_sync_incremental_expired_history(self, service, mock_storage):
        """Test fallback to full sync when history ID is expired."""
        # First call (incremental) fails with 404
        mock_response = MagicMock()
        mock_response.status = 404
        error = HttpError(mock_response, b"History ID expired")

        service._service.users().history().list().execute.side_effect = error

        # Full sync should work
        mock_message = self._create_mock_message()
        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg123"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        paths, raw_items = await service.sync_incremental("old_history_id")

        # Should have fallen back to full sync
        assert len(paths) == 1
        assert len(raw_items) == 1

    @pytest.mark.asyncio
    async def test_sync_incremental_deduplicates_messages(self, service, mock_storage):
        """Test that duplicate message IDs are deduplicated."""
        mock_message = self._create_mock_message(message_id="dup_msg")

        # Same message appears in multiple history entries
        service._service.users().history().list().execute.return_value = {
            "history": [
                {"messagesAdded": [{"message": {"id": "dup_msg"}}]},
                {"messagesAdded": [{"message": {"id": "dup_msg"}}]},
            ]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        paths, raw_items = await service.sync_incremental("12345")

        # Should only store once (deduplication via set)
        assert len(paths) == 1
        assert len(raw_items) == 1
        # sync_incremental calls _store_message which calls write_raw_data
        assert mock_storage.write_raw_data.call_count == 1


class TestGmailSyncServiceJsonLdFormat:
    """Tests for JSON-LD format compliance."""

    @pytest.fixture
    def mock_credentials(self):
        """Create mock Google credentials."""
        return MagicMock()

    @pytest.fixture
    def user_id(self) -> UUID:
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def mock_storage(self):
        """Create a mock storage service that captures written data."""
        storage = MagicMock()
        storage.written_data = []

        async def capture_write(user_id, data_type, data_id, data):
            storage.written_data.append(data)
            return "test/path.json"

        storage.write_raw_data = capture_write
        return storage

    @pytest.fixture
    def mock_memory_service(self):
        """Create a mock memory service."""
        memory = MagicMock()
        memory.save_evidence = AsyncMock(return_value="test-evidence-urn")
        return memory

    @pytest.fixture
    def service(self, mock_credentials, user_id, mock_storage, mock_memory_service):
        """Create a GmailSyncService with mocked dependencies."""
        with patch("backend.integrations.google.gmail.build") as mock_build:
            mock_gmail = MagicMock()
            mock_build.return_value = mock_gmail

            svc = GmailSyncService(
                mock_credentials, user_id, mock_storage, mock_memory_service
            )
            svc._service = mock_gmail
            return svc

    @pytest.mark.asyncio
    async def test_stored_message_has_jsonld_context(self, service, mock_storage, user_id):
        """Test that stored messages include JSON-LD @context."""
        encoded_body = base64.urlsafe_b64encode(b"Test body").decode()
        mock_message = {
            "id": "msg123",
            "threadId": "thread123",
            "labelIds": ["INBOX"],
            "snippet": "Test",
            "historyId": "12345",
            "internalDate": "1704067200000",
            "sizeEstimate": 100,
            "payload": {
                "headers": [
                    {"name": "From", "value": "test@example.com"},
                    {"name": "Subject", "value": "Test Subject"},
                ],
                "body": {"data": encoded_body},
            },
        }

        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg123"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        await service.sync_messages()

        # Check stored data has JSON-LD fields
        assert len(mock_storage.written_data) == 1
        record = mock_storage.written_data[0]

        assert "@context" in record
        assert "@type" in record
        assert record["@type"] == "EmailMessage"
        assert "@id" in record
        assert record["@id"].startswith("urn:continuum:email:")

    @pytest.mark.asyncio
    async def test_stored_message_includes_all_headers(self, service, mock_storage):
        """Test that stored messages include email headers."""
        encoded_body = base64.urlsafe_b64encode(b"Test body").decode()
        mock_message = {
            "id": "msg123",
            "threadId": "thread123",
            "labelIds": ["INBOX"],
            "snippet": "Test",
            "historyId": "12345",
            "internalDate": "1704067200000",
            "sizeEstimate": 100,
            "payload": {
                "headers": [
                    {"name": "From", "value": "sender@example.com"},
                    {"name": "To", "value": "recipient@example.com"},
                    {"name": "Cc", "value": "cc@example.com"},
                    {"name": "Subject", "value": "Test Subject"},
                    {"name": "Date", "value": "Mon, 1 Jan 2024 00:00:00 +0000"},
                    {"name": "Reply-To", "value": "reply@example.com"},
                    {"name": "Message-ID", "value": "<msg123@example.com>"},
                    {"name": "In-Reply-To", "value": "<parent@example.com>"},
                    {"name": "References", "value": "<ref1@example.com>"},
                ],
                "body": {"data": encoded_body},
            },
        }
        
        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg123"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message
        
        await service.sync_messages()

        record = mock_storage.written_data[0]

        assert record["from"] == "sender@example.com"
        assert record["to"] == "recipient@example.com"
        assert record["cc"] == "cc@example.com"
        assert record["subject"] == "Test Subject"
        assert record["replyTo"] == "reply@example.com"
        assert record["messageIdHeader"] == "<msg123@example.com>"
        assert record["inReplyTo"] == "<parent@example.com>"
        assert record["references"] == "<ref1@example.com>"


class TestGetGmailSyncService:
    """Tests for get_gmail_sync_service factory function."""

    def test_creates_service_with_credentials(self):
        """Test factory creates service with provided credentials."""
        mock_credentials = MagicMock()
        user_id = uuid4()
        mock_storage = MagicMock()
        mock_storage.write_event_log = AsyncMock()
        
        with patch("backend.integrations.google.gmail.build"):
            service = get_gmail_sync_service(mock_credentials, user_id, mock_storage)
        
        assert isinstance(service, GmailSyncService)
        assert service._user_id == user_id

    def test_creates_service_with_default_storage(self):
        """Test factory uses default storage when not provided."""
        mock_credentials = MagicMock()
        user_id = uuid4()
        
        with patch("backend.integrations.google.gmail.build"):
            with patch("backend.integrations.google.gmail.get_storage_service") as mock_get_storage:
                mock_storage = MagicMock()
                mock_get_storage.return_value = mock_storage
                
                service = get_gmail_sync_service(mock_credentials, user_id)
        
        mock_get_storage.assert_called_once()
        assert service._storage == mock_storage


class TestGmailSyncError:
    """Tests for GmailSyncError exception."""

    def test_error_message_format(self):
        """Test error message formatting."""
        error = GmailSyncError(
            message="API rate limit exceeded",
            operation="sync_messages",
            details={"retry_after": 60},
        )
        
        assert "sync_messages" in str(error)
        assert "API rate limit exceeded" in str(error)
        assert error.details == {"retry_after": 60}

    def test_error_without_details(self):
        """Test error without additional details."""
        error = GmailSyncError(
            message="Connection failed",
            operation="get_sync_token",
        )
        
        assert error.details == {}
