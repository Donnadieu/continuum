"""Google OAuth integration endpoints."""

from typing import Annotated, List
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import Settings, get_settings
from backend.db.models.user import User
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
class GoogleAuthUrlResponse(BaseModel):
    """Google OAuth URL response."""

    model_config = ConfigDict(populate_by_name=True)

    auth_url: str = Field(serialization_alias="authUrl")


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
