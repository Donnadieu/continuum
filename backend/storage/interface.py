"""Storage service interface for canonical JSON files.

This module defines the abstract base class for storage services and provides
a factory function to get the appropriate implementation based on configuration.
"""

from abc import ABC, abstractmethod
from typing import AsyncGenerator, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class StorageService(ABC, Generic[T]):
    """Abstract base class for storage services.

    Provides a consistent interface for reading and writing canonical JSON
    memory records to various storage backends (Supabase Storage, S3, etc.).

    All paths follow the pattern: users/{user_id}/memories/{type}/{id}.json
    """

    @abstractmethod
    async def write_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        data: BaseModel,
    ) -> str:
        """Write a memory record to storage.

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
        pass

    @abstractmethod
    async def read_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
        model_class: type[T],
    ) -> T | None:
        """Read a memory record from storage.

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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
    async def read_memories_batch(
        self,
        user_id: UUID,
        memory_type: str,
        memory_ids: list[UUID],
        model_class: type[T],
    ) -> list[T]:
        """Read multiple memory records from storage in a batch.

        This method is more efficient than calling read_memory in a loop
        for multiple records, as it can batch the underlying storage operations.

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
        pass

    @abstractmethod
    async def delete_memory(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
    ) -> bool:
        """Delete a memory record from storage.

        Args:
            user_id: The user's UUID.
            memory_type: Type of memory (e.g., "entity", "fact", "event").
            memory_id: Unique identifier for the memory record.

        Returns:
            True if the record was deleted, False if it didn't exist.

        Raises:
            StorageError: If the delete operation fails.
        """
        pass

    @abstractmethod
    async def write_raw_data(
        self,
        user_id: UUID,
        data_type: str,
        data_id: str,
        data: dict,
    ) -> str:
        """Write raw sync data to storage.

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
        pass

    @abstractmethod
    async def write_event_log(
        self,
        user_id: UUID,
        event_type: str,
        event_data: dict,
    ) -> str:
        """Append an event to the user's event log.

        Events are append-only logs for tracking changes and activities.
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
        pass

    @abstractmethod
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
        pass

    @abstractmethod
    async def delete_by_source(
        self,
        user_id: UUID,
        source_type: str,
    ) -> int:
        """Delete all data associated with a specific source type.

        Removes raw data and evidence records that came from this source.
        Used when disconnecting a data source with data deletion enabled.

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
        pass

    def _build_memory_path(
        self,
        user_id: UUID,
        memory_type: str,
        memory_id: UUID,
    ) -> str:
        """Build the storage path for a memory record.

        Args:
            user_id: The user's UUID.
            memory_type: Type of memory.
            memory_id: Memory record UUID.

        Returns:
            Storage path string.
        """
        return f"users/{user_id}/memories/{memory_type}/{memory_id}.json"

    def _build_raw_data_path(
        self,
        user_id: UUID,
        data_type: str,
        data_id: str,
    ) -> str:
        """Build the storage path for raw sync data.

        Args:
            user_id: The user's UUID.
            data_type: Type of raw data.
            data_id: External ID from source system.

        Returns:
            Storage path string.
        """
        return f"users/{user_id}/raw/{data_type}/{data_id}.json"

    def _build_events_prefix(
        self,
        user_id: UUID,
        event_type: str,
    ) -> str:
        """Build the storage prefix for event logs.

        Args:
            user_id: The user's UUID.
            event_type: Type of event.

        Returns:
            Storage prefix string.
        """
        return f"users/{user_id}/events/{event_type}/"

    def _build_user_prefix(self, user_id: UUID) -> str:
        """Build the storage prefix for all user data.

        Args:
            user_id: The user's UUID.

        Returns:
            Storage prefix string.
        """
        return f"users/{user_id}/"


class StorageError(Exception):
    """Exception raised for storage operation failures."""

    def __init__(self, message: str, operation: str, path: str | None = None):
        self.message = message
        self.operation = operation
        self.path = path
        super().__init__(f"Storage {operation} failed: {message}")


def get_storage_service() -> StorageService:
    """Factory function to get the configured storage service.

    Returns the appropriate storage service implementation based on
    the application configuration.

    Returns:
        StorageService implementation instance.

    Raises:
        ValueError: If the configured storage provider is not supported.
    """
    from backend.config import get_settings

    settings = get_settings()

    if settings.storage_provider == "supabase":
        from backend.storage.supabase import SupabaseStorageService

        return SupabaseStorageService()
    elif settings.storage_provider == "s3":
        from backend.storage.s3 import S3StorageService

        return S3StorageService()
    else:
        raise ValueError(f"Unsupported storage provider: {settings.storage_provider}")
