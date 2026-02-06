"""FastAPI application entry point."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded

from backend.api.router import api_router
from backend.api.v1.schemas.common import ErrorResponse
from backend.config import get_settings
from backend.core.exceptions import ContinuumError
from backend.middleware.rate_limit import limiter
from backend.middleware.security_headers import SecurityHeadersMiddleware

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


# Custom exception handlers for consistent error response format
async def continuum_exception_handler(
    request: Request, exc: ContinuumError
) -> JSONResponse:
    """Handle ContinuumError and subclasses with standard error response format."""
    logger.warning(
        "Continuum error occurred",
        error_type=exc.error_type,
        message=exc.message,
        path=str(request.url.path),
        details=exc.details,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.error_type,
            message=exc.message,
            details=exc.details,
        ).model_dump(),
    )


async def http_exception_handler(
    request: Request, exc: HTTPException
) -> JSONResponse:
    """Handle HTTPException with standard error response format."""
    # Map common HTTP status codes to error types
    error_type_map: dict[int, str] = {
        400: "bad_request",
        401: "authentication_error",
        403: "authorization_error",
        404: "not_found",
        405: "method_not_allowed",
        409: "conflict_error",
        422: "validation_error",
        429: "rate_limit_exceeded",
        500: "internal_error",
        502: "bad_gateway",
        503: "service_unavailable",
    }
    error_type = error_type_map.get(exc.status_code, "http_error")

    logger.warning(
        "HTTP error occurred",
        error_type=error_type,
        status_code=exc.status_code,
        detail=exc.detail,
        path=str(request.url.path),
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=error_type,
            message=str(exc.detail) if exc.detail else "An error occurred",
            details=None,
        ).model_dump(),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Handle Pydantic validation errors with standard error response format."""
    # Extract validation error details
    errors = exc.errors()
    error_details: list[dict[str, Any]] = []
    for error in errors:
        error_details.append({
            "field": ".".join(str(loc) for loc in error.get("loc", [])),
            "message": error.get("msg", "Validation error"),
            "type": error.get("type", "unknown"),
        })

    logger.warning(
        "Validation error occurred",
        path=str(request.url.path),
        error_count=len(errors),
        errors=error_details,
    )
    return JSONResponse(
        status_code=422,
        content=ErrorResponse(
            error="validation_error",
            message="Request validation failed",
            details={"errors": error_details},
        ).model_dump(),
    )


async def rate_limit_exception_handler(
    request: Request, exc: RateLimitExceeded
) -> JSONResponse:
    """Handle rate limit exceeded with standard error response format."""
    logger.warning(
        "Rate limit exceeded",
        path=str(request.url.path),
        detail=str(exc.detail) if hasattr(exc, "detail") else "Rate limit exceeded",
    )
    return JSONResponse(
        status_code=429,
        content=ErrorResponse(
            error="rate_limit_exceeded",
            message=str(exc.detail) if hasattr(exc, "detail") else "Rate limit exceeded",
            details=None,
        ).model_dump(),
    )


async def generic_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Handle unexpected exceptions with standard error response format."""
    logger.error(
        "Unexpected error occurred",
        path=str(request.url.path),
        error_type=type(exc).__name__,
        error_message=str(exc),
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="internal_error",
            message="An unexpected error occurred",
            details=None,
        ).model_dump(),
    )


async def check_orphaned_extraction_tasks() -> None:
    """Check for and log warnings about orphaned extraction tasks on startup.

    Detects two types of stuck extractions:
    1. Tasks with non-null extraction_task_id but no corresponding running asyncio task
       (server crashed while extraction was running)
    2. Tasks with extraction_status='extracting' but null extraction_task_id
       (failed to set task_id after setting status to extracting)

    Both are reset to pending status so they can be retried.
    """
    from sqlalchemy import or_, select, update

    from backend.core.enums import ExtractionStatus
    from backend.db.models.data_source import DataSource
    from backend.db.session import get_session_factory

    try:
        session_factory = get_session_factory()
        async with session_factory() as session:
            # Find data sources with stuck extractions:
            # 1. extraction_task_id IS NOT NULL (orphaned with task_id)
            # 2. extraction_status='extracting' AND extraction_task_id IS NULL (stuck without task_id)
            result = await session.execute(
                select(DataSource).where(
                    or_(
                        DataSource.extraction_task_id.isnot(None),
                        (
                            DataSource.extraction_status
                            == ExtractionStatus.EXTRACTING.value
                        )
                        & DataSource.extraction_task_id.is_(None),
                    )
                )
            )
            orphaned_sources = result.scalars().all()

            if orphaned_sources:
                # Categorize for logging
                with_task_id = [
                    s for s in orphaned_sources if s.extraction_task_id is not None
                ]
                without_task_id = [
                    s for s in orphaned_sources if s.extraction_task_id is None
                ]

                logger.warning(
                    "Found stuck extraction tasks from previous server run",
                    total_count=len(orphaned_sources),
                    with_task_id_count=len(with_task_id),
                    without_task_id_count=len(without_task_id),
                    task_ids=[s.extraction_task_id for s in with_task_id],
                    source_types=[s.source_type for s in orphaned_sources],
                )

                # Reset stuck tasks to pending status so they can be retried
                for source in orphaned_sources:
                    has_task_id = source.extraction_task_id is not None
                    error_msg = (
                        "Task was orphaned due to server restart"
                        if has_task_id
                        else "Extraction was stuck without task_id"
                    )
                    logger.warning(
                        "Resetting stuck extraction task",
                        task_id=source.extraction_task_id,
                        source_type=source.source_type,
                        user_id=str(source.user_id),
                        previous_status=source.extraction_status,
                        stuck_type="orphaned_task" if has_task_id else "stuck_extracting",
                    )

                    await session.execute(
                        update(DataSource)
                        .where(DataSource.id == source.id)
                        .values(
                            extraction_task_id=None,
                            extraction_status=ExtractionStatus.PENDING.value,
                            extraction_error=error_msg,
                        )
                    )

                await session.commit()
                logger.info(
                    "Reset stuck extraction tasks",
                    count=len(orphaned_sources),
                )
            else:
                logger.debug("No stuck extraction tasks found")
    except Exception as e:
        logger.error("Failed to check for stuck extraction tasks", error=str(e))


async def check_stuck_sync_status() -> None:
    """Check for and reset data sources stuck in 'syncing' status on startup.

    Detects data sources where sync_status='syncing' which indicates the server
    crashed or restarted while a sync was in progress.

    These are reset to sync_status='failed' so they can be retried.
    """
    from sqlalchemy import select, update

    from backend.core.enums import SyncStatus
    from backend.db.models.data_source import DataSource
    from backend.db.session import get_session_factory

    try:
        session_factory = get_session_factory()
        async with session_factory() as session:
            # Find data sources stuck in 'syncing' status
            result = await session.execute(
                select(DataSource).where(
                    DataSource.sync_status == SyncStatus.SYNCING.value
                )
            )
            stuck_sources = result.scalars().all()

            if stuck_sources:
                logger.warning(
                    "Found stuck sync operations from previous server run",
                    count=len(stuck_sources),
                    source_types=[s.source_type for s in stuck_sources],
                )

                # Reset stuck syncs to failed status so they can be retried
                for source in stuck_sources:
                    error_msg = "Sync was interrupted due to server restart"
                    logger.warning(
                        "Resetting stuck sync status",
                        source_type=source.source_type,
                        user_id=str(source.user_id),
                        previous_status=source.sync_status,
                    )

                    await session.execute(
                        update(DataSource)
                        .where(DataSource.id == source.id)
                        .values(
                            sync_status=SyncStatus.ERROR.value,
                            sync_error=error_msg,
                        )
                    )

                await session.commit()
                logger.info(
                    "Reset stuck sync statuses",
                    count=len(stuck_sources),
                )
            else:
                logger.debug("No stuck sync operations found")
    except Exception as e:
        logger.error("Failed to check for stuck sync operations", error=str(e))


async def recover_failed_extractions() -> None:
    """Reset failed extractions on startup so they can be retried.

    Finds data sources with extraction_status='error' that haven't exceeded
    the maximum retry count, increments their retry count, and resets them
    to 'pending' status.

    This allows the system to self-heal from transient failures that may have
    occurred before a server restart.
    """
    from sqlalchemy import select

    from backend.core.enums import ExtractionStatus
    from backend.db.models.data_source import DataSource
    from backend.db.session import get_session_factory
    from backend.workers.tasks.cleanup import MAX_EXTRACTION_RETRIES

    try:
        session_factory = get_session_factory()
        async with session_factory() as session:
            # Find sources with error status that can still be retried
            result = await session.execute(
                select(DataSource).where(
                    DataSource.extraction_status == ExtractionStatus.ERROR.value,
                    DataSource.extraction_retry_count < MAX_EXTRACTION_RETRIES,
                )
            )
            failed_sources = result.scalars().all()

            if failed_sources:
                logger.info(
                    "Found failed extractions eligible for startup retry",
                    count=len(failed_sources),
                    source_types=[s.source_type for s in failed_sources],
                )

                # Reset each source to pending and increment retry count
                for source in failed_sources:
                    previous_retry_count = source.extraction_retry_count
                    source.extraction_retry_count += 1
                    source.extraction_status = ExtractionStatus.PENDING.value
                    source.extraction_error = None

                    logger.info(
                        "Reset failed extraction for startup retry",
                        source_id=str(source.id),
                        source_type=source.source_type,
                        user_id=str(source.user_id),
                        previous_retry_count=previous_retry_count,
                        new_retry_count=source.extraction_retry_count,
                    )

                await session.commit()
                logger.info(
                    "Reset failed extractions for retry",
                    count=len(failed_sources),
                )

                # Trigger background sync for each affected user
                import asyncio
                from collections import defaultdict
                from backend.services.background_sync import trigger_background_sync

                user_sources: dict = defaultdict(list)
                for source in failed_sources:
                    user_sources[source.user_id].append(source.source_type)

                for uid, source_types in user_sources.items():
                    asyncio.create_task(trigger_background_sync(uid, source_types=source_types))
                    logger.info(
                        "Triggered background sync for startup recovery",
                        user_id=str(uid),
                        source_types=source_types,
                    )
            else:
                logger.debug("No failed extractions eligible for startup retry")
    except Exception as e:
        logger.error("Failed to recover failed extractions", error=str(e))


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context manager for startup/shutdown events."""
    settings = get_settings()
    logger.info(
        "Starting Continuum",
        app_name=settings.app_name,
        environment=settings.app_env,
        debug=settings.debug,
    )

    # Check for orphaned extraction tasks from previous server run
    await check_orphaned_extraction_tasks()

    # Check for stuck sync operations from previous server run
    await check_stuck_sync_status()

    # Recover failed extractions eligible for retry
    await recover_failed_extractions()

    # Initialize background workers and scheduler
    scheduler = None
    if settings.enable_background_workers:
        try:
            from backend.workers import BackgroundWorker, TaskScheduler
            from backend.workers.tasks import register_all_tasks

            # Register all task handlers
            register_all_tasks()

            # Create and start worker and scheduler
            worker = BackgroundWorker(name="main-worker", max_concurrent=5)
            scheduler = TaskScheduler(worker=worker)
            await scheduler.start()

            # Schedule periodic tasks
            scheduler.schedule_hourly(
                "cleanup.expire_prompts",
                run_immediately=False,
            )

            # Schedule hourly retry of failed extractions
            scheduler.schedule_hourly(
                "cleanup.retry_failed_extractions",
                run_immediately=False,
            )

            # Schedule 24-hour periodic sync for all users
            scheduler.schedule_daily(
                "sync.all_users",
                run_immediately=False,
                stale_hours=24,
            )

            # Store scheduler in app state for API access
            app.state.scheduler = scheduler
            app.state.worker = worker

            logger.info("Background workers started")
        except Exception as e:
            logger.warning(f"Failed to start background workers: {e}")

    yield

    # Shutdown background workers
    if scheduler and scheduler.is_running:
        logger.info("Stopping background workers...")
        await scheduler.stop(timeout=30.0)
        logger.info("Background workers stopped")

    logger.info("Shutting down Continuum")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    # Default error responses for OpenAPI documentation
    default_responses = {
        400: {
            "description": "Bad Request",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "error": "bad_request",
                        "message": "Invalid request parameters",
                        "details": None,
                    }
                }
            },
        },
        401: {
            "description": "Authentication Error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "error": "authentication_error",
                        "message": "Authentication failed",
                        "details": None,
                    }
                }
            },
        },
        403: {
            "description": "Authorization Error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "error": "authorization_error",
                        "message": "Not authorized to access this resource",
                        "details": None,
                    }
                }
            },
        },
        404: {
            "description": "Not Found",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "error": "not_found",
                        "message": "Resource not found",
                        "details": None,
                    }
                }
            },
        },
        422: {
            "description": "Validation Error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "error": "validation_error",
                        "message": "Request validation failed",
                        "details": {
                            "errors": [
                                {"field": "body.name", "message": "Field required", "type": "missing"}
                            ]
                        },
                    }
                }
            },
        },
        429: {
            "description": "Rate Limit Exceeded",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "error": "rate_limit_exceeded",
                        "message": "Rate limit exceeded. Please try again later.",
                        "details": None,
                    }
                }
            },
        },
        500: {
            "description": "Internal Server Error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "example": {
                        "error": "internal_error",
                        "message": "An unexpected error occurred",
                        "details": None,
                    }
                }
            },
        },
    }

    app = FastAPI(
        title=settings.app_name,
        description="AI-powered personal context platform - An AI that actually knows you",
        version="0.1.0",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        openapi_url="/openapi.json" if settings.debug else None,
        lifespan=lifespan,
        responses=default_responses,
    )

    # Add security middleware (order matters - LIFO)
    # 1. Security headers (outermost - adds headers to all responses)
    app.add_middleware(SecurityHeadersMiddleware, environment=settings.app_env)

    # 2. Rate limiting via slowapi
    # Attach limiter to app state for use in route decorators
    app.state.limiter = limiter

    # 3. Exception handlers for consistent error response format
    # Order: specific to generic (ContinuumError, HTTPException, validation, rate limit, generic)
    app.add_exception_handler(ContinuumError, continuum_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(RateLimitExceeded, rate_limit_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)

    # 4. CORS (innermost - processes requests first)
    # Uses effective_cors_origins which respects production settings
    cors_origins = settings.effective_cors_origins

    # Warn if production environment uses wildcard CORS patterns
    if settings.is_production:
        wildcard_origins = [o for o in cors_origins if "*" in o]
        if wildcard_origins:
            logger.warning(
                "Production CORS configuration contains wildcard patterns",
                wildcard_origins=wildcard_origins,
                recommendation="Set CORS_ORIGINS_PRODUCTION to explicit domains",
            )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include API routes
    app.include_router(api_router, prefix="/api")

    # Health check endpoint (must be defined before catch-all route)
    @app.get("/health")
    async def health_check() -> dict:
        """Health check endpoint."""
        return {
            "status": "healthy",
            "app": settings.app_name
        }

    # Serve static frontend files in production (must be last due to catch-all route)
    # Check multiple possible locations for static files
    possible_static_dirs = [
        Path("/app/static"),  # Docker production path
        Path(__file__).parent.parent / "static",  # Alternative production path
        Path(__file__).parent.parent / "dist" / "public",  # Local dev path
    ]

    static_dir = None
    for candidate in possible_static_dirs:
        if candidate.exists() and (candidate / "index.html").exists():
            static_dir = candidate
            logger.info(f"Serving static files from: {static_dir}")
            break

    if static_dir:
        # Mount assets directory for JS/CSS with caching
        assets_dir = static_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            """Serve SPA frontend for all non-API routes."""
            file_path = static_dir / full_path
            if file_path.exists() and file_path.is_file():
                return FileResponse(file_path)
            return FileResponse(static_dir / "index.html")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
