"""Data source integration endpoints.

This module serves as a facade that combines routers from:
- integrations_google.py - Google OAuth endpoints
- integrations_linkedin.py - LinkedIn import endpoint
- integrations_manual.py - Manual notes endpoint

This file contains the core integration management endpoints:
- List integrations
- Sync all sources
- Trigger sync for specific source
- Get sync status
- Disconnect integration
"""

from datetime import datetime
from typing import Annotated, List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.schemas.common import DeleteResponse, PaginationMetadata
from backend.config import Settings, get_settings
from backend.db.models.user import User
from backend.db.models.data_source import DataSource
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.services.background_sync import trigger_background_sync

# Import sub-routers
from backend.api.v1.integrations_google import router as google_router
from backend.api.v1.integrations_linkedin import router as linkedin_router
from backend.api.v1.integrations_manual import router as manual_router

# Re-export for backward compatibility (tests patch these)
from backend.integrations.google.auth import (
    GoogleAuthService,
    get_google_auth_service,
    SCOPE_TO_SOURCE_TYPE,
)

logger = structlog.get_logger()

# Main router that includes all integration sub-routers
router = APIRouter()

# Include all sub-routers
router.include_router(google_router)
router.include_router(linkedin_router)
router.include_router(manual_router)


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


class IntegrationListResponse(BaseModel):
    """Paginated list of data source integrations."""

    items: List[DataSourceResponse]
    pagination: PaginationMetadata


class SyncAllResponse(BaseModel):
    """Response for sync all operation."""

    model_config = ConfigDict(populate_by_name=True)

    message: str
    sources_queued: int = Field(serialization_alias="sourcesQueued")


class DisconnectResponse(BaseModel):
    """Response for disconnect operation."""

    deleted_id: UUID
    data_deleted: bool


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


# Re-export for backward compatibility
__all__ = ["router", "DataSourceResponse", "GoogleAuthService", "get_google_auth_service", "SCOPE_TO_SOURCE_TYPE"]
