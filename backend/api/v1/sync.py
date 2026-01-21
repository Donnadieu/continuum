"""Sync management endpoints."""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.schemas.sync import (
    SourceStatusResponse,
    SourceSyncResult,
    SyncProgressResponse,
    SyncStatusResponse,
    SyncTriggerRequest,
    SyncTriggerResponse,
)
from backend.core.enums import DataSourceType
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.middleware.rate_limit import limiter, RateLimitConfig
from backend.services.sync import SyncWorker, SyncResult, get_sync_worker

logger = structlog.get_logger()
router = APIRouter()


@router.post("", response_model=SyncTriggerResponse)
@limiter.limit(RateLimitConfig.SYNC_ENDPOINTS)
async def trigger_sync(
    request_obj: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    request: SyncTriggerRequest,
) -> SyncTriggerResponse:
    """
    Trigger a manual sync for the current user.

    This endpoint allows users to manually initiate synchronization of their
    connected data sources.

    Use `scope: "all"` to sync all connected sources (replaces the old
    /integrations/sync-all endpoint).

    Alternatively, specify `source_types` to sync specific sources.
    If neither is provided, all connected sources will be synced.

    The sync runs synchronously and returns the results when complete.
    For large data sets, this may take several seconds.
    """
    from backend.db.repositories import DataSourceRepository
    from backend.services.background_sync import is_sync_running_for_user, cancel_sync_for_user

    # Check if sync is already running (when using scope: all or force flag)
    if request.scope == "all" or request.force:
        if is_sync_running_for_user(current_user.id):
            if request.force:
                # Cancel the stuck sync
                await cancel_sync_for_user(current_user.id)
                logger.info("Force-cancelled stuck sync", user_id=str(current_user.id))
            else:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A sync is already running for this user. Use force: true to override.",
                )

    # Get the sync worker
    sync_worker = get_sync_worker()

    # Determine which source types to sync
    source_types = request.source_types

    # If scope is "all", set source_types to None (sync all)
    if request.scope == "all":
        source_types = None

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

    # For scope: all, verify user has at least one data source
    if request.scope == "all":
        repo = DataSourceRepository(db)
        source_count = await repo.count(current_user.id)

        if source_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No data sources connected. Connect a data source first.",
            )

    logger.info(
        "Manual sync triggered",
        user_id=str(current_user.id),
        source_types=source_types,
        scope=request.scope,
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
@limiter.limit(RateLimitConfig.SYNC_ENDPOINTS)
async def get_sync_status(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> SyncStatusResponse:
    """
    Get the sync status for all connected sources.

    Returns the current sync state for each of the user's connected data
    sources, including when they were last synced and any error messages.
    """
    from backend.db.repositories import DataSourceRepository

    repo = DataSourceRepository(db)

    # Query all data sources for the user
    data_sources = await repo.get_all_for_user(current_user.id)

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


@router.get("/progress", response_model=SyncProgressResponse)
@limiter.limit(RateLimitConfig.SYNC_ENDPOINTS)
async def get_sync_progress(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> SyncProgressResponse:
    """
    Get sync progress for polling during onboarding.

    This endpoint is optimized for UI polling to show sync progress
    during onboarding. It returns a simplified response with counts
    for each sync state and an overall completion flag.

    Returns:
        allComplete: True if all sources have completed (or there are no sources)
        sourcesPending: Count of sources not yet started
        sourcesSyncing: Count of sources currently syncing
        sourcesCompleted: Count of sources completed successfully
        sourcesError: Count of sources with errors
    """
    from backend.db.repositories import DataSourceRepository

    repo = DataSourceRepository(db)

    # Query all data sources for the user
    data_sources = await repo.get_all_for_user(current_user.id)

    # Count sources by status
    pending_count = 0
    syncing_count = 0
    completed_count = 0
    error_count = 0

    for source in data_sources:
        if source.sync_status == "completed":
            completed_count += 1
        elif source.sync_status == "syncing":
            syncing_count += 1
        elif source.sync_status == "error":
            error_count += 1
        else:
            # pending or any other status
            pending_count += 1

    # All complete if there are no pending/syncing sources
    # (either no sources, or all are completed/error)
    all_complete = (pending_count == 0 and syncing_count == 0)

    logger.info(
        "Sync progress retrieved",
        user_id=str(current_user.id),
        all_complete=all_complete,
        pending=pending_count,
        syncing=syncing_count,
        completed=completed_count,
        errors=error_count,
    )

    return SyncProgressResponse(
        allComplete=all_complete,
        sourcesPending=pending_count,
        sourcesSyncing=syncing_count,
        sourcesCompleted=completed_count,
        sourcesError=error_count,
    )
