"""Onboarding endpoints."""

from datetime import datetime, timezone
from typing import Annotated, List

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.schemas.onboarding import (
    OnboardingStatusResponse,
    OnboardingCompleteResponse,
)
from backend.db.session import get_db_session
from backend.db.models.user import User
from backend.db.models.data_source import DataSource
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
    # Get connected data sources
    result = await db.execute(
        select(DataSource.source_type).where(DataSource.user_id == current_user.id)
    )
    connected_sources = [row[0] for row in result.all()]

    return OnboardingStatusResponse(
        onboarding_completed=current_user.onboarding_completed_at is not None,
        completed_at=current_user.onboarding_completed_at,
        connected_sources=connected_sources,
    )


@router.post("/complete", response_model=OnboardingCompleteResponse)
async def complete_onboarding(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> OnboardingCompleteResponse:
    """
    Mark onboarding as complete.

    Requires at least one data source to be connected.
    """
    # Check if user has at least one data source
    result = await db.execute(
        select(DataSource).where(DataSource.user_id == current_user.id).limit(1)
    )
    data_source = result.scalar_one_or_none()

    if data_source is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one data source must be connected before completing onboarding",
        )

    # Mark onboarding as complete
    now = datetime.now(timezone.utc)
    current_user.onboarding_completed_at = now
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
