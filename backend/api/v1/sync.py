"""Sync management endpoints."""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.schemas.sync import (
    SourceStatusResponse,
    SourceSyncResult,
    SyncStatusResponse,
    SyncTriggerRequest,
    SyncTriggerResponse,
)
from backend.core.enums import DataSourceType
from backend.db.models.data_source import DataSource
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.services.sync import SyncWorker, SyncResult, get_sync_worker

logger = structlog.get_logger()
router = APIRouter()


@router.post("", response_model=SyncTriggerResponse)
async def trigger_sync(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    request: SyncTriggerRequest = None,
) -> SyncTriggerResponse:
    """
    Trigger a manual sync for the current user.

    This endpoint allows users to manually initiate synchronization of their
    connected data sources. If source_types is not specified, all connected
    sources will be synced.

    The sync runs synchronously and returns the results when complete.
    For large data sets, this may take several seconds.
    """
    # Get the sync worker
    sync_worker = get_sync_worker()

    # Determine which source types to sync
    source_types = request.source_types if request else None

    # Validate requested source types if specified
    valid_source_types = {"google_gmail", "google_calendar", "google_contacts"}
    if source_types:
        invalid_types = set(source_types) - valid_source_types
        if invalid_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid source types: {', '.join(invalid_types)}. "
                f"Valid types are: {', '.join(valid_source_types)}",
            )

    logger.info(
        "Manual sync triggered",
        user_id=str(current_user.id),
        source_types=source_types,
    )

    # Run the sync
    try:
        results = await sync_worker.sync_user_sources(
            user_id=current_user.id,
            session=db,
            source_types=source_types,
        )
    except Exception as e:
        logger.error(
            "Sync failed",
            user_id=str(current_user.id),
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sync failed: {str(e)}",
        )

    # Convert results to response format
    source_results = [
        SourceSyncResult(
            source_type=r.source_type,
            success=r.success,
            items_synced=r.items_synced,
            error=r.error,
        )
        for r in results
    ]

    successful_count = sum(1 for r in results if r.success)
    total_items = sum(r.items_synced for r in results)

    if not results:
        message = "No connected sources found to sync"
    elif successful_count == len(results):
        message = f"Successfully synced {len(results)} source(s), {total_items} items total"
    else:
        message = f"Synced {successful_count}/{len(results)} sources, {total_items} items total"

    return SyncTriggerResponse(
        message=message,
        sources_synced=len(results),
        results=source_results,
    )


@router.get("/status", response_model=SyncStatusResponse)
async def get_sync_status(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> SyncStatusResponse:
    """
    Get the sync status for all connected sources.

    Returns the current sync state for each of the user's connected data
    sources, including when they were last synced and any error messages.
    """
    # Query all data sources for the user
    result = await db.execute(
        select(DataSource).where(DataSource.user_id == current_user.id)
    )
    data_sources = result.scalars().all()

    # Build response
    sources = []
    synced_count = 0
    pending_count = 0
    error_count = 0

    for source in data_sources:
        sources.append(
            SourceStatusResponse(
                source_type=source.source_type,
                sync_status=source.sync_status,
                last_sync_at=source.last_sync_at,
                sync_error=source.sync_error,
            )
        )

        if source.sync_status == "completed":
            synced_count += 1
        elif source.sync_status == "error":
            error_count += 1
        else:
            pending_count += 1

    logger.info(
        "Sync status retrieved",
        user_id=str(current_user.id),
        total_sources=len(sources),
        synced=synced_count,
        pending=pending_count,
        errors=error_count,
    )

    return SyncStatusResponse(
        sources=sources,
        total_sources=len(sources),
        sources_synced=synced_count,
        sources_pending=pending_count,
        sources_error=error_count,
    )
