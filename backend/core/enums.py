"""Core enumerations for the backend."""

from enum import Enum


class SyncStatus(str, Enum):
    """Status of a data source sync operation."""

    PENDING = "pending"
    SYNCING = "syncing"
    COMPLETED = "completed"
    ERROR = "error"
    NEEDS_REAUTH = "needs_reauth"  # OAuth token invalid, user must re-authenticate


class ExtractionStatus(str, Enum):
    """Status of entity extraction from synced data."""

    PENDING = "pending"      # Not yet extracted
    EXTRACTING = "extracting"  # Extraction in progress
    COMPLETED = "completed"  # Extraction finished successfully
    ERROR = "error"          # Extraction failed


class DataSourceType(str, Enum):
    """Type of data source integration."""

    GOOGLE_GMAIL = "google_gmail"
    GOOGLE_CALENDAR = "google_calendar"
    GOOGLE_CONTACTS = "google_contacts"
    LINKEDIN = "linkedin"
    MANUAL = "manual"
