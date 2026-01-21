"""Pydantic schemas for the prompts API."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


def to_camel(string: str) -> str:
    """Convert snake_case to camelCase."""
    components = string.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


class CamelCaseModel(BaseModel):
    """Base model that converts snake_case to camelCase for JSON serialization."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        serialize_by_alias=True,
    )


class PromptOption(CamelCaseModel):
    """Single answer option for a prompt."""

    value: str = Field(..., description="Option value to be stored")
    label: str = Field(..., description="Display label for the option")


class PromptBase(CamelCaseModel):
    """Base prompt fields."""

    prompt_type: str = Field(..., description="Type: relationship, preference, significance, disambiguation, confirmation")
    question: str = Field(..., description="The question to display")
    context: Optional[str] = Field(None, description="Additional context")
    entity_id: Optional[str] = Field(None, description="URN reference to the entity")
    entity_type: Optional[str] = Field(None, description="Type: person, organization, place, episode")
    entity_name: Optional[str] = Field(None, description="Display name for the entity")


class PromptCreate(PromptBase):
    """Schema for creating a prompt."""

    options: Optional[List[PromptOption]] = Field(None, description="Answer options")
    allow_custom: bool = Field(True, description="Allow custom free-form answers")
    priority: int = Field(0, ge=0, description="Display priority (higher = more important)")
    expires_in_days: Optional[int] = Field(30, ge=1, description="Days until expiration")


class PromptResponse(PromptBase):
    """Schema for a prompt response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Prompt UUID")
    options: Optional[List[PromptOption]] = Field(None, description="Answer options")
    allow_custom: bool = Field(..., description="Allow custom free-form answers")
    status: str = Field(..., description="Status: pending, answered, skipped, dismissed, expired")
    answer: Optional[str] = Field(None, description="Selected answer value")
    custom_input: Optional[str] = Field(None, description="Custom input text")
    answered_at: Optional[datetime] = Field(None, description="When answered")
    priority: int = Field(..., description="Display priority")
    show_after: Optional[datetime] = Field(None, description="When to show again (for skipped)")
    expires_at: Optional[datetime] = Field(None, description="When this prompt expires")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class PromptPaginationMetadata(CamelCaseModel):
    """Pagination metadata for prompt list response."""

    page: int = Field(..., description="Current page number (1-indexed)")
    page_size: int = Field(..., description="Number of items per page")
    total: int = Field(..., ge=0, description="Total count of matching prompts")
    total_pages: int = Field(..., description="Total number of pages")
    has_more: bool = Field(..., description="Whether there are more pages")

    @classmethod
    def from_pagination(cls, total: int, page: int, page_size: int) -> "PromptPaginationMetadata":
        """Create pagination metadata from total count and page parameters."""
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
        has_more = page < total_pages
        return cls(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
            has_more=has_more,
        )


class PromptListResponse(CamelCaseModel):
    """Schema for listing prompts with pagination."""

    items: List[PromptResponse] = Field(..., description="List of prompts")
    pagination: PromptPaginationMetadata = Field(..., description="Pagination metadata")


class PromptRespondRequest(CamelCaseModel):
    """Schema for responding to a prompt."""

    answer: str = Field(..., min_length=1, description="Selected answer value")
    custom_input: Optional[str] = Field(None, max_length=1000, description="Custom input if 'other' selected")


class PromptSkipRequest(CamelCaseModel):
    """Schema for skipping a prompt."""

    show_after_hours: int = Field(24, ge=1, le=168, description="Hours until prompt shows again (1-168)")


class PromptStats(CamelCaseModel):
    """Schema for prompt statistics."""

    total_pending: int = Field(..., ge=0, description="Pending prompts count")
    total_answered: int = Field(..., ge=0, description="Answered prompts count")
    total_skipped: int = Field(..., ge=0, description="Skipped prompts count")
    total_dismissed: int = Field(..., ge=0, description="Dismissed prompts count")
    by_type: dict = Field(..., description="Pending counts by prompt type")


class GeneratePromptsRequest(CamelCaseModel):
    """Schema for triggering prompt generation."""

    max_prompts: int = Field(20, ge=1, le=100, description="Maximum prompts to generate")


class GeneratePromptsResponse(CamelCaseModel):
    """Schema for prompt generation response."""

    prompts_created: int = Field(..., ge=0, description="Number of prompts created")
    message: str = Field(..., description="Status message")


class ApplyAnswerResponse(CamelCaseModel):
    """Schema for answer application response."""

    success: bool = Field(..., description="Whether the answer was applied")
    message: str = Field(..., description="Status message")
    prompt: PromptResponse = Field(..., description="Updated prompt")
