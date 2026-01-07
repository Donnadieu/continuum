"""Data source integration endpoints."""

from datetime import datetime
from typing import Annotated, List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status, Body
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.schemas.common import DeleteResponse, PaginationMetadata
from backend.config import Settings, get_settings
from backend.db.models.user import User
from backend.db.models.data_source import DataSource
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.integrations.google.auth import (
    GoogleAuthService,
    get_google_auth_service,
    SCOPE_TO_SOURCE_TYPE,
)

logger = structlog.get_logger()
router = APIRouter()


# Response schemas
class DataSourceResponse(BaseModel):
    """Connected data source info."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    source_type: str = Field(serialization_alias="sourceType")
    last_sync_at: Optional[datetime] = Field(default=None, serialization_alias="lastSyncAt")
    sync_status: str = Field(serialization_alias="syncStatus")
    created_at: datetime = Field(serialization_alias="createdAt")


class GoogleAuthUrlResponse(BaseModel):
    """Google OAuth URL response."""

    model_config = ConfigDict(populate_by_name=True)

    auth_url: str = Field(serialization_alias="authUrl")


class SyncStatusResponse(BaseModel):
    """Sync status response."""

    source_id: UUID
    status: str  # pending, syncing, completed, error
    last_sync_at: Optional[str] = None
    artifacts_count: int = 0
    error_message: Optional[str] = None


class ManualSourceRequest(BaseModel):
    """Request for adding manual data source."""

    content: str
    source_type: str = "manual_notes"  # manual_notes, linkedin_import


class IntegrationListResponse(BaseModel):
    """Paginated list of data source integrations."""

    items: List[DataSourceResponse]
    pagination: PaginationMetadata


@router.get("", response_model=IntegrationListResponse)
async def list_integrations(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=50, ge=1, le=100, description="Items per page"),
) -> IntegrationListResponse:
    """
    List all connected data sources for the current user.

    Returns paginated results with metadata about total items and pages.
    """
    # Get total count
    count_result = await db.execute(
        select(func.count(DataSource.id)).where(DataSource.user_id == current_user.id)
    )
    total = count_result.scalar_one()

    # Calculate pagination
    offset = (page - 1) * page_size
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    has_more = page < total_pages

    # Get paginated results
    result = await db.execute(
        select(DataSource)
        .where(DataSource.user_id == current_user.id)
        .order_by(DataSource.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    sources = result.scalars().all()

    items = [
        DataSourceResponse(
            id=source.id,
            source_type=source.source_type,
            last_sync_at=source.last_sync_at,
            sync_status=source.sync_status,
            created_at=source.created_at,
        )
        for source in sources
    ]

    return IntegrationListResponse(
        items=items,
        pagination=PaginationMetadata(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_more=has_more,
        ),
    )


@router.get("/google/auth-url", response_model=GoogleAuthUrlResponse)
async def get_google_auth_url(
    current_user: Annotated[User, Depends(get_current_user)],
    settings: Annotated[Settings, Depends(get_settings)],
    services: List[str] = Query(
        default=["gmail", "calendar", "contacts"],
        description="Google services to request (gmail, calendar, contacts)",
    ),
) -> GoogleAuthUrlResponse:
    """
    Get the Google OAuth authorization URL.

    The user should be redirected to this URL to authorize access to their
    Google data (Gmail, Calendar, Contacts).
    """
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured",
        )

    auth_service = get_google_auth_service(settings)
    auth_url, _ = auth_service.generate_auth_url(
        user_id=current_user.id,
        services=services,
    )

    return GoogleAuthUrlResponse(auth_url=auth_url)


@router.get("/google/callback")
async def google_oauth_callback(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    code: str = Query(..., description="OAuth authorization code"),
    state: str = Query(..., description="State parameter for CSRF protection"),
) -> RedirectResponse:
    """
    Handle Google OAuth callback.

    This endpoint is called by Google after the user authorizes access.
    It exchanges the authorization code for tokens and stores them.

    Note: This endpoint does NOT require authentication because Google
    redirects here without auth headers. Security is ensured via the
    cryptographically signed state parameter containing the user_id.
    """
    auth_service = get_google_auth_service(settings)

    try:
        # Exchange code for credentials - state is cryptographically validated
        state_payload, credentials = auth_service.exchange_code(code, state)
        state_user_id = UUID(state_payload["user_id"])
        services = state_payload["services"]

        # Encrypt credentials for storage
        encrypted_creds = auth_service.encrypt_credentials(credentials)

        # Create data source records for each service
        for service in services:
            source_type = SCOPE_TO_SOURCE_TYPE.get(service)
            if not source_type:
                continue

            # Check if source already exists
            result = await db.execute(
                select(DataSource).where(
                    DataSource.user_id == state_user_id,
                    DataSource.source_type == source_type,
                )
            )
            existing = result.scalar_one_or_none()

            if existing:
                # Update existing source
                existing.credentials_encrypted = encrypted_creds
                existing.sync_status = "pending"
                existing.sync_error = None
            else:
                # Create new source
                data_source = DataSource(
                    user_id=state_user_id,
                    source_type=source_type,
                    credentials_encrypted=encrypted_creds,
                    sync_status="pending",
                )
                db.add(data_source)

        await db.commit()

        logger.info(
            "Google OAuth completed successfully",
            user_id=str(state_user_id),
            services=services,
        )

        # Redirect to frontend
        redirect_url = auth_service.get_callback_redirect_url(
            success=True,
            services=services,
        )
        return RedirectResponse(url=redirect_url)

    except ValueError as e:
        logger.error("OAuth state validation failed", error=str(e))
        redirect_url = auth_service.get_callback_redirect_url(
            success=False,
            error=str(e),
        )
        return RedirectResponse(url=redirect_url)

    except Exception as e:
        logger.error("OAuth callback failed", error=str(e))
        redirect_url = auth_service.get_callback_redirect_url(
            success=False,
            error="Authentication failed",
        )
        return RedirectResponse(url=redirect_url)


@router.post("/linkedin/import", response_model=DataSourceResponse)
async def import_linkedin_data(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    content: str = Body(..., embed=True, description="LinkedIn profile or connections data"),
    import_type: str = Body(default="profile", embed=True, description="Type of import: profile or connections"),
) -> DataSourceResponse:
    """
    Import LinkedIn data via paste.

    Users can paste their LinkedIn profile information or exported connections.
    """
    source_type = "linkedin_import"

    # Check if source already exists
    result = await db.execute(
        select(DataSource).where(
            DataSource.user_id == current_user.id,
            DataSource.source_type == source_type,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        # Update existing source
        existing.sync_status = "completed"
        existing.sync_error = None
        data_source = existing
    else:
        # Create new source
        data_source = DataSource(
            user_id=current_user.id,
            source_type=source_type,
            sync_status="completed",
        )
        db.add(data_source)

    await db.commit()
    await db.refresh(data_source)

    # TODO: Parse and store the LinkedIn content as RawArtifact
    logger.info(
        "LinkedIn data imported",
        user_id=str(current_user.id),
        import_type=import_type,
        content_length=len(content),
    )

    return DataSourceResponse(
        id=data_source.id,
        source_type=data_source.source_type,
        last_sync_at=data_source.last_sync_at,
        sync_status=data_source.sync_status,
        created_at=data_source.created_at,
    )


@router.post("/manual-notes", response_model=DataSourceResponse)
async def add_manual_notes(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    content: str = Body(..., embed=True, description="Manual notes content"),
) -> DataSourceResponse:
    """
    Add manual notes as a data source.

    Users can add personal notes, context, or any text information.
    """
    source_type = "manual_notes"

    # Check if source already exists
    result = await db.execute(
        select(DataSource).where(
            DataSource.user_id == current_user.id,
            DataSource.source_type == source_type,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        # Update existing source
        existing.sync_status = "completed"
        existing.sync_error = None
        data_source = existing
    else:
        # Create new source
        data_source = DataSource(
            user_id=current_user.id,
            source_type=source_type,
            sync_status="completed",
        )
        db.add(data_source)

    await db.commit()
    await db.refresh(data_source)

    # TODO: Store the content as RawArtifact for processing
    logger.info(
        "Manual notes added",
        user_id=str(current_user.id),
        content_length=len(content),
    )

    return DataSourceResponse(
        id=data_source.id,
        source_type=data_source.source_type,
        last_sync_at=data_source.last_sync_at,
        sync_status=data_source.sync_status,
        created_at=data_source.created_at,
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


@router.delete("/{source_id}", response_model=DeleteResponse)
async def disconnect_integration(
    source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> DeleteResponse:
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
