"""Sync-related Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# Data models for sync operations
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


class Contact(BaseModel):
    """Schema for Google Contacts data."""

    resource_name: str
    display_name: Optional[str] = None
    emails: List[str] = []
    phones: List[str] = []
    organization: Optional[str] = None
    title: Optional[str] = None


class SyncTriggerRequest(BaseModel):
    """Request to trigger a manual sync."""

    scope: Optional[str] = Field(
        default=None,
        description="Sync scope. Use 'all' to sync all connected sources. "
        "Alternative to specifying source_types.",
    )
    source_types: Optional[List[str]] = Field(
        default=None,
        description="Optional list of source types to sync. "
        "Valid values: google_gmail, google_calendar, google_contacts. "
        "If not provided and scope is not 'all', syncs all connected sources.",
    )
    force: bool = Field(
        default=False,
        description="Force sync even if one appears to be running.",
    )


class SourceSyncResult(BaseModel):
    """Result of syncing a single source."""

    source_type: str = Field(..., description="The type of source synced")
    success: bool = Field(..., description="Whether the sync succeeded")
    items_synced: int = Field(default=0, description="Number of items synced")
    error: Optional[str] = Field(default=None, description="Error message if sync failed")


class SyncTriggerResponse(BaseModel):
    """Response from triggering a sync."""

    message: str = Field(..., description="Human-readable status message")
    sources_synced: int = Field(..., description="Number of sources that were synced")
    results: List[SourceSyncResult] = Field(
        default_factory=list,
        description="Results for each source synced",
    )


class SourceStatusResponse(BaseModel):
    """Status of a single data source."""

    source_type: str = Field(..., description="The type of source")
    sync_status: str = Field(
        ...,
        description="Current sync status: pending, syncing, completed, error",
    )
    last_sync_at: Optional[datetime] = Field(
        default=None,
        description="When this source was last synced",
    )
    sync_error: Optional[str] = Field(
        default=None,
        description="Error message from last sync attempt",
    )
    # Extraction status (separate from sync)
    extraction_status: str = Field(
        default="pending",
        description="Current extraction status: pending, extracting, completed, error",
    )
    last_extraction_at: Optional[datetime] = Field(
        default=None,
        description="When extraction was last completed",
    )
    extraction_error: Optional[str] = Field(
        default=None,
        description="Error message from last extraction attempt",
    )
    items_extracted: int = Field(
        default=0,
        description="Number of entities extracted in last run",
    )


class SyncStatusResponse(BaseModel):
    """Response containing sync status for all user sources."""

    sources: List[SourceStatusResponse] = Field(
        default_factory=list,
        description="Status of each connected source",
    )
    total_sources: int = Field(..., description="Total number of connected sources")
    sources_synced: int = Field(..., description="Number of sources successfully synced")
    sources_pending: int = Field(..., description="Number of sources pending sync")
    sources_error: int = Field(..., description="Number of sources with sync errors")


class SyncProgressResponse(BaseModel):
    """Response containing sync progress for polling during onboarding.

    This simplified response is optimized for UI polling to show sync progress.
    """

    allComplete: bool = Field(
        ...,
        description="True if all sources have completed syncing (or there are no sources)",
    )
    sourcesPending: int = Field(
        default=0,
        description="Number of sources with 'pending' status (not yet started)",
    )
    sourcesSyncing: int = Field(
        default=0,
        description="Number of sources currently syncing",
    )
    sourcesCompleted: int = Field(
        default=0,
        description="Number of sources that completed successfully",
    )
    sourcesError: int = Field(
        default=0,
        description="Number of sources with sync errors",
    )


class RetryExtractionResponse(BaseModel):
    """Response from triggering an extraction retry."""

    status: str = Field(..., description="Status of the retry operation")
    source_id: str = Field(..., description="ID of the data source")
    source_type: str = Field(..., description="Type of the data source")
    message: Optional[str] = Field(None, description="Additional details about the retry")
