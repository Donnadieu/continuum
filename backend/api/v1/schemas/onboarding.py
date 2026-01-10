"""Onboarding-related Pydantic schemas."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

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


# Onboarding Chat Schemas


class OnboardingChatMessageResponse(BaseModel):
    """A single message in the onboarding chat."""

    model_config = ConfigDict(populate_by_name=True)

    role: str = Field(..., description="Message role: 'user' or 'assistant'")
    content: str = Field(..., description="Message content")
    created_at: datetime = Field(serialization_alias="createdAt")


class OnboardingChatStartResponse(BaseModel):
    """Response for starting the onboarding chat."""

    model_config = ConfigDict(populate_by_name=True)

    message: str = Field(..., description="The assistant's greeting/initial message")
    conversation_id: UUID = Field(serialization_alias="conversationId")
    is_complete: bool = Field(False, serialization_alias="isComplete")
    progress: int = Field(0, ge=0, le=100, description="Chat progress percentage 0-100")
    next_question_key: Optional[str] = Field(
        None,
        serialization_alias="nextQuestionKey",
        description="Key for the next question being asked",
    )


class OnboardingChatRequest(BaseModel):
    """Request to send a message in the onboarding chat."""

    message: str = Field(..., min_length=1, max_length=2000, description="User's message")
    conversation_id: UUID = Field(
        ..., description="Conversation ID from start endpoint", alias="conversationId"
    )

    model_config = ConfigDict(populate_by_name=True)


class ExtractedProfileData(BaseModel):
    """Structured profile data extracted from user's message."""

    display_name: Optional[str] = Field(
        None, serialization_alias="displayName", description="User's preferred name"
    )
    profession: Optional[str] = Field(
        None, description="User's profession or job title"
    )
    location: Optional[str] = Field(
        None, description="User's location (city, country)"
    )
    about: Optional[str] = Field(
        None, description="Brief description about the user"
    )

    model_config = ConfigDict(populate_by_name=True)


class OnboardingChatResponse(BaseModel):
    """Response from the onboarding chat endpoint."""

    model_config = ConfigDict(populate_by_name=True)

    message: str = Field(..., description="The assistant's response message")
    conversation_id: UUID = Field(serialization_alias="conversationId")
    is_complete: bool = Field(False, serialization_alias="isComplete")
    progress: int = Field(0, ge=0, le=100, description="Chat progress percentage 0-100")
    next_question_key: Optional[str] = Field(
        None,
        serialization_alias="nextQuestionKey",
        description="Key for the next question being asked",
    )
    extracted_data: Optional[ExtractedProfileData] = Field(
        None,
        serialization_alias="extractedData",
        description="Profile data extracted from conversation",
    )
