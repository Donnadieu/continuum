"""AWS S3 Storage implementation for canonical JSON files.

This module provides an AWS S3 storage backend for the storage service.
It requires boto3 to be installed and AWS credentials to be configured.

Required Settings:
------------------
- aws_access_key_id: AWS access key ID
- aws_secret_access_key: AWS secret access key
- aws_region: AWS region (default: us-east-1)
- s3_bucket: S3 bucket name

Installation:
------------
    uv add boto3

Environment Variables:
---------------------
    AWS_ACCESS_KEY_ID=your-access-key
    AWS_SECRET_ACCESS_KEY=your-secret-key
    AWS_REGION=us-east-1
    S3_BUCKET=your-bucket-name
"""

import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, AsyncGenerator, TypeVar
from uuid import UUID

from pydantic import BaseModel

from backend.storage.interface import StorageError, StorageService

if TYPE_CHECKING:
    from mypy_boto3_s3.client import S3Client

T = TypeVar("T", bound=BaseModel)


class S3StorageService(StorageService[T]):
    """AWS S3 Storage implementation.

    Provides storage operations using AWS S3 as the backend.
    All data is stored as JSON files in the configured bucket.

    Path patterns:
        - Memories: users/{user_id}/memories/{type}/{id}.json
        - Raw data: users/{user_id}/raw/{type}/{id}.json
        - Events: users/{user_id}/events/{type}/{timestamp}.json
    """

    def __init__(
        self,
        client: "S3Client | None" = None,
        bucket: str | None = None,
    ) -> None:
        """Initialize the S3 Storage client.

        Args:
            client: Optional boto3 S3 client (for testing/injection).
                   If not provided, creates one from settings.
            bucket: Optional bucket name (for testing/injection).
                   If not provided, uses settings.s3_bucket.
        """
        if client is not None:
            self._client = client
            self._bucket = bucket or "test-bucket"
        else:
            # Import boto3 here to make it optional
            try:
                import boto3
                from botocore.config import Config
            except ImportError as e:
                raise ImportError(
                    "boto3 is required for S3 storage. Install with: uv add boto3"
                ) from e

            from backend.config import get_settings

            settings = get_settings()

            config = Config(
                retries={"max_attempts": 3, "mode": "adaptive"},
                connect_timeout=5,
                read_timeout=30,
            )

            self._client = boto3.client(
                "s3",
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
                region_name=settings.aws_region,
                config=config,
            )
            self._bucket = settings.s3_bucket

    async def write_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        data: BaseModel,
    ) -> str:
        """Write a memory record to S3.

        Args:
            user_id: The user's UUID.
            memory_type: Type of memory (e.g., "entity", "fact", "event").
            memory_id: Unique identifier for the memory record.
            data: Pydantic model containing the memory data.

        Returns:
            The S3 key where the record was written.

        Raises:
            StorageError: If the write operation fails.
        """
        path = self._build_memory_path(user_id, memory_type, memory_id)
        content = data.model_dump_json().encode("utf-8")

        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=path,
                Body=content,
                ContentType="application/json",
            )
            return path
        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="write_memory",
                path=path,
            ) from e

    async def read_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        model_class: type[T],
    ) -> T | None:
        """Read a memory record from S3.

        Args:
            user_id: The user's UUID.
            memory_type: Type of memory (e.g., "entity", "fact", "event").
            memory_id: Unique identifier for the memory record.
            model_class: Pydantic model class for deserialization.

        Returns:
            The deserialized Pydantic model, or None if not found.

        Raises:
            StorageError: If the read operation fails (other than not found).
        """
        path = self._build_memory_path(user_id, memory_type, memory_id)

        try:
            response = self._client.get_object(
                Bucket=self._bucket,
                Key=path,
            )
            content = response["Body"].read().decode("utf-8")
            return model_class.model_validate_json(content)
        except self._client.exceptions.NoSuchKey:
            return None
        except Exception as e:
            error_str = str(e).lower()
            if "nosuchkey" in error_str or "not found" in error_str or "404" in error_str:
                return None
            raise StorageError(
                message=str(e),
                operation="read_memory",
                path=path,
            ) from e

    async def list_memories(
        self,
        user_id: UUID,
        memory_type: str,
    ) -> list[UUID]:
        """List all memory record IDs from S3.

        Args:
            user_id: The user's UUID.
            memory_type: Type of memory to list (e.g., "entity", "fact").

        Returns:
            List of memory record UUIDs.

        Raises:
            StorageError: If the list operation fails.
        """
        prefix = f"users/{user_id}/memories/{memory_type}/"

        try:
            memory_ids: list[UUID] = []
            paginator = self._client.get_paginator("list_objects_v2")

            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                for obj in page.get("Contents", []):
                    key = obj.get("Key", "")
                    # Extract UUID from filename (e.g., "prefix/uuid.json")
                    filename = key.rsplit("/", 1)[-1]
                    if filename.endswith(".json"):
                        uuid_str = filename[:-5]  # Remove .json
                        try:
                            memory_ids.append(UUID(uuid_str))
                        except ValueError:
                            # Skip invalid UUIDs
                            pass

            return memory_ids
        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="list_memories",
                path=prefix,
            ) from e

    async def read_memories_batch(
        self,
        user_id: UUID,
        memory_type: str,
        memory_ids: list[UUID],
        model_class: type[T],
    ) -> list[T]:
        """Read multiple memory records from S3 in a batch.

        Args:
            user_id: The user's UUID.
            memory_type: Type of memory (e.g., "entity", "fact", "event").
            memory_ids: List of memory record UUIDs to read.
            model_class: Pydantic model class for deserialization.

        Returns:
            List of deserialized Pydantic models. Records that don't exist
            or fail to load are silently skipped.

        Raises:
            StorageError: If the batch read operation fails entirely.
        """
        if not memory_ids:
            return []

        results: list[T] = []

        for memory_id in memory_ids:
            try:
                record = await self.read_memory(
                    user_id=user_id,
                    memory_type=memory_type,
                    memory_id=memory_id,
                    model_class=model_class,
                )
                if record is not None:
                    results.append(record)
            except StorageError:
                # Skip failed reads in batch mode
                pass

        return results

    async def delete_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
    ) -> bool:
        """Delete a memory record from S3.

        Args:
            user_id: The user's UUID.
            memory_type: Type of memory (e.g., "entity", "fact", "event").
            memory_id: Unique identifier for the memory record.

        Returns:
            True if the record was deleted, False if it didn't exist.

        Raises:
            StorageError: If the delete operation fails.
        """
        path = self._build_memory_path(user_id, memory_type, memory_id)

        try:
            # Check if object exists first
            try:
                self._client.head_object(Bucket=self._bucket, Key=path)
            except Exception:
                return False

            # Delete the object
            self._client.delete_object(Bucket=self._bucket, Key=path)
            return True
        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="delete_memory",
                path=path,
            ) from e

    async def write_raw_data(
        self,
        user_id: UUID,
        data_type: str,
        data_id: str,
        data: dict,
    ) -> str:
        """Write raw sync data to S3.

        Args:
            user_id: The user's UUID.
            data_type: Type of raw data (e.g., "email", "calendar", "contact").
            data_id: External ID from the source system.
            data: Dictionary containing the raw data.

        Returns:
            The S3 key where the data was written.

        Raises:
            StorageError: If the write operation fails.
        """
        path = self._build_raw_data_path(user_id, data_type, data_id)

        try:
            content = json.dumps(data, default=_json_serializer).encode("utf-8")
            self._client.put_object(
                Bucket=self._bucket,
                Key=path,
                Body=content,
                ContentType="application/json",
            )
            return path
        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="write_raw_data",
                path=path,
            ) from e

    async def write_event_log(
        self,
        user_id: UUID,
        event_type: str,
        event_data: dict,
    ) -> str:
        """Write an event log to S3.

        Args:
            user_id: The user's UUID.
            event_type: Type of event (e.g., "memory_created", "sync_completed").
            event_data: Dictionary containing event details.

        Returns:
            The S3 key where the event was written.

        Raises:
            StorageError: If the write operation fails.
        """
        timestamp = datetime.now(timezone.utc)
        timestamp_str = timestamp.strftime("%Y%m%dT%H%M%S%f")
        path = f"{self._build_events_prefix(user_id, event_type)}{timestamp_str}.json"

        # Add metadata to event
        event_with_metadata = {
            **event_data,
            "timestamp": timestamp.isoformat(),
            "event_type": event_type,
            "user_id": str(user_id),
        }

        try:
            content = json.dumps(event_with_metadata, default=_json_serializer).encode(
                "utf-8"
            )
            self._client.put_object(
                Bucket=self._bucket,
                Key=path,
                Body=content,
                ContentType="application/json",
            )
            return path
        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="write_event_log",
                path=path,
            ) from e

    async def export_user_data(
        self,
        user_id: UUID,
    ) -> AsyncGenerator[tuple[str, bytes], None]:
        """Export all user data from S3.

        Args:
            user_id: The user's UUID.

        Yields:
            Tuples of (storage_path, file_content_bytes).

        Raises:
            StorageError: If the export operation fails.
        """
        prefix = self._build_user_prefix(user_id)

        try:
            file_paths = await self._list_all_files(prefix)

            for path in file_paths:
                try:
                    response = self._client.get_object(
                        Bucket=self._bucket,
                        Key=path,
                    )
                    content = response["Body"].read()
                    yield (path, content)
                except Exception:
                    # Skip files that fail to download
                    pass

        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="export_user_data",
                path=prefix,
            ) from e

    async def delete_by_source(
        self,
        user_id: UUID,
        source_type: str,
    ) -> int:
        """Delete all data associated with a specific source type.

        Source type to raw data type mapping:
        - google_gmail -> email
        - google_calendar -> calendar
        - google_contacts -> contact
        - linkedin_import -> linkedin
        - manual_notes -> notes

        Args:
            user_id: The user's UUID.
            source_type: The source type (e.g., "google_gmail").

        Returns:
            Number of records deleted.

        Raises:
            StorageError: If the delete operation fails.
        """
        # Map source type to raw data type
        data_type_map = {
            "google_gmail": "email",
            "google_calendar": "calendar",
            "google_contacts": "contact",
            "linkedin_import": "linkedin",
            "manual_notes": "notes",
        }

        data_type = data_type_map.get(source_type)
        if not data_type:
            return 0

        prefix = f"users/{user_id}/raw/{data_type}/"

        try:
            file_paths = await self._list_all_files(prefix)
            deleted_count = 0

            for path in file_paths:
                try:
                    self._client.delete_object(Bucket=self._bucket, Key=path)
                    deleted_count += 1
                except Exception:
                    # Continue deleting other files
                    pass

            return deleted_count
        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="delete_by_source",
                path=prefix,
            ) from e

    async def _list_all_files(self, prefix: str) -> list[str]:
        """List all files under a prefix.

        Args:
            prefix: The S3 prefix to list.

        Returns:
            List of file paths (keys).
        """
        file_paths: list[str] = []
        paginator = self._client.get_paginator("list_objects_v2")

        for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                key = obj.get("Key", "")
                if key:
                    file_paths.append(key)

        return file_paths


def _json_serializer(obj: Any) -> str:
    """JSON serializer for objects not serializable by default json code.

    Args:
        obj: Object to serialize.

    Returns:
        String representation of the object.

    Raises:
        TypeError: If the object type is not supported.
    """
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, UUID):
        return str(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")
