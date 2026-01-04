"""Authentication endpoints."""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.v1.schemas.auth import UserResponse
from backend.core.exceptions import AuthenticationError
from backend.dependencies import get_current_user
from backend.db.models.user import User

logger = structlog.get_logger()
router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    """
    Get the current authenticated user's profile.

    This endpoint verifies the Supabase JWT token and returns user info.
    """
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        display_name=current_user.display_name,
        created_at=current_user.created_at,
        updated_at=current_user.updated_at,
    )


@router.post("/logout")
async def logout(
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    """
    Logout the current user.

    Note: With Supabase Auth, the actual token invalidation happens client-side
    by calling supabase.auth.signOut(). This endpoint is for any server-side
    cleanup needed.
    """
    logger.info("User logged out", user_id=str(current_user.id))
    return {"message": "Successfully logged out"}
