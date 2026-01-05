"""Onboarding-related Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class OnboardingStatusResponse(BaseModel):
    """Response for onboarding status check."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    onboarding_completed: bool = Field(serialization_alias="onboardingCompleted")
    completed_at: Optional[datetime] = Field(default=None, serialization_alias="completedAt")
    connected_sources: List[str] = Field(serialization_alias="connectedSources")


class OnboardingCompleteResponse(BaseModel):
    """Response for completing onboarding."""

    model_config = ConfigDict(populate_by_name=True)

    success: bool
    completed_at: datetime = Field(serialization_alias="completedAt")


class DataSourceResponse(BaseModel):
    """Response for a connected data source."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    source_type: str = Field(serialization_alias="sourceType")
    last_sync_at: Optional[datetime] = Field(default=None, serialization_alias="lastSyncAt")
    sync_status: str = Field(serialization_alias="syncStatus")
    created_at: datetime = Field(serialization_alias="createdAt")
