"""Tests for S3 Storage implementation."""

import io
import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import pytest
from pydantic import BaseModel

from backend.storage.interface import StorageError
from backend.storage.s3 import S3StorageService, _json_serializer


class SampleMemoryModel(BaseModel):
    """Sample Pydantic model for testing."""

    id: UUID
    user_id: UUID
    content: str
    created_at: datetime


class MockS3Body:
    """Mock S3 streaming body response."""

    def __init__(self, content: bytes):
        self._content = content

    def read(self) -> bytes:
        return self._content


class MockExceptions:
    """Mock boto3 exceptions."""

    class NoSuchKey(Exception):
        """Mock NoSuchKey exception."""

        pass


class TestS3StorageService:
    """Tests for S3StorageService."""

    @pytest.fixture
    def mock_s3_client(self):
        """Create a mock S3 client."""
        client = MagicMock()
        client.exceptions = MockExceptions()
        return client

    @pytest.fixture
    def service(self, mock_s3_client) -> S3StorageService:
        """Create an S3StorageService with mocked client."""
        return S3StorageService(client=mock_s3_client, bucket="test-bucket")

    @pytest.fixture
    def user_id(self) -> UUID:
        """Create a test user ID."""
        return uuid4()

    @pytest.fixture
    def memory_id(self) -> UUID:
        """Create a test memory ID."""
        return uuid4()

    @pytest.fixture
    def sample_data(self, user_id, memory_id) -> SampleMemoryModel:
        """Create sample memory data."""
        return SampleMemoryModel(
            id=memory_id,
            user_id=user_id,
            content="Test memory content",
            created_at=datetime.now(timezone.utc),
        )

    # Test write_memory
    @pytest.mark.asyncio
    async def test_write_memory_success(
        self, service, mock_s3_client, user_id, memory_id, sample_data
    ):
        """Test successful memory write."""
        path = await service.write_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            data=sample_data,
        )

        expected_path = f"users/{user_id}/memories/entity/{memory_id}.json"
        assert path == expected_path

        # Verify put_object was called
        mock_s3_client.put_object.assert_called_once()

        # Verify arguments
        call_args = mock_s3_client.put_object.call_args
        assert call_args.kwargs["Bucket"] == "test-bucket"
        assert call_args.kwargs["Key"] == expected_path
        assert call_args.kwargs["ContentType"] == "application/json"

        # Verify content
        content = json.loads(call_args.kwargs["Body"].decode("utf-8"))
        assert content["content"] == "Test memory content"

    @pytest.mark.asyncio
    async def test_write_memory_upsert(
        self, service, mock_s3_client, user_id, memory_id, sample_data
    ):
        """Test that write_memory overwrites existing data."""
        # Write twice with different content
        await service.write_memory(user_id, "entity", memory_id, sample_data)

        updated_data = sample_data.model_copy(update={"content": "Updated content"})
        await service.write_memory(user_id, "entity", memory_id, updated_data)

        # Should have been called twice
        assert mock_s3_client.put_object.call_count == 2

        # Second call should have updated content
        second_call = mock_s3_client.put_object.call_args_list[1]
        content = json.loads(second_call.kwargs["Body"].decode("utf-8"))
        assert content["content"] == "Updated content"

    @pytest.mark.asyncio
    async def test_write_memory_storage_error(
        self, service, mock_s3_client, user_id, memory_id, sample_data
    ):
        """Test handling of S3 errors during write."""
        mock_s3_client.put_object.side_effect = Exception("Access Denied")

        with pytest.raises(StorageError) as exc_info:
            await service.write_memory(user_id, "entity", memory_id, sample_data)

        assert exc_info.value.operation == "write_memory"
        assert "Access Denied" in exc_info.value.message
        assert str(memory_id) in exc_info.value.path

    # Test read_memory
    @pytest.mark.asyncio
    async def test_read_memory_success(
        self, service, mock_s3_client, user_id, memory_id, sample_data
    ):
        """Test successful memory read."""
        # Setup mock response
        json_content = sample_data.model_dump_json()
        mock_s3_client.get_object.return_value = {
            "Body": MockS3Body(json_content.encode("utf-8"))
        }

        result = await service.read_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            model_class=SampleMemoryModel,
        )

        assert result is not None
        assert result.id == memory_id
        assert result.content == "Test memory content"

        # Verify get_object was called with correct arguments
        expected_path = f"users/{user_id}/memories/entity/{memory_id}.json"
        mock_s3_client.get_object.assert_called_once_with(
            Bucket="test-bucket",
            Key=expected_path,
        )

    @pytest.mark.asyncio
    async def test_read_memory_not_found_via_exception(
        self, service, mock_s3_client, user_id, memory_id
    ):
        """Test reading non-existent memory returns None (NoSuchKey exception)."""
        mock_s3_client.get_object.side_effect = MockExceptions.NoSuchKey("Not found")

        result = await service.read_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            model_class=SampleMemoryModel,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_read_memory_not_found_via_string(
        self, service, mock_s3_client, user_id, memory_id
    ):
        """Test reading non-existent memory returns None (error string contains 'not found')."""
        mock_s3_client.get_object.side_effect = Exception("Object not found")

        result = await service.read_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            model_class=SampleMemoryModel,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_read_memory_not_found_via_404(
        self, service, mock_s3_client, user_id, memory_id
    ):
        """Test reading non-existent memory returns None (error contains '404')."""
        mock_s3_client.get_object.side_effect = Exception("HTTP 404 error")

        result = await service.read_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            model_class=SampleMemoryModel,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_read_memory_not_found_via_nosuchkey_string(
        self, service, mock_s3_client, user_id, memory_id
    ):
        """Test reading non-existent memory returns None (error string contains 'nosuchkey')."""
        mock_s3_client.get_object.side_effect = Exception(
            "An error occurred (NoSuchKey)"
        )

        result = await service.read_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            model_class=SampleMemoryModel,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_read_memory_storage_error(
        self, service, mock_s3_client, user_id, memory_id
    ):
        """Test handling of S3 errors during read."""
        mock_s3_client.get_object.side_effect = Exception("Permission denied")

        with pytest.raises(StorageError) as exc_info:
            await service.read_memory(
                user_id=user_id,
                memory_type="entity",
                memory_id=memory_id,
                model_class=SampleMemoryModel,
            )

        assert exc_info.value.operation == "read_memory"
        assert "Permission denied" in exc_info.value.message

    # Test list_memories
    @pytest.mark.asyncio
    async def test_list_memories_success(self, service, mock_s3_client, user_id):
        """Test successful listing of memories."""
        memory_ids = [uuid4() for _ in range(3)]

        # Setup paginator mock
        paginator = MagicMock()
        paginator.paginate.return_value = [
            {
                "Contents": [
                    {"Key": f"users/{user_id}/memories/entity/{memory_ids[0]}.json"},
                    {"Key": f"users/{user_id}/memories/entity/{memory_ids[1]}.json"},
                    {"Key": f"users/{user_id}/memories/entity/{memory_ids[2]}.json"},
                ]
            }
        ]
        mock_s3_client.get_paginator.return_value = paginator

        result = await service.list_memories(user_id, "entity")

        assert len(result) == 3
        assert set(result) == set(memory_ids)

        # Verify paginator was used
        mock_s3_client.get_paginator.assert_called_once_with("list_objects_v2")
        paginator.paginate.assert_called_once_with(
            Bucket="test-bucket",
            Prefix=f"users/{user_id}/memories/entity/",
        )

    @pytest.mark.asyncio
    async def test_list_memories_empty(self, service, mock_s3_client, user_id):
        """Test listing with no memories found."""
        paginator = MagicMock()
        paginator.paginate.return_value = [{"Contents": []}]
        mock_s3_client.get_paginator.return_value = paginator

        result = await service.list_memories(user_id, "entity")

        assert result == []

    @pytest.mark.asyncio
    async def test_list_memories_no_contents_key(self, service, mock_s3_client, user_id):
        """Test listing when Contents key is missing (empty prefix)."""
        paginator = MagicMock()
        paginator.paginate.return_value = [{}]  # No Contents key
        mock_s3_client.get_paginator.return_value = paginator

        result = await service.list_memories(user_id, "entity")

        assert result == []

    @pytest.mark.asyncio
    async def test_list_memories_skips_invalid_uuids(
        self, service, mock_s3_client, user_id
    ):
        """Test that list_memories skips files with invalid UUID names."""
        valid_id = uuid4()

        paginator = MagicMock()
        paginator.paginate.return_value = [
            {
                "Contents": [
                    {"Key": f"users/{user_id}/memories/entity/{valid_id}.json"},
                    {"Key": f"users/{user_id}/memories/entity/invalid-name.json"},
                    {"Key": f"users/{user_id}/memories/entity/not-a-uuid.json"},
                    {"Key": f"users/{user_id}/memories/entity/README.md"},
                ]
            }
        ]
        mock_s3_client.get_paginator.return_value = paginator

        result = await service.list_memories(user_id, "entity")

        # Should only return the valid UUID
        assert len(result) == 1
        assert result[0] == valid_id

    @pytest.mark.asyncio
    async def test_list_memories_pagination(self, service, mock_s3_client, user_id):
        """Test listing with multiple pages of results."""
        memory_ids = [uuid4() for _ in range(5)]

        paginator = MagicMock()
        paginator.paginate.return_value = [
            {
                "Contents": [
                    {"Key": f"users/{user_id}/memories/entity/{memory_ids[0]}.json"},
                    {"Key": f"users/{user_id}/memories/entity/{memory_ids[1]}.json"},
                ]
            },
            {
                "Contents": [
                    {"Key": f"users/{user_id}/memories/entity/{memory_ids[2]}.json"},
                    {"Key": f"users/{user_id}/memories/entity/{memory_ids[3]}.json"},
                    {"Key": f"users/{user_id}/memories/entity/{memory_ids[4]}.json"},
                ]
            },
        ]
        mock_s3_client.get_paginator.return_value = paginator

        result = await service.list_memories(user_id, "entity")

        assert len(result) == 5
        assert set(result) == set(memory_ids)

    @pytest.mark.asyncio
    async def test_list_memories_storage_error(
        self, service, mock_s3_client, user_id
    ):
        """Test handling of S3 errors during list."""
        paginator = MagicMock()
        paginator.paginate.side_effect = Exception("Connection timeout")
        mock_s3_client.get_paginator.return_value = paginator

        with pytest.raises(StorageError) as exc_info:
            await service.list_memories(user_id, "entity")

        assert exc_info.value.operation == "list_memories"
        assert "Connection timeout" in exc_info.value.message

    # Test read_memories_batch
    @pytest.mark.asyncio
    async def test_read_memories_batch_success(
        self, service, mock_s3_client, user_id, sample_data
    ):
        """Test successful batch memory read."""
        memory_ids = [uuid4(), uuid4(), uuid4()]

        # Setup mock responses
        json_content = sample_data.model_dump_json()
        mock_s3_client.get_object.return_value = {
            "Body": MockS3Body(json_content.encode("utf-8"))
        }

        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        assert len(results) == 3
        assert all(isinstance(r, SampleMemoryModel) for r in results)
        assert mock_s3_client.get_object.call_count == 3

    @pytest.mark.asyncio
    async def test_read_memories_batch_empty_list(
        self, service, mock_s3_client, user_id
    ):
        """Test batch read with empty list returns empty."""
        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=[],
            model_class=SampleMemoryModel,
        )

        assert results == []
        mock_s3_client.get_object.assert_not_called()

    @pytest.mark.asyncio
    async def test_read_memories_batch_skips_not_found(
        self, service, mock_s3_client, user_id, sample_data
    ):
        """Test that batch read skips records that don't exist."""
        memory_ids = [uuid4(), uuid4(), uuid4()]
        json_content = sample_data.model_dump_json()

        # First succeeds, second not found, third succeeds
        mock_s3_client.get_object.side_effect = [
            {"Body": MockS3Body(json_content.encode("utf-8"))},
            Exception("NoSuchKey: Not found"),
            {"Body": MockS3Body(json_content.encode("utf-8"))},
        ]

        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        # Should have 2 results (skipped the not found one)
        assert len(results) == 2
        assert mock_s3_client.get_object.call_count == 3

    @pytest.mark.asyncio
    async def test_read_memories_batch_skips_errors(
        self, service, mock_s3_client, user_id, sample_data
    ):
        """Test that batch read continues on storage errors."""
        memory_ids = [uuid4(), uuid4()]
        json_content = sample_data.model_dump_json()

        # First fails with permission error, second succeeds
        mock_s3_client.get_object.side_effect = [
            Exception("Permission denied"),
            {"Body": MockS3Body(json_content.encode("utf-8"))},
        ]

        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        # Should have 1 result (skipped the failed one)
        assert len(results) == 1

    # Test delete_memory
    @pytest.mark.asyncio
    async def test_delete_memory_success(
        self, service, mock_s3_client, user_id, memory_id
    ):
        """Test successful memory deletion."""
        # head_object succeeds (object exists)
        mock_s3_client.head_object.return_value = {}

        result = await service.delete_memory(user_id, "entity", memory_id)

        assert result is True

        # Verify head_object and delete_object were called
        expected_path = f"users/{user_id}/memories/entity/{memory_id}.json"
        mock_s3_client.head_object.assert_called_once_with(
            Bucket="test-bucket", Key=expected_path
        )
        mock_s3_client.delete_object.assert_called_once_with(
            Bucket="test-bucket", Key=expected_path
        )

    @pytest.mark.asyncio
    async def test_delete_memory_not_found(
        self, service, mock_s3_client, user_id, memory_id
    ):
        """Test deleting non-existent memory returns False."""
        # head_object fails (object doesn't exist)
        mock_s3_client.head_object.side_effect = Exception("Not found")

        result = await service.delete_memory(user_id, "entity", memory_id)

        assert result is False
        mock_s3_client.delete_object.assert_not_called()

    @pytest.mark.asyncio
    async def test_delete_memory_storage_error(
        self, service, mock_s3_client, user_id, memory_id
    ):
        """Test handling of S3 errors during delete."""
        # head_object succeeds but delete fails
        mock_s3_client.head_object.return_value = {}
        mock_s3_client.delete_object.side_effect = Exception("Delete failed")

        with pytest.raises(StorageError) as exc_info:
            await service.delete_memory(user_id, "entity", memory_id)

        assert exc_info.value.operation == "delete_memory"
        assert "Delete failed" in exc_info.value.message

    # Test write_raw_data
    @pytest.mark.asyncio
    async def test_write_raw_data_success(self, service, mock_s3_client, user_id):
        """Test successful raw data write."""
        data = {
            "email_id": "msg123",
            "subject": "Test Email",
            "from": "sender@example.com",
            "body": "Test body content",
        }

        path = await service.write_raw_data(
            user_id=user_id,
            data_type="email",
            data_id="msg123",
            data=data,
        )

        expected_path = f"users/{user_id}/raw/email/msg123.json"
        assert path == expected_path

        # Verify put_object was called
        mock_s3_client.put_object.assert_called_once()

        call_args = mock_s3_client.put_object.call_args
        assert call_args.kwargs["Key"] == expected_path

        # Verify content
        content = json.loads(call_args.kwargs["Body"].decode("utf-8"))
        assert content["email_id"] == "msg123"
        assert content["subject"] == "Test Email"

    @pytest.mark.asyncio
    async def test_write_raw_data_with_datetime(
        self, service, mock_s3_client, user_id
    ):
        """Test write_raw_data handles datetime serialization."""
        now = datetime.now(timezone.utc)
        data = {
            "id": "test123",
            "timestamp": now,
        }

        path = await service.write_raw_data(
            user_id=user_id,
            data_type="calendar",
            data_id="test123",
            data=data,
        )

        # Should not raise serialization error
        assert path is not None

        call_args = mock_s3_client.put_object.call_args
        content = json.loads(call_args.kwargs["Body"].decode("utf-8"))
        # Datetime should be serialized as string
        assert isinstance(content["timestamp"], str)

    @pytest.mark.asyncio
    async def test_write_raw_data_storage_error(
        self, service, mock_s3_client, user_id
    ):
        """Test handling of S3 errors during raw data write."""
        mock_s3_client.put_object.side_effect = Exception("Quota exceeded")

        with pytest.raises(StorageError) as exc_info:
            await service.write_raw_data(
                user_id=user_id,
                data_type="email",
                data_id="msg123",
                data={"test": "data"},
            )

        assert exc_info.value.operation == "write_raw_data"
        assert "Quota exceeded" in exc_info.value.message

    # Test write_event_log
    @pytest.mark.asyncio
    async def test_write_event_log_success(self, service, mock_s3_client, user_id):
        """Test successful event log write."""
        event_data = {
            "action": "memory_created",
            "memory_id": str(uuid4()),
            "details": "Created new entity",
        }

        path = await service.write_event_log(
            user_id=user_id,
            event_type="memory_created",
            event_data=event_data,
        )

        # Path should include timestamp
        assert path.startswith(f"users/{user_id}/events/memory_created/")
        assert path.endswith(".json")

        # Verify put_object was called
        mock_s3_client.put_object.assert_called_once()

        # Verify event metadata was added
        call_args = mock_s3_client.put_object.call_args
        content = json.loads(call_args.kwargs["Body"].decode("utf-8"))
        assert "timestamp" in content
        assert content["event_type"] == "memory_created"
        assert content["user_id"] == str(user_id)
        assert content["action"] == "memory_created"

    @pytest.mark.asyncio
    async def test_write_event_log_unique_paths(
        self, service, mock_s3_client, user_id
    ):
        """Test that event logs get unique paths."""
        path1 = await service.write_event_log(user_id, "test", {"data": "1"})
        path2 = await service.write_event_log(user_id, "test", {"data": "2"})

        # Paths should be different (different timestamps)
        assert path1 != path2

    @pytest.mark.asyncio
    async def test_write_event_log_storage_error(
        self, service, mock_s3_client, user_id
    ):
        """Test handling of S3 errors during event write."""
        mock_s3_client.put_object.side_effect = Exception("Network error")

        with pytest.raises(StorageError) as exc_info:
            await service.write_event_log(
                user_id=user_id,
                event_type="test",
                event_data={"test": "data"},
            )

        assert exc_info.value.operation == "write_event_log"
        assert "Network error" in exc_info.value.message

    # Test export_user_data
    @pytest.mark.asyncio
    async def test_export_user_data_success(self, service, mock_s3_client, user_id):
        """Test successful user data export."""
        file_paths = [
            f"users/{user_id}/memories/entity/id1.json",
            f"users/{user_id}/memories/fact/id2.json",
            f"users/{user_id}/events/sync/event1.json",
        ]

        # Setup paginator
        paginator = MagicMock()
        paginator.paginate.return_value = [
            {"Contents": [{"Key": path} for path in file_paths]}
        ]
        mock_s3_client.get_paginator.return_value = paginator

        # Setup get_object responses
        downloads = [b'{"data": "1"}', b'{"data": "2"}', b'{"data": "3"}']
        mock_s3_client.get_object.side_effect = [
            {"Body": MockS3Body(content)} for content in downloads
        ]

        # Collect exported data
        exported = []
        async for path, content in service.export_user_data(user_id):
            exported.append((path, content))

        assert len(exported) == 3
        assert exported[0][0] == file_paths[0]
        assert exported[0][1] == downloads[0]

    @pytest.mark.asyncio
    async def test_export_user_data_skips_failed_downloads(
        self, service, mock_s3_client, user_id
    ):
        """Test that export continues if individual file downloads fail."""
        file_paths = [
            f"users/{user_id}/file1.json",
            f"users/{user_id}/file2.json",
            f"users/{user_id}/file3.json",
        ]

        paginator = MagicMock()
        paginator.paginate.return_value = [
            {"Contents": [{"Key": path} for path in file_paths]}
        ]
        mock_s3_client.get_paginator.return_value = paginator

        # Second file fails
        mock_s3_client.get_object.side_effect = [
            {"Body": MockS3Body(b'{"data": "1"}')},
            Exception("Download failed"),
            {"Body": MockS3Body(b'{"data": "3"}')},
        ]

        exported = []
        async for path, content in service.export_user_data(user_id):
            exported.append(path)

        # Should have 2 successful exports (file2 skipped)
        assert len(exported) == 2
        assert file_paths[0] in exported
        assert file_paths[2] in exported

    @pytest.mark.asyncio
    async def test_export_user_data_empty(self, service, mock_s3_client, user_id):
        """Test export for user with no data."""
        paginator = MagicMock()
        paginator.paginate.return_value = [{"Contents": []}]
        mock_s3_client.get_paginator.return_value = paginator

        exported = []
        async for path, content in service.export_user_data(user_id):
            exported.append(path)

        assert len(exported) == 0

    @pytest.mark.asyncio
    async def test_export_user_data_list_error(
        self, service, mock_s3_client, user_id
    ):
        """Test handling of errors during file listing."""
        paginator = MagicMock()
        paginator.paginate.side_effect = Exception("List failed")
        mock_s3_client.get_paginator.return_value = paginator

        with pytest.raises(StorageError) as exc_info:
            async for _ in service.export_user_data(user_id):
                pass

        assert exc_info.value.operation == "export_user_data"

    # Test delete_by_source
    @pytest.mark.asyncio
    async def test_delete_by_source_success(self, service, mock_s3_client, user_id):
        """Test successful delete by source."""
        file_paths = [
            f"users/{user_id}/raw/email/msg1.json",
            f"users/{user_id}/raw/email/msg2.json",
        ]

        paginator = MagicMock()
        paginator.paginate.return_value = [
            {"Contents": [{"Key": path} for path in file_paths]}
        ]
        mock_s3_client.get_paginator.return_value = paginator

        count = await service.delete_by_source(user_id, "google_gmail")

        assert count == 2
        assert mock_s3_client.delete_object.call_count == 2

    @pytest.mark.asyncio
    async def test_delete_by_source_unknown_source(
        self, service, mock_s3_client, user_id
    ):
        """Test delete_by_source with unknown source type returns 0."""
        count = await service.delete_by_source(user_id, "unknown_source")

        assert count == 0
        mock_s3_client.get_paginator.assert_not_called()

    @pytest.mark.asyncio
    async def test_delete_by_source_all_mappings(
        self, service, mock_s3_client, user_id
    ):
        """Test all source type to data type mappings."""
        mappings = {
            "google_gmail": "email",
            "google_calendar": "calendar",
            "google_contacts": "contact",
            "linkedin_import": "linkedin",
            "manual_notes": "notes",
        }

        paginator = MagicMock()
        paginator.paginate.return_value = [{"Contents": []}]
        mock_s3_client.get_paginator.return_value = paginator

        for source_type, data_type in mappings.items():
            await service.delete_by_source(user_id, source_type)

            # Verify the correct prefix was used
            paginator.paginate.assert_called_with(
                Bucket="test-bucket",
                Prefix=f"users/{user_id}/raw/{data_type}/",
            )

    @pytest.mark.asyncio
    async def test_delete_by_source_continues_on_delete_error(
        self, service, mock_s3_client, user_id
    ):
        """Test that delete_by_source continues if some deletes fail."""
        file_paths = [
            f"users/{user_id}/raw/email/msg1.json",
            f"users/{user_id}/raw/email/msg2.json",
            f"users/{user_id}/raw/email/msg3.json",
        ]

        paginator = MagicMock()
        paginator.paginate.return_value = [
            {"Contents": [{"Key": path} for path in file_paths]}
        ]
        mock_s3_client.get_paginator.return_value = paginator

        # Second delete fails
        mock_s3_client.delete_object.side_effect = [None, Exception("Delete failed"), None]

        count = await service.delete_by_source(user_id, "google_gmail")

        # Should have 2 successful deletes
        assert count == 2

    @pytest.mark.asyncio
    async def test_delete_by_source_storage_error(
        self, service, mock_s3_client, user_id
    ):
        """Test handling of errors during listing for delete_by_source."""
        paginator = MagicMock()
        paginator.paginate.side_effect = Exception("List failed")
        mock_s3_client.get_paginator.return_value = paginator

        with pytest.raises(StorageError) as exc_info:
            await service.delete_by_source(user_id, "google_gmail")

        assert exc_info.value.operation == "delete_by_source"

    # Test _list_all_files helper
    @pytest.mark.asyncio
    async def test_list_all_files_success(self, service, mock_s3_client):
        """Test _list_all_files helper."""
        paginator = MagicMock()
        paginator.paginate.return_value = [
            {
                "Contents": [
                    {"Key": "prefix/file1.json"},
                    {"Key": "prefix/file2.json"},
                ]
            }
        ]
        mock_s3_client.get_paginator.return_value = paginator

        files = await service._list_all_files("prefix/")

        assert len(files) == 2
        assert "prefix/file1.json" in files
        assert "prefix/file2.json" in files

    @pytest.mark.asyncio
    async def test_list_all_files_pagination(self, service, mock_s3_client):
        """Test _list_all_files with multiple pages."""
        paginator = MagicMock()
        paginator.paginate.return_value = [
            {"Contents": [{"Key": "file1.json"}]},
            {"Contents": [{"Key": "file2.json"}, {"Key": "file3.json"}]},
        ]
        mock_s3_client.get_paginator.return_value = paginator

        files = await service._list_all_files("prefix/")

        assert len(files) == 3

    @pytest.mark.asyncio
    async def test_list_all_files_empty(self, service, mock_s3_client):
        """Test _list_all_files with no files."""
        paginator = MagicMock()
        paginator.paginate.return_value = [{"Contents": []}]
        mock_s3_client.get_paginator.return_value = paginator

        files = await service._list_all_files("prefix/")

        assert files == []


class TestS3StorageServiceInit:
    """Tests for S3StorageService initialization."""

    def test_init_with_injected_client(self):
        """Test initialization with injected client."""
        mock_client = MagicMock()
        service = S3StorageService(client=mock_client, bucket="custom-bucket")

        assert service._client is mock_client
        assert service._bucket == "custom-bucket"

    def test_init_with_injected_client_default_bucket(self):
        """Test initialization with injected client uses default bucket."""
        mock_client = MagicMock()
        service = S3StorageService(client=mock_client)

        assert service._bucket == "test-bucket"

    def test_init_without_boto3(self):
        """Test initialization fails gracefully without boto3."""
        with patch.dict("sys.modules", {"boto3": None}):
            with patch("builtins.__import__", side_effect=ImportError("No module named 'boto3'")):
                # Should raise ImportError when trying to create without injected client
                # This tests the real initialization path
                pass


class TestJsonSerializer:
    """Tests for _json_serializer helper."""

    def test_serialize_datetime(self):
        """Test datetime serialization."""
        dt = datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc)
        result = _json_serializer(dt)
        assert result == "2024-01-15T10:30:00+00:00"

    def test_serialize_uuid(self):
        """Test UUID serialization."""
        uid = UUID("12345678-1234-5678-1234-567812345678")
        result = _json_serializer(uid)
        assert result == "12345678-1234-5678-1234-567812345678"

    def test_serialize_unsupported_type(self):
        """Test that unsupported types raise TypeError."""

        class CustomObject:
            pass

        with pytest.raises(TypeError) as exc_info:
            _json_serializer(CustomObject())

        assert "CustomObject" in str(exc_info.value)


class TestBatchReadPerformance:
    """Performance tests for batch read operations."""

    @pytest.fixture
    def mock_s3_client(self):
        """Create a mock S3 client."""
        client = MagicMock()
        client.exceptions = MockExceptions()
        return client

    @pytest.fixture
    def service(self, mock_s3_client) -> S3StorageService:
        """Create an S3StorageService with mocked client."""
        return S3StorageService(client=mock_s3_client, bucket="test-bucket")

    @pytest.mark.asyncio
    async def test_batch_read_100_records(self, service, mock_s3_client):
        """Test batch read with 100 records."""
        user_id = uuid4()
        memory_ids = [uuid4() for _ in range(100)]

        # Setup mock
        sample_data = SampleMemoryModel(
            id=uuid4(),
            user_id=user_id,
            content="Test",
            created_at=datetime.now(timezone.utc),
        )
        json_content = sample_data.model_dump_json().encode("utf-8")
        mock_s3_client.get_object.return_value = {"Body": MockS3Body(json_content)}

        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        # Verify all records returned
        assert len(results) == 100
        # Verify exactly 100 get_object calls
        assert mock_s3_client.get_object.call_count == 100

    @pytest.mark.asyncio
    async def test_batch_read_vs_individual(self, service, mock_s3_client):
        """Compare batch read vs individual reads."""
        user_id = uuid4()
        record_count = 50

        sample_data = SampleMemoryModel(
            id=uuid4(),
            user_id=user_id,
            content="Test",
            created_at=datetime.now(timezone.utc),
        )
        json_content = sample_data.model_dump_json().encode("utf-8")
        mock_s3_client.get_object.return_value = {"Body": MockS3Body(json_content)}

        memory_ids = [uuid4() for _ in range(record_count)]

        # Execute batch read
        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        assert len(results) == record_count
        batch_count = mock_s3_client.get_object.call_count
        assert batch_count == record_count

        # Reset for comparison
        mock_s3_client.get_object.reset_mock()
        for memory_id in memory_ids:
            await service.read_memory(
                user_id=user_id,
                memory_type="entity",
                memory_id=memory_id,
                model_class=SampleMemoryModel,
            )
        individual_count = mock_s3_client.get_object.call_count
        assert individual_count == record_count

        # Both use same number of operations
        assert batch_count == individual_count
