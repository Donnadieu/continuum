"""Storage abstraction layer for canonical JSON files.

This module provides a storage service abstraction that supports multiple
backend implementations (Supabase Storage, S3, etc.) for storing canonical
JSON memory records.

Usage:
    from backend.storage import get_storage_service

    storage = get_storage_service()
    await storage.write_memory(user_id, "entity", entity_id, data)
"""

from backend.storage.interface import (
    StorageService,
    get_storage_service,
)

__all__ = [
    "StorageService",
    "get_storage_service",
]
