"""Data source integration endpoints."""

from typing import Annotated, List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from backend.db.models.user import User
from backend.dependencies import get_current_user

logger = structlog.get_logger()
router = APIRouter()


# Response schemas
class DataSourceResponse(BaseModel):
    """Connected data source info."""

    id: UUID
    source_type: str
    last_sync_at: Optional[str] = None
    sync_status: str
    created_at: str


class GoogleAuthUrlResponse(BaseModel):
    """Google OAuth URL response."""

    auth_url: str


class SyncStatusResponse(BaseModel):
    """Sync status response."""

    source_id: UUID
    status: str  # pending, syncing, completed, error
    last_sync_at: Optional[str] = None
    artifacts_count: int = 0
    error_message: Optional[str] = None


@router.get("", response_model=List[DataSourceResponse])
async def list_integrations(
    current_user: Annotated[User, Depends(get_current_user)],
) -> List[DataSourceResponse]:
    """
    List all connected data sources for the current user.
    """
    # TODO: Implement with database query
    return []


@router.get("/google/auth-url", response_model=GoogleAuthUrlResponse)
async def get_google_auth_url(
    current_user: Annotated[User, Depends(get_current_user)],
    scopes: List[str] = Query(
        default=["gmail", "calendar", "contacts"],
        description="Google API scopes to request",
    ),
) -> GoogleAuthUrlResponse:
    """
    Get the Google OAuth authorization URL.

    The user should be redirected to this URL to authorize access to their
    Google data (Gmail, Calendar, Contacts).
    """
    # TODO: Implement Google OAuth URL generation
    # from backend.integrations.google.auth import generate_auth_url
    # auth_url = generate_auth_url(user_id=current_user.id, scopes=scopes)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Google OAuth not yet implemented",
    )


@router.get("/google/callback")
async def google_oauth_callback(
    code: str = Query(..., description="OAuth authorization code"),
    state: str = Query(..., description="State parameter for CSRF protection"),
) -> dict:
    """
    Handle Google OAuth callback.

    This endpoint is called by Google after the user authorizes access.
    It exchanges the authorization code for tokens and stores them.
    """
    # TODO: Implement OAuth callback handling
    # 1. Verify state matches expected value
    # 2. Exchange code for tokens
    # 3. Encrypt and store tokens in database
    # 4. Trigger initial sync
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Google OAuth callback not yet implemented",
    )


@router.post("/{source_id}/sync", response_model=SyncStatusResponse)
async def trigger_sync(
    source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> SyncStatusResponse:
    """
    Trigger a sync for a specific data source.

    This will fetch new data from the integration since the last sync.
    """
    # TODO: Implement sync trigger
    # 1. Verify user owns this data source
    # 2. Check if sync is already in progress
    # 3. Trigger background sync job
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Sync not yet implemented",
    )


@router.get("/{source_id}/status", response_model=SyncStatusResponse)
async def get_sync_status(
    source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> SyncStatusResponse:
    """
    Get the sync status for a specific data source.
    """
    # TODO: Implement status retrieval
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Status check not yet implemented",
    )


@router.delete("/{source_id}")
async def disconnect_integration(
    source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    """
    Disconnect a data source.

    This revokes tokens and optionally deletes ingested data.
    """
    # TODO: Implement disconnection
    # 1. Verify user owns this data source
    # 2. Revoke OAuth tokens
    # 3. Delete data source record
    # 4. Optionally: delete related artifacts, entities, etc.
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Disconnection not yet implemented",
    )
