"""Data models for sync operations."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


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


# Data models for sync operations (moved here to avoid circular imports)
class GmailMessage(BaseModel):
    """Schema for Gmail message data."""

    id: str
    thread_id: str
    snippet: str
    subject: Optional[str] = None
    from_email: Optional[str] = None
    to_email: Optional[str] = None
    date: Optional[str] = None
    labels: List[str] = []


class CalendarEvent(BaseModel):
    """Schema for Google Calendar event data."""

    id: str
    summary: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None
    attendees: List[str] = []
    status: str = "confirmed"
    recurrence: Optional[List[str]] = None
    recurring_event_id: Optional[str] = None


class Contact(BaseModel):
    """Schema for Google Contacts data."""

    resource_name: str
    display_name: Optional[str] = None
    emails: List[str] = []
    phones: List[str] = []
    organization: Optional[str] = None
    title: Optional[str] = None
