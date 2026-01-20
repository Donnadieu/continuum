"""AWS S3 Storage implementation stub for canonical JSON files.

This module provides a placeholder implementation for AWS S3 storage.
It is designed as a migration path from Supabase Storage to S3 for
production deployments requiring higher throughput or AWS integration.

Migration Path to AWS S3:
-------------------------
1. Install boto3: `uv add boto3`

2. Configure AWS credentials in Settings:
   - aws_access_key_id: str
   - aws_secret_access_key: str
   - aws_region: str = "us-east-1"
   - s3_bucket: str

3. Implement the S3StorageService class methods using boto3:
   - Use boto3.client('s3') for operations
   - Use put_object for write_memory and write_event_log
   - Use get_object for read_memory
   - Use list_objects_v2 for list_memories
   - Use delete_object for delete_memory
   - Use paginated list_objects_v2 for export_user_data

4. Update config.py:
   - Change storage_provider default to "s3"
   - Or set STORAGE_PROVIDER=s3 in environment

Example boto3 implementation pattern:

    import boto3
    from botocore.exceptions import ClientError

    class S3StorageService(StorageService):
        def __init__(self):
            settings = get_settings()
            self._client = boto3.client(
                's3',
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
                region_name=settings.aws_region,
            )
            self._bucket = settings.s3_bucket

        async def write_memory(self, user_id, memory_type, memory_id, data):
            path = self._build_memory_path(user_id, memory_type, memory_id)
            self._client.put_object(
                Bucket=self._bucket,
                Key=path,
                Body=data.model_dump_json().encode('utf-8'),
                ContentType='application/json',
            )
            return path
"""

from typing import AsyncGenerator, TypeVar
from uuid import UUID

from pydantic import BaseModel

from backend.storage.interface import StorageService

T = TypeVar("T", bound=BaseModel)


class S3StorageService(StorageService[T]):
    """AWS S3 Storage implementation stub.

    This implementation raises NotImplementedError for all methods.
    See module docstring for migration instructions.
    """

    def __init__(self) -> None:
        """Initialize the S3 Storage client stub."""
        # TODO: Implement with boto3 client initialization
        pass

    async def write_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        data: BaseModel,
    ) -> str:
        """Write a memory record to S3.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )

    async def read_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        model_class: type[T],
    ) -> T | None:
        """Read a memory record from S3.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )

    async def list_memories(
        self,
        user_id: UUID,
        memory_type: str,
    ) -> list[UUID]:
        """List all memory record IDs from S3.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )

    async def read_memories_batch(
        self,
        user_id: UUID,
        memory_type: str,
        memory_ids: list[UUID],
        model_class: type[T],
    ) -> list[T]:
        """Read multiple memory records from S3 in a batch.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )

    async def delete_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
    ) -> bool:
        """Delete a memory record from S3.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )

    async def write_raw_data(
        self,
        user_id: UUID,
        data_type: str,
        data_id: str,
        data: dict,
    ) -> str:
        """Write raw sync data to S3.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )

    async def write_event_log(
        self,
        user_id: UUID,
        event_type: str,
        event_data: dict,
    ) -> str:
        """Write an event log to S3.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )

    async def export_user_data(
        self,
        user_id: UUID,
    ) -> AsyncGenerator[tuple[str, bytes], None]:
        """Export all user data from S3.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )
        # This is needed for the async generator type hint
        # but will never be reached due to the raise above
        yield ("", b"")  # type: ignore[misc]

    async def delete_by_source(
        self,
        user_id: UUID,
        source_type: str,
    ) -> int:
        """Delete all data associated with a specific source type.

        Not implemented. See module docstring for migration instructions.

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        raise NotImplementedError(
            "S3 storage is not yet implemented. "
            "See backend/storage/s3.py for migration instructions."
        )
