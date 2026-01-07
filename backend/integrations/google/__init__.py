"""Google integration module.

Provides connectors for:
- Gmail: Email data
- Calendar: Events and meetings
- Contacts: Contact information
"""

from backend.integrations.google.auth import GoogleAuthService, get_google_auth_service
from backend.integrations.google.gmail import (
    GmailSyncError,
    GmailSyncService,
    get_gmail_sync_service,
)

__all__ = [
    "GoogleAuthService",
    "get_google_auth_service",
    "GmailSyncError",
    "GmailSyncService",
    "get_gmail_sync_service",
]
