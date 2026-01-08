"""Onboarding endpoints."""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.schemas.onboarding import (
    OnboardingStatusResponse,
    OnboardingCompleteResponse,
)
from backend.db.session import get_db_session
from backend.db.models.user import User
from backend.dependencies import get_current_user

logger = structlog.get_logger()
router = APIRouter()


@router.get("/status", response_model=OnboardingStatusResponse)
async def get_onboarding_status(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> OnboardingStatusResponse:
    """
    Get the current user's onboarding status.

    Returns whether onboarding is completed and list of connected sources.
    """
    from backend.db.repositories import DataSourceRepository, UserRepository

    data_source_repo = DataSourceRepository(db)
    user_repo = UserRepository(db)

    # Get connected data sources
    sources = await data_source_repo.get_all_for_user(current_user.id)
    connected_sources = [source.source_type for source in sources]

    return OnboardingStatusResponse(
        onboarding_completed=await user_repo.is_onboarding_complete(current_user),
        completed_at=current_user.onboarding_completed_at,
        connected_sources=connected_sources,
    )


@router.post("/completions", response_model=OnboardingCompleteResponse)
async def complete_onboarding(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> OnboardingCompleteResponse:
    """
    Create an onboarding completion record to mark onboarding as complete.

    Requires at least one data source to be connected.
    """
    from backend.db.repositories import DataSourceRepository, UserRepository

    data_source_repo = DataSourceRepository(db)
    user_repo = UserRepository(db)

    # Check if user has at least one data source
    has_source = await data_source_repo.has_any_source(current_user.id)

    if not has_source:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one data source must be connected before completing onboarding",
        )

    # Mark onboarding as complete
    updated_user = await user_repo.mark_onboarding_complete(current_user)
    now = updated_user.onboarding_completed_at
    await db.commit()

    logger.info(
        "User completed onboarding",
        user_id=str(current_user.id),
        completed_at=now.isoformat(),
    )

    return OnboardingCompleteResponse(
        success=True,
        completed_at=now,
    )
