"""Onboarding-related Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class OnboardingStatusResponse(BaseModel):
    """Response for onboarding status check."""

    model_config = ConfigDict(from_attributes=True)

    onboarding_completed: bool
    completed_at: Optional[datetime] = None
    connected_sources: List[str]


class OnboardingCompleteResponse(BaseModel):
    """Response for completing onboarding."""

    success: bool
    completed_at: datetime


class DataSourceResponse(BaseModel):
    """Response for a connected data source."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    source_type: str
    last_sync_at: Optional[datetime] = None
    sync_status: str
    created_at: datetime
