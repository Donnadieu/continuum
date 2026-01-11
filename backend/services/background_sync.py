"""Background sync service for triggering async sync jobs.

This module provides functions to trigger sync jobs in the background,
allowing OAuth callbacks to return immediately while sync runs asynchronously.
"""

import asyncio
from typing import Optional, List
from uuid import UUID

import structlog

from backend.core.exceptions import OAuthReauthRequired
from backend.db.session import get_session_factory
from backend.services.sync import get_sync_worker

logger = structlog.get_logger()

# Track running sync tasks for cleanup/monitoring
_running_sync_tasks: dict[UUID, asyncio.Task] = {}


async def trigger_background_sync(
    user_id: UUID,
    source_types: Optional[List[str]] = None,
    max_retries: int = 2,
    retry_delay_seconds: float = 5.0,
) -> None:
    """
    Trigger a background sync for a user's data sources.

    This function runs the sync in the background without blocking.
    If the sync fails, it will retry up to max_retries times.

    Args:
        user_id: The user's UUID.
        source_types: Optional list of specific source types to sync.
                     If None, syncs all connected sources.
        max_retries: Maximum number of retry attempts on failure.
        retry_delay_seconds: Delay between retry attempts.
    """
    print(f"[SYNC] Triggering background sync for user {user_id}")
    logger.info(
        "Triggering background sync",
        user_id=str(user_id),
        source_types=source_types,
    )

    # Create the task and track it
    task = asyncio.create_task(
        _run_sync_with_retries(
            user_id=user_id,
            source_types=source_types,
            max_retries=max_retries,
            retry_delay_seconds=retry_delay_seconds,
        )
    )

    _running_sync_tasks[user_id] = task

    # Clean up task tracking when done and log any errors
    def cleanup_task(t: asyncio.Task) -> None:
        _running_sync_tasks.pop(user_id, None)
        # Log any unhandled exceptions from the task
        if t.done() and not t.cancelled():
            exc = t.exception()
            if exc:
                logger.error(
                    "Background sync task failed with unhandled exception",
                    user_id=str(user_id),
                    error=str(exc),
                    exc_info=exc,
                )

    task.add_done_callback(cleanup_task)


async def _run_sync_with_retries(
    user_id: UUID,
    source_types: Optional[List[str]],
    max_retries: int,
    retry_delay_seconds: float,
) -> None:
    """
    Run sync with retry logic on failure.

    Args:
        user_id: The user's UUID.
        source_types: Optional list of specific source types to sync.
        max_retries: Maximum number of retry attempts.
        retry_delay_seconds: Delay between retry attempts.
    """
    # Use print to ensure it shows in logs
    print(f"[SYNC] Starting background sync for user {user_id}")
    logger.info("Starting background sync task", user_id=str(user_id))

    sync_worker = get_sync_worker()
    session_factory = get_session_factory()

    attempt = 0
    last_error: Optional[Exception] = None

    while attempt <= max_retries:
        try:
            async with session_factory() as session:
                results = await sync_worker.sync_user_sources(
                    user_id=user_id,
                    session=session,
                    source_types=source_types,
                )

                # Log results
                successful = [r for r in results if r.success]
                failed = [r for r in results if not r.success]

                logger.info(
                    "Background sync completed",
                    user_id=str(user_id),
                    attempt=attempt + 1,
                    successful_count=len(successful),
                    failed_count=len(failed),
                    successful_types=[r.source_type for r in successful],
                    failed_types=[r.source_type for r in failed],
                )

                # If some sources failed but others succeeded, don't retry
                # The individual source errors are already logged
                return

        except OAuthReauthRequired as e:
            # OAuth errors are NOT retryable - user must re-authenticate
            # Don't retry, just log and exit
            logger.warning(
                "Background sync stopped - OAuth re-authentication required",
                user_id=str(user_id),
                source_type=e.source_type,
                reason=e.reason,
            )
            return  # Exit without retrying

        except Exception as e:
            last_error = e
            logger.warning(
                "Background sync failed, will retry",
                user_id=str(user_id),
                attempt=attempt + 1,
                max_retries=max_retries,
                error=str(e),
            )

            if attempt < max_retries:
                await asyncio.sleep(retry_delay_seconds)

            attempt += 1

    # All retries exhausted
    logger.error(
        "Background sync failed after all retries",
        user_id=str(user_id),
        max_retries=max_retries,
        error=str(last_error) if last_error else "Unknown error",
    )


def get_running_sync_for_user(user_id: UUID) -> Optional[asyncio.Task]:
    """
    Get the running sync task for a user if one exists.

    Args:
        user_id: The user's UUID.

    Returns:
        The running asyncio.Task if a sync is in progress, None otherwise.
    """
    return _running_sync_tasks.get(user_id)


def is_sync_running_for_user(user_id: UUID) -> bool:
    """
    Check if a sync is currently running for a user.

    Args:
        user_id: The user's UUID.

    Returns:
        True if a sync task is running, False otherwise.
    """
    task = _running_sync_tasks.get(user_id)
    return task is not None and not task.done()


async def cancel_sync_for_user(user_id: UUID) -> bool:
    """
    Cancel any running sync for a user.

    Args:
        user_id: The user's UUID.

    Returns:
        True if a task was cancelled, False if no task was running.
    """
    task = _running_sync_tasks.pop(user_id, None)
    if task and not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        return True
    return False
