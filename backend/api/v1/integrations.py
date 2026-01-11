"""Data source integration endpoints."""

from datetime import datetime
from typing import Annotated, List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status, Body
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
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
from backend.services.background_sync import trigger_background_sync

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
    # Extraction status fields
    extraction_status: str = Field(default="pending", serialization_alias="extractionStatus")
    last_extraction_at: Optional[datetime] = Field(default=None, serialization_alias="lastExtractionAt")
    extraction_error: Optional[str] = Field(default=None, serialization_alias="extractionError")
    items_extracted: int = Field(default=0, serialization_alias="itemsExtracted")


class GoogleAuthUrlResponse(BaseModel):
    """Google OAuth URL response."""

    model_config = ConfigDict(populate_by_name=True)

    auth_url: str = Field(serialization_alias="authUrl")


class SyncStatusResponse(BaseModel):
    """Sync status response."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    source_type: str = Field(serialization_alias="sourceType")
    last_sync_at: Optional[datetime] = Field(default=None, serialization_alias="lastSyncAt")
    sync_status: str = Field(serialization_alias="syncStatus")
    sync_error: Optional[str] = Field(default=None, serialization_alias="syncError")
    created_at: datetime = Field(serialization_alias="createdAt")
    # Extraction status fields
    extraction_status: str = Field(default="pending", serialization_alias="extractionStatus")
    last_extraction_at: Optional[datetime] = Field(default=None, serialization_alias="lastExtractionAt")
    extraction_error: Optional[str] = Field(default=None, serialization_alias="extractionError")
    items_extracted: int = Field(default=0, serialization_alias="itemsExtracted")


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
    from backend.db.repositories import DataSourceRepository

    repo = DataSourceRepository(db)

    # Get total count
    total = await repo.count(current_user.id)

    # Calculate pagination
    offset = (page - 1) * page_size
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    has_more = page < total_pages

    # Get paginated results
    sources = await repo.get_by_user(current_user.id, limit=page_size, offset=offset)

    items = [
        DataSourceResponse(
            id=source.id,
            source_type=source.source_type,
            last_sync_at=source.last_sync_at,
            sync_status=source.sync_status,
            created_at=source.created_at,
            extraction_status=source.extraction_status,
            last_extraction_at=source.last_extraction_at,
            extraction_error=source.extraction_error,
            items_extracted=source.items_extracted,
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


class SyncAllResponse(BaseModel):
    """Response for sync all operation."""

    model_config = ConfigDict(populate_by_name=True)

    message: str
    sources_queued: int = Field(serialization_alias="sourcesQueued")


@router.post("/sync-all", response_model=SyncAllResponse)
async def trigger_sync_all(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    force: bool = Query(default=False, description="Force sync even if one appears to be running"),
) -> SyncAllResponse:
    """
    Trigger a sync for all connected data sources.

    This will fetch new data from all integrations since the last sync.
    Useful for manual full refresh or initial data population.
    """
    from sqlalchemy import select, func
    from backend.services.background_sync import is_sync_running_for_user, cancel_sync_for_user

    # Check if sync is already running
    if is_sync_running_for_user(current_user.id):
        if force:
            # Cancel the stuck sync
            await cancel_sync_for_user(current_user.id)
            logger.info("Force-cancelled stuck sync", user_id=str(current_user.id))
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A sync is already running for this user. Add ?force=true to override.",
            )

    # Count user's data sources
    count_query = select(func.count(DataSource.id)).where(
        DataSource.user_id == current_user.id
    )
    result = await session.execute(count_query)
    source_count = result.scalar() or 0

    if source_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No data sources connected. Connect a data source first.",
        )

    # Trigger background sync for all sources
    await trigger_background_sync(user_id=current_user.id)

    logger.info(
        "Sync all triggered via API",
        user_id=str(current_user.id),
        source_count=source_count,
    )

    return SyncAllResponse(
        message="Sync started for all data sources",
        sources_queued=source_count,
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

        # Create data source records for each service using repository
        from backend.db.repositories import DataSourceRepository

        repo = DataSourceRepository(db)

        for service in services:
            source_type = SCOPE_TO_SOURCE_TYPE.get(service)
            if not source_type:
                continue

            # Check if source already exists
            existing = await repo.get_by_type(state_user_id, source_type)

            if existing:
                # Update existing source
                await repo.update_credentials(existing, encrypted_creds)
            else:
                # Create new source
                await repo.create_data_source(
                    user_id=state_user_id,
                    source_type=source_type,
                    credentials_encrypted=encrypted_creds,
                    sync_status="pending",
                )

        await db.commit()

        logger.info(
            "Google OAuth completed successfully",
            user_id=str(state_user_id),
            services=services,
        )

        # Trigger background sync for the newly connected sources
        # This runs asynchronously and doesn't block the redirect
        source_types = [
            SCOPE_TO_SOURCE_TYPE.get(service)
            for service in services
            if SCOPE_TO_SOURCE_TYPE.get(service)
        ]
        await trigger_background_sync(
            user_id=state_user_id,
            source_types=source_types,
        )

        logger.info(
            "Background sync triggered after OAuth",
            user_id=str(state_user_id),
            source_types=source_types,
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
    from backend.db.repositories import DataSourceRepository

    repo = DataSourceRepository(db)
    source_type = "linkedin_import"

    # Check if source already exists
    existing = await repo.get_by_type(current_user.id, source_type)

    if existing:
        # Update existing source
        data_source = await repo.mark_sync_complete(existing)
    else:
        # Create new source
        data_source = await repo.create_data_source(
            user_id=current_user.id,
            source_type=source_type,
            sync_status="completed",
        )

    await db.commit()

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
    from backend.db.repositories import DataSourceRepository

    repo = DataSourceRepository(db)
    source_type = "manual_notes"

    # Check if source already exists
    existing = await repo.get_by_type(current_user.id, source_type)

    if existing:
        # Update existing source
        data_source = await repo.mark_sync_complete(existing)
    else:
        # Create new source
        data_source = await repo.create_data_source(
            user_id=current_user.id,
            source_type=source_type,
            sync_status="completed",
        )

    await db.commit()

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
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SyncStatusResponse:
    """
    Trigger a sync for a specific data source.

    This will fetch new data from the integration since the last sync.
    """
    from sqlalchemy import select
    from backend.core.enums import SyncStatus
    from backend.services.background_sync import is_sync_running_for_user

    # 1. Verify user owns this data source
    query = select(DataSource).where(
        DataSource.id == source_id,
        DataSource.user_id == current_user.id,
    )
    result = await session.execute(query)
    data_source = result.scalar_one_or_none()

    if not data_source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data source not found",
        )

    # 2. Check if sync is already in progress
    if data_source.sync_status == SyncStatus.SYNCING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sync already in progress for this data source",
        )

    if is_sync_running_for_user(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A sync is already running for this user",
        )

    # 3. Trigger background sync job for this specific source type
    await trigger_background_sync(
        user_id=current_user.id,
        source_types=[data_source.source_type],
    )

    logger.info(
        "Sync triggered via API",
        user_id=str(current_user.id),
        source_id=str(source_id),
        source_type=data_source.source_type,
    )

    return SyncStatusResponse(
        id=data_source.id,
        source_type=data_source.source_type,
        last_sync_at=data_source.last_sync_at,
        sync_status=SyncStatus.SYNCING.value,  # Will be syncing now
        sync_error=None,
        created_at=data_source.created_at,
        extraction_status=data_source.extraction_status,
        last_extraction_at=data_source.last_extraction_at,
        extraction_error=data_source.extraction_error,
        items_extracted=data_source.items_extracted,
    )


@router.get("/{source_id}/status", response_model=SyncStatusResponse)
async def get_sync_status(
    source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SyncStatusResponse:
    """
    Get the sync status for a specific data source.
    """
    from sqlalchemy import select

    query = select(DataSource).where(
        DataSource.id == source_id,
        DataSource.user_id == current_user.id,
    )
    result = await session.execute(query)
    data_source = result.scalar_one_or_none()

    if not data_source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data source not found",
        )

    return SyncStatusResponse(
        id=data_source.id,
        source_type=data_source.source_type,
        last_sync_at=data_source.last_sync_at,
        sync_status=data_source.sync_status,
        sync_error=data_source.sync_error,
        created_at=data_source.created_at,
        extraction_status=data_source.extraction_status,
        last_extraction_at=data_source.last_extraction_at,
        extraction_error=data_source.extraction_error,
        items_extracted=data_source.items_extracted,
    )


class DisconnectResponse(BaseModel):
    """Response for disconnect operation."""

    deleted_id: UUID
    data_deleted: bool


@router.delete("/{source_id}", response_model=DisconnectResponse)
async def disconnect_integration(
    source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    delete_data: bool = Query(
        default=False,
        description="Also delete all data imported from this source",
    ),
) -> DisconnectResponse:
    """
    Disconnect a data source.

    This revokes tokens and deletes the data source record.
    Optionally deletes all ingested data if delete_data=true.
    """
    from backend.db.repositories import DataSourceRepository

    repo = DataSourceRepository(db)

    # 1. Verify user owns this data source
    data_source = await repo.get_by_id(source_id)
    if not data_source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data source not found",
        )

    if data_source.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to disconnect this data source",
        )

    # 2. Revoke OAuth tokens for Google sources
    is_google_source = data_source.source_type.startswith("google_")
    if is_google_source and data_source.credentials_encrypted:
        try:
            auth_service = get_google_auth_service(settings)
            await auth_service.revoke_token(data_source.credentials_encrypted)
        except Exception as e:
            # Log but don't fail - we still want to delete the source
            logger.warning(
                "Failed to revoke OAuth token",
                source_id=str(source_id),
                error=str(e),
            )

    # 3. Delete related data if requested
    data_deleted = False
    if delete_data:
        try:
            from backend.storage.interface import get_storage_service

            storage = get_storage_service()
            # Delete all memories from this source type
            # Storage path: users/{user_id}/memories/{type}/*.json
            # We delete evidence records that came from this source
            deleted_count = await storage.delete_by_source(
                user_id=current_user.id,
                source_type=data_source.source_type,
            )
            data_deleted = True
            logger.info(
                "Deleted data for disconnected source",
                source_id=str(source_id),
                source_type=data_source.source_type,
                deleted_count=deleted_count,
            )
        except Exception as e:
            logger.error(
                "Failed to delete source data",
                source_id=str(source_id),
                error=str(e),
            )
            # Don't fail the disconnect, just note that data wasn't deleted
            data_deleted = False

    # 4. Delete data source record
    await repo.delete(data_source)
    await db.commit()

    logger.info(
        "Data source disconnected",
        user_id=str(current_user.id),
        source_id=str(source_id),
        source_type=data_source.source_type,
        data_deleted=data_deleted,
    )

    return DisconnectResponse(
        deleted_id=source_id,
        data_deleted=data_deleted,
    )
