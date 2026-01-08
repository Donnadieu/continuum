"""Core enumerations for the backend."""

from enum import Enum


class SyncStatus(str, Enum):
    """Status of a data source sync operation."""

    PENDING = "pending"
    SYNCING = "syncing"
    COMPLETED = "completed"
    ERROR = "error"


class DataSourceType(str, Enum):
    """Type of data source integration."""

    GOOGLE_GMAIL = "google_gmail"
    GOOGLE_CALENDAR = "google_calendar"
    GOOGLE_CONTACTS = "google_contacts"
    LINKEDIN = "linkedin"
    MANUAL = "manual"
