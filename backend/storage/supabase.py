"""Supabase Storage implementation for canonical JSON files.

This module provides a storage service implementation using Supabase Storage
as the backend for storing canonical JSON memory records.
"""

import json
from datetime import datetime, timezone
from typing import AsyncGenerator, TypeVar
from uuid import UUID

from pydantic import BaseModel
from supabase import Client, create_client

from backend.config import get_settings
from backend.storage.interface import StorageError, StorageService

T = TypeVar("T", bound=BaseModel)


class SupabaseStorageService(StorageService[T]):
    """Supabase Storage implementation of the StorageService.

    Uses Supabase Storage to store canonical JSON files with the following
    path structure:
        users/{user_id}/memories/{type}/{id}.json
        users/{user_id}/events/{event_type}/{timestamp}.json
    """

    def __init__(self) -> None:
        """Initialize the Supabase Storage client."""
        settings = get_settings()
        self._client: Client = create_client(
            settings.supabase_url,
            settings.supabase_service_role_key,
        )
        self._bucket = settings.storage_bucket

    def _get_storage(self):
        """Get the Supabase storage client for the configured bucket."""
        return self._client.storage.from_(self._bucket)

    async def write_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        data: BaseModel,
    ) -> str:
        """Write a memory record to Supabase Storage.

        Args:
            user_id: The user's UUID.
            memory_type: Type of memory (e.g., "entity", "fact", "event").
            memory_id: Unique identifier for the memory record.
            data: Pydantic model containing the memory data.

        Returns:
            The storage path where the record was written.

        Raises:
            StorageError: If the write operation fails.
        """
        path = self._build_memory_path(user_id, memory_type, memory_id)

        try:
            # Serialize to JSON with proper formatting
            json_content = data.model_dump_json(indent=2)
            content_bytes = json_content.encode("utf-8")

            # Upload to Supabase Storage with JSON content type
            # Using upsert=True to overwrite if exists
            self._get_storage().upload(
                path,
                content_bytes,
                file_options={
                    "content-type": "application/json",
                    "upsert": "true",
                },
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
        """Read a memory record from Supabase Storage.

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
            response = self._get_storage().download(path)

            if response is None:
                return None

            # Parse JSON and deserialize to model
            json_content = response.decode("utf-8")
            data = json.loads(json_content)
            return model_class.model_validate(data)

        except Exception as e:
            # Check if it's a not found error
            error_str = str(e).lower()
            if "not found" in error_str or "404" in error_str:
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
        """List all memory record IDs of a given type for a user.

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
            response = self._get_storage().list(prefix)

            memory_ids: list[UUID] = []
            for file_info in response:
                name = file_info.get("name", "")
                if name.endswith(".json"):
                    # Extract UUID from filename (remove .json extension)
                    uuid_str = name[:-5]
                    try:
                        memory_ids.append(UUID(uuid_str))
                    except ValueError:
                        # Skip files that don't have valid UUID names
                        continue

            return memory_ids

        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="list_memories",
                path=prefix,
            ) from e

    async def delete_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
    ) -> bool:
        """Delete a memory record from Supabase Storage.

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
            # Check if file exists first
            try:
                self._get_storage().download(path)
            except Exception:
                return False

            # Delete the file
            self._get_storage().remove([path])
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
        """Write raw sync data to Supabase Storage.

        Used for storing raw data from external sources (Gmail, Calendar, Contacts)
        before extraction processing.

        Path pattern: users/{user_id}/raw/{data_type}/{data_id}.json

        Args:
            user_id: The user's UUID.
            data_type: Type of raw data (e.g., "email", "calendar", "contact").
            data_id: External ID from the source system.
            data: Dictionary containing the raw data.

        Returns:
            The storage path where the data was written.

        Raises:
            StorageError: If the write operation fails.
        """
        path = self._build_raw_data_path(user_id, data_type, data_id)

        try:
            # Serialize to JSON with proper formatting
            json_content = json.dumps(data, indent=2, default=str)
            content_bytes = json_content.encode("utf-8")

            # Upload to Supabase Storage with upsert to allow updates
            self._get_storage().upload(
                path,
                content_bytes,
                file_options={
                    "content-type": "application/json",
                    "upsert": "true",
                },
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
        """Append an event to the user's event log.

        Events are stored with timestamp-based filenames for ordering.
        Path pattern: users/{user_id}/events/{event_type}/{timestamp}.json

        Args:
            user_id: The user's UUID.
            event_type: Type of event (e.g., "memory_created", "sync_completed").
            event_data: Dictionary containing event details.

        Returns:
            The storage path where the event was written.

        Raises:
            StorageError: If the write operation fails.
        """
        # Generate timestamp-based filename for ordering
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        prefix = self._build_events_prefix(user_id, event_type)
        path = f"{prefix}{timestamp}.json"

        try:
            # Add metadata to event
            event_with_metadata = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event_type": event_type,
                "user_id": str(user_id),
                **event_data,
            }

            # Serialize to JSON
            json_content = json.dumps(event_with_metadata, indent=2, default=str)
            content_bytes = json_content.encode("utf-8")

            # Upload to Supabase Storage
            self._get_storage().upload(
                path,
                content_bytes,
                file_options={
                    "content-type": "application/json",
                },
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
        """Export all data for a user as an async generator.

        Yields tuples of (path, content) for each file in the user's storage.
        This is designed for GDPR data export requests.

        Args:
            user_id: The user's UUID.

        Yields:
            Tuples of (storage_path, file_content_bytes).

        Raises:
            StorageError: If the export operation fails.
        """
        prefix = self._build_user_prefix(user_id)

        try:
            # List all files under the user's prefix recursively
            files = await self._list_all_files_recursive(prefix)

            for file_path in files:
                try:
                    content = self._get_storage().download(file_path)
                    if content is not None:
                        yield (file_path, content)
                except Exception:
                    # Skip files that can't be downloaded
                    continue

        except Exception as e:
            raise StorageError(
                message=str(e),
                operation="export_user_data",
                path=prefix,
            ) from e

    async def _list_all_files_recursive(self, prefix: str) -> list[str]:
        """Recursively list all files under a prefix.

        Args:
            prefix: The storage prefix to search under.

        Returns:
            List of file paths.
        """
        all_files: list[str] = []

        try:
            response = self._get_storage().list(prefix)

            for item in response:
                name = item.get("name", "")
                full_path = f"{prefix}{name}" if prefix else name

                # Check if it's a directory (has no extension and ends with /)
                if item.get("id") is None:
                    # It's a directory, recurse
                    nested_prefix = f"{full_path}/"
                    nested_files = await self._list_all_files_recursive(nested_prefix)
                    all_files.extend(nested_files)
                else:
                    # It's a file
                    all_files.append(full_path)

        except Exception:
            # Return what we have so far
            pass

        return all_files
