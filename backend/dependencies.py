"""FastAPI dependency injection providers."""

from typing import TYPE_CHECKING, Annotated

import structlog
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import Settings, get_settings
from backend.core.exceptions import AuthenticationError
from backend.db.models.user import User
from backend.db.session import get_db_session
from supabase import Client, create_client

if TYPE_CHECKING:
    from backend.memory.service import MemoryService

logger = structlog.get_logger()

# HTTP Bearer token scheme for Supabase JWT
security = HTTPBearer(auto_error=False)


def get_supabase_client() -> Client:
    """Get the Supabase client."""
    settings = get_settings()
    return create_client(settings.supabase_url, settings.supabase_anon_key)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    """
    Validate the Supabase JWT token and return the current user.

    This dependency:
    1. Extracts the JWT from the Authorization header
    2. Verifies it with Supabase
    3. Retrieves or creates the user in our database
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    try:
        # Verify token with Supabase
        supabase = create_client(settings.supabase_url, settings.supabase_anon_key)
        user_response = supabase.auth.get_user(token)

        if not user_response or not user_response.user:
            raise AuthenticationError("Invalid or expired token")

        supabase_user = user_response.user

        # Get or create user in our database using repository
        from backend.db.repositories import UserRepository

        user_repo = UserRepository(db)
        user = await user_repo.get_by_id(supabase_user.id)

        if user is None:
            # Create new user record
            user = await user_repo.create_user(
                user_id=supabase_user.id,
                email=supabase_user.email,
                display_name=supabase_user.user_metadata.get("full_name"),
            )
            await db.commit()
            logger.info("Created new user", user_id=str(user.id), email=user.email)

        return user

    except AuthenticationError as e:
        logger.error("AuthenticationError", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e
    except Exception as e:
        logger.error("Authentication error", error=str(e), error_type=type(e).__name__)
        import traceback
        logger.error("Traceback", tb=traceback.format_exc())
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e


async def get_current_user_optional(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User | None:
    """
    Same as get_current_user but returns None instead of raising on missing auth.
    Useful for endpoints that work differently for authenticated vs anonymous users.
    """
    if credentials is None:
        return None

    try:
        return await get_current_user(credentials, db, settings)
    except HTTPException:
        return None


def get_memory_service() -> "MemoryService":
    """Get the MemoryService instance.

    Returns a MemoryService with Storage service. Neo4j graph service
    is optional and must be configured separately if needed.
    """
    from backend.memory.service import get_memory_service as _get_memory_service

    return _get_memory_service()
