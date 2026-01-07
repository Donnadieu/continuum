"""Data models for sync operations."""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class SyncResult:
    """Result of a sync operation."""

    source_type: str
    success: bool
    items_synced: int = 0
    error: Optional[str] = None
    new_cursor: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "source_type": self.source_type,
            "success": self.success,
            "items_synced": self.items_synced,
            "error": self.error,
        }
