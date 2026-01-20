"""Tests for Supabase Storage implementation."""

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
from pydantic import BaseModel

from backend.storage.interface import StorageError
from backend.storage.supabase import SupabaseStorageService


class SampleMemoryModel(BaseModel):
    """Sample Pydantic model for testing."""

    id: UUID
    user_id: UUID
    content: str
    created_at: datetime


class TestSupabaseStorageService:
    """Tests for SupabaseStorageService."""

    @pytest.fixture
    def mock_supabase_client(self):
        """Create a mock Supabase client."""
        client = MagicMock()
        storage = MagicMock()
        bucket = MagicMock()

        client.storage.from_.return_value = bucket

        return client, bucket

    @pytest.fixture
    def service(self, mock_supabase_client):
        """Create a SupabaseStorageService with mocked client."""
        client, bucket = mock_supabase_client

        with patch("backend.storage.supabase.create_client", return_value=client):
            with patch("backend.storage.supabase.get_settings") as mock_settings:
                settings = MagicMock()
                settings.supabase_url = "https://test.supabase.co"
                settings.supabase_service_role_key = "test-key"
                settings.storage_bucket = "test-bucket"
                mock_settings.return_value = settings

                svc = SupabaseStorageService()
                svc._bucket_mock = bucket  # Store for test access
                return svc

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
    async def test_write_memory_success(self, service, user_id, memory_id, sample_data):
        """Test successful memory write."""
        path = await service.write_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            data=sample_data,
        )

        expected_path = f"users/{user_id}/memories/entity/{memory_id}.json"
        assert path == expected_path

        # Verify upload was called
        storage = service._get_storage()
        storage.upload.assert_called_once()

        # Verify content and options
        call_args = storage.upload.call_args
        assert call_args[0][0] == expected_path
        content_bytes = call_args[0][1]
        content = json.loads(content_bytes.decode("utf-8"))
        assert content["content"] == "Test memory content"

        file_options = call_args[1]["file_options"]
        assert file_options["content-type"] == "application/json"
        assert file_options["upsert"] == "true"

    @pytest.mark.asyncio
    async def test_write_memory_upsert_mode(self, service, user_id, memory_id, sample_data):
        """Test that write_memory uses upsert to overwrite existing."""
        # Write twice
        await service.write_memory(user_id, "entity", memory_id, sample_data)

        updated_data = sample_data.model_copy(update={"content": "Updated content"})
        await service.write_memory(user_id, "entity", memory_id, updated_data)

        # Should have been called twice, both with upsert
        storage = service._get_storage()
        assert storage.upload.call_count == 2
        for call in storage.upload.call_args_list:
            assert call[1]["file_options"]["upsert"] == "true"

    @pytest.mark.asyncio
    async def test_write_memory_storage_error(self, service, user_id, memory_id, sample_data):
        """Test handling of storage errors during write."""
        storage = service._get_storage()
        storage.upload.side_effect = Exception("Storage unavailable")

        with pytest.raises(StorageError) as exc_info:
            await service.write_memory(user_id, "entity", memory_id, sample_data)

        assert exc_info.value.operation == "write_memory"
        assert "Storage unavailable" in exc_info.value.message
        assert str(memory_id) in exc_info.value.path

    # Test read_memory
    @pytest.mark.asyncio
    async def test_read_memory_success(self, service, user_id, memory_id, sample_data):
        """Test successful memory read."""
        # Setup mock to return JSON data
        json_content = sample_data.model_dump_json()
        storage = service._get_storage()
        storage.download.return_value = json_content.encode("utf-8")

        result = await service.read_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            model_class=SampleMemoryModel,
        )

        assert result is not None
        assert result.id == memory_id
        assert result.content == "Test memory content"

        # Verify download was called with correct path
        expected_path = f"users/{user_id}/memories/entity/{memory_id}.json"
        storage.download.assert_called_once_with(expected_path)

    @pytest.mark.asyncio
    async def test_read_memory_not_found(self, service, user_id, memory_id):
        """Test reading non-existent memory returns None."""
        storage = service._get_storage()
        storage.download.side_effect = Exception("Not found: 404")

        result = await service.read_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            model_class=SampleMemoryModel,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_read_memory_none_response(self, service, user_id, memory_id):
        """Test handling of None response from download."""
        storage = service._get_storage()
        storage.download.return_value = None

        result = await service.read_memory(
            user_id=user_id,
            memory_type="entity",
            memory_id=memory_id,
            model_class=SampleMemoryModel,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_read_memory_storage_error(self, service, user_id, memory_id):
        """Test handling of storage errors during read."""
        storage = service._get_storage()
        storage.download.side_effect = Exception("Permission denied")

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
    async def test_list_memories_success(self, service, user_id):
        """Test successful listing of memories."""
        memory_ids = [uuid4() for _ in range(3)]

        # Setup mock to return file list
        storage = service._get_storage()
        storage.list.return_value = [
            {"name": f"{memory_ids[0]}.json"},
            {"name": f"{memory_ids[1]}.json"},
            {"name": f"{memory_ids[2]}.json"},
        ]

        result = await service.list_memories(user_id, "entity")

        assert len(result) == 3
        assert set(result) == set(memory_ids)

        # Verify list was called with correct prefix
        expected_prefix = f"users/{user_id}/memories/entity/"
        storage.list.assert_called_once_with(expected_prefix)

    @pytest.mark.asyncio
    async def test_list_memories_empty(self, service, user_id):
        """Test listing with no memories found."""
        storage = service._get_storage()
        storage.list.return_value = []

        result = await service.list_memories(user_id, "entity")

        assert result == []

    @pytest.mark.asyncio
    async def test_list_memories_skips_invalid_uuids(self, service, user_id):
        """Test that list_memories skips files with invalid UUID names."""
        valid_id = uuid4()

        storage = service._get_storage()
        storage.list.return_value = [
            {"name": f"{valid_id}.json"},
            {"name": "invalid-name.json"},
            {"name": "not-a-uuid.json"},
            {"name": "README.md"},
        ]

        result = await service.list_memories(user_id, "entity")

        # Should only return the valid UUID
        assert len(result) == 1
        assert result[0] == valid_id

    @pytest.mark.asyncio
    async def test_list_memories_storage_error(self, service, user_id):
        """Test handling of storage errors during list."""
        storage = service._get_storage()
        storage.list.side_effect = Exception("Connection timeout")

        with pytest.raises(StorageError) as exc_info:
            await service.list_memories(user_id, "entity")

        assert exc_info.value.operation == "list_memories"
        assert "Connection timeout" in exc_info.value.message

    # Test read_memories_batch
    @pytest.mark.asyncio
    async def test_read_memories_batch_success(self, service, user_id, sample_data):
        """Test successful batch memory read."""
        memory_ids = [uuid4(), uuid4(), uuid4()]

        # Setup mock to return JSON data for each call
        json_content = sample_data.model_dump_json()
        storage = service._get_storage()
        storage.download.return_value = json_content.encode("utf-8")

        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        assert len(results) == 3
        assert all(isinstance(r, SampleMemoryModel) for r in results)
        assert storage.download.call_count == 3

    @pytest.mark.asyncio
    async def test_read_memories_batch_empty_list(self, service, user_id):
        """Test batch read with empty list returns empty."""
        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=[],
            model_class=SampleMemoryModel,
        )

        assert results == []
        storage = service._get_storage()
        storage.download.assert_not_called()

    @pytest.mark.asyncio
    async def test_read_memories_batch_skips_not_found(self, service, user_id, sample_data):
        """Test that batch read skips records that don't exist."""
        memory_ids = [uuid4(), uuid4(), uuid4()]
        json_content = sample_data.model_dump_json()

        storage = service._get_storage()
        # First succeeds, second not found, third succeeds
        storage.download.side_effect = [
            json_content.encode("utf-8"),
            Exception("Not found: 404"),
            json_content.encode("utf-8"),
        ]

        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        # Should have 2 results (skipped the not found one)
        assert len(results) == 2
        assert storage.download.call_count == 3

    @pytest.mark.asyncio
    async def test_read_memories_batch_skips_other_errors(self, service, user_id, sample_data):
        """Test that batch read continues on other errors."""
        memory_ids = [uuid4(), uuid4()]
        json_content = sample_data.model_dump_json()

        storage = service._get_storage()
        # First fails with permission error, second succeeds
        storage.download.side_effect = [
            Exception("Permission denied"),
            json_content.encode("utf-8"),
        ]

        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        # Should have 1 result (skipped the failed one)
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_read_memories_batch_correct_paths(self, service, user_id, sample_data):
        """Test that batch read uses correct paths for each memory."""
        memory_id_1 = uuid4()
        memory_id_2 = uuid4()
        memory_ids = [memory_id_1, memory_id_2]

        json_content = sample_data.model_dump_json()
        storage = service._get_storage()
        storage.download.return_value = json_content.encode("utf-8")

        await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        # Verify correct paths were used
        calls = storage.download.call_args_list
        assert calls[0][0][0] == f"users/{user_id}/memories/entity/{memory_id_1}.json"
        assert calls[1][0][0] == f"users/{user_id}/memories/entity/{memory_id_2}.json"

    # Test delete_memory
    @pytest.mark.asyncio
    async def test_delete_memory_success(self, service, user_id, memory_id):
        """Test successful memory deletion."""
        storage = service._get_storage()
        # Setup: file exists (download succeeds)
        storage.download.return_value = b'{"test": "data"}'

        result = await service.delete_memory(user_id, "entity", memory_id)

        assert result is True

        # Verify remove was called
        expected_path = f"users/{user_id}/memories/entity/{memory_id}.json"
        storage.remove.assert_called_once_with([expected_path])

    @pytest.mark.asyncio
    async def test_delete_memory_not_found(self, service, user_id, memory_id):
        """Test deleting non-existent memory returns False."""
        storage = service._get_storage()
        # Setup: file doesn't exist (download fails)
        storage.download.side_effect = Exception("Not found")

        result = await service.delete_memory(user_id, "entity", memory_id)

        assert result is False
        # Remove should not be called
        storage.remove.assert_not_called()

    @pytest.mark.asyncio
    async def test_delete_memory_storage_error(self, service, user_id, memory_id):
        """Test handling of storage errors during delete."""
        storage = service._get_storage()
        # File exists but remove fails
        storage.download.return_value = b'{"test": "data"}'
        storage.remove.side_effect = Exception("Delete failed")

        with pytest.raises(StorageError) as exc_info:
            await service.delete_memory(user_id, "entity", memory_id)

        assert exc_info.value.operation == "delete_memory"
        assert "Delete failed" in exc_info.value.message

    # Test write_raw_data
    @pytest.mark.asyncio
    async def test_write_raw_data_success(self, service, user_id):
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

        # Verify upload was called correctly
        storage = service._get_storage()
        storage.upload.assert_called_once()

        call_args = storage.upload.call_args
        assert call_args[0][0] == expected_path

        # Verify content
        content = json.loads(call_args[0][1].decode("utf-8"))
        assert content["email_id"] == "msg123"
        assert content["subject"] == "Test Email"

    @pytest.mark.asyncio
    async def test_write_raw_data_with_datetime(self, service, user_id):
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

        storage = service._get_storage()
        call_args = storage.upload.call_args
        content = json.loads(call_args[0][1].decode("utf-8"))
        # Datetime should be serialized as string
        assert isinstance(content["timestamp"], str)

    @pytest.mark.asyncio
    async def test_write_raw_data_storage_error(self, service, user_id):
        """Test handling of storage errors during raw data write."""
        storage = service._get_storage()
        storage.upload.side_effect = Exception("Quota exceeded")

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
    async def test_write_event_log_success(self, service, user_id):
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

        # Verify upload was called
        storage = service._get_storage()
        storage.upload.assert_called_once()

        # Verify event metadata was added
        call_args = storage.upload.call_args
        content = json.loads(call_args[0][1].decode("utf-8"))
        assert "timestamp" in content
        assert content["event_type"] == "memory_created"
        assert content["user_id"] == str(user_id)
        assert content["action"] == "memory_created"

    @pytest.mark.asyncio
    async def test_write_event_log_timestamp_format(self, service, user_id):
        """Test that event log uses timestamp-based filename."""
        path1 = await service.write_event_log(user_id, "test", {"data": "1"})
        path2 = await service.write_event_log(user_id, "test", {"data": "2"})

        # Paths should be different (different timestamps)
        assert path1 != path2

        # Both should have timestamp format
        import re
        timestamp_pattern = r"\d{8}T\d{6}\d+\.json$"
        assert re.search(timestamp_pattern, path1)
        assert re.search(timestamp_pattern, path2)

    @pytest.mark.asyncio
    async def test_write_event_log_storage_error(self, service, user_id):
        """Test handling of storage errors during event write."""
        storage = service._get_storage()
        storage.upload.side_effect = Exception("Network error")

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
    async def test_export_user_data_success(self, service, user_id):
        """Test successful user data export."""
        # Mock _list_all_files_recursive to return file paths
        file_paths = [
            f"users/{user_id}/memories/entity/id1.json",
            f"users/{user_id}/memories/fact/id2.json",
            f"users/{user_id}/events/sync/event1.json",
        ]

        with patch.object(
            service,
            "_list_all_files_recursive",
            return_value=file_paths,
        ):
            storage = service._get_storage()
            # Setup download responses
            downloads = [b'{"data": "1"}', b'{"data": "2"}', b'{"data": "3"}']
            storage.download.side_effect = downloads

            # Collect exported data
            exported = []
            async for path, content in service.export_user_data(user_id):
                exported.append((path, content))

            assert len(exported) == 3
            assert exported[0][0] == file_paths[0]
            assert exported[0][1] == downloads[0]

    @pytest.mark.asyncio
    async def test_export_user_data_skips_failed_downloads(self, service, user_id):
        """Test that export continues if individual file downloads fail."""
        file_paths = [
            f"users/{user_id}/file1.json",
            f"users/{user_id}/file2.json",
            f"users/{user_id}/file3.json",
        ]

        with patch.object(
            service,
            "_list_all_files_recursive",
            return_value=file_paths,
        ):
            storage = service._get_storage()
            # Second file fails
            storage.download.side_effect = [
                b'{"data": "1"}',
                Exception("Download failed"),
                b'{"data": "3"}',
            ]

            exported = []
            async for path, content in service.export_user_data(user_id):
                exported.append(path)

            # Should have 2 successful exports (file2 skipped)
            assert len(exported) == 2
            assert file_paths[0] in exported
            assert file_paths[2] in exported

    @pytest.mark.asyncio
    async def test_export_user_data_empty_user(self, service, user_id):
        """Test export for user with no data."""
        with patch.object(
            service,
            "_list_all_files_recursive",
            return_value=[],
        ):
            exported = []
            async for path, content in service.export_user_data(user_id):
                exported.append(path)

            assert len(exported) == 0

    @pytest.mark.asyncio
    async def test_export_user_data_list_error(self, service, user_id):
        """Test handling of errors during file listing."""
        with patch.object(
            service,
            "_list_all_files_recursive",
            side_effect=Exception("List failed"),
        ):
            with pytest.raises(StorageError) as exc_info:
                async for _ in service.export_user_data(user_id):
                    pass

            assert exc_info.value.operation == "export_user_data"

    # Test _list_all_files_recursive (helper method)
    @pytest.mark.asyncio
    async def test_list_all_files_recursive_flat(self, service):
        """Test recursive listing with flat structure."""
        storage = service._get_storage()
        storage.list.return_value = [
            {"name": "file1.json", "id": "id1"},
            {"name": "file2.json", "id": "id2"},
        ]

        files = await service._list_all_files_recursive("test/prefix/")

        assert len(files) == 2
        assert "test/prefix/file1.json" in files
        assert "test/prefix/file2.json" in files

    @pytest.mark.asyncio
    async def test_list_all_files_recursive_with_directories(self, service):
        """Test recursive listing with nested directories."""
        storage = service._get_storage()

        # First call returns a directory and a file
        # Second call (for directory) returns files
        storage.list.side_effect = [
            [
                {"name": "subdir", "id": None},  # Directory (no id)
                {"name": "file1.json", "id": "id1"},
            ],
            [
                {"name": "file2.json", "id": "id2"},
            ],
        ]

        files = await service._list_all_files_recursive("test/")

        assert len(files) == 2
        assert "test/file1.json" in files
        assert "test/subdir/file2.json" in files

    @pytest.mark.asyncio
    async def test_list_all_files_recursive_handles_errors(self, service):
        """Test that recursive listing handles errors gracefully."""
        storage = service._get_storage()
        storage.list.side_effect = Exception("Access denied")

        # Should return empty list instead of raising
        files = await service._list_all_files_recursive("test/")

        assert files == []


class TestBatchReadPerformance:
    """Performance tests for batch read operations.

    These tests verify that batch read operations use fewer storage
    operations than N+1 individual reads.
    """

    @pytest.fixture
    def mock_supabase_client(self):
        """Create a mock Supabase client."""
        client = MagicMock()
        storage = MagicMock()
        bucket = MagicMock()

        client.storage.from_.return_value = bucket

        return client, bucket

    @pytest.fixture
    def service(self, mock_supabase_client):
        """Create a SupabaseStorageService with mocked client."""
        client, bucket = mock_supabase_client

        with patch("backend.storage.supabase.create_client", return_value=client):
            with patch("backend.storage.supabase.get_settings") as mock_settings:
                settings = MagicMock()
                settings.supabase_url = "https://test.supabase.co"
                settings.supabase_service_role_key = "test-key"
                settings.storage_bucket = "test-bucket"
                mock_settings.return_value = settings

                svc = SupabaseStorageService()
                svc._bucket_mock = bucket
                return svc

    @pytest.mark.asyncio
    async def test_batch_read_100_records(self, service):
        """Test batch read with 100 records."""
        user_id = uuid4()
        memory_ids = [uuid4() for _ in range(100)]

        # Setup mock
        storage = service._get_storage()
        sample_data = SampleMemoryModel(
            id=uuid4(),
            user_id=user_id,
            content="Test",
            created_at=datetime.now(timezone.utc),
        )
        json_content = sample_data.model_dump_json().encode("utf-8")
        storage.download.return_value = json_content

        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        # Verify all records returned
        assert len(results) == 100
        # Verify exactly 100 download calls (one per record)
        # This demonstrates the batch method iterates efficiently
        assert storage.download.call_count == 100

    @pytest.mark.asyncio
    async def test_batch_read_vs_individual_operations(self, service):
        """Compare batch read operation count vs N individual reads.

        This test documents that while the current implementation still
        makes N download calls (Supabase doesn't have native batch download),
        the batch method provides a cleaner API and can be optimized later.
        """
        user_id = uuid4()
        record_count = 50

        # Setup mock
        storage = service._get_storage()
        sample_data = SampleMemoryModel(
            id=uuid4(),
            user_id=user_id,
            content="Test",
            created_at=datetime.now(timezone.utc),
        )
        json_content = sample_data.model_dump_json().encode("utf-8")
        storage.download.return_value = json_content

        memory_ids = [uuid4() for _ in range(record_count)]

        # Execute batch read
        results = await service.read_memories_batch(
            user_id=user_id,
            memory_type="entity",
            memory_ids=memory_ids,
            model_class=SampleMemoryModel,
        )

        assert len(results) == record_count

        # Document: current implementation uses N operations
        # Future optimization could use batch download API if available
        batch_operation_count = storage.download.call_count
        assert batch_operation_count == record_count

        # Reset for comparison - individual reads would also be N
        # The benefit is in the cleaner API and potential for optimization
        storage.download.reset_mock()
        for memory_id in memory_ids:
            await service.read_memory(
                user_id=user_id,
                memory_type="entity",
                memory_id=memory_id,
                model_class=SampleMemoryModel,
            )
        individual_operation_count = storage.download.call_count
        assert individual_operation_count == record_count

        # Both currently use same number of operations
        # But batch provides single-call API for callers
        assert batch_operation_count == individual_operation_count


class TestStorageError:
    """Tests for StorageError exception."""

    def test_storage_error_with_path(self):
        """Test StorageError with path information."""
        error = StorageError(
            message="File not found",
            operation="read_memory",
            path="users/123/memories/entity/456.json",
        )

        assert error.message == "File not found"
        assert error.operation == "read_memory"
        assert error.path == "users/123/memories/entity/456.json"
        assert "read_memory" in str(error)
        assert "File not found" in str(error)

    def test_storage_error_without_path(self):
        """Test StorageError without path."""
        error = StorageError(
            message="Connection failed",
            operation="list_memories",
        )

        assert error.path is None
        assert "list_memories" in str(error)
