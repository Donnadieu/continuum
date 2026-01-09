"""Memory dashboard API schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class MemoryStats(BaseModel):
    """Dashboard statistics for memory overview."""

    people_count: int = Field(default=0, description="Total number of people in memory")
    episode_count: int = Field(default=0, description="Total number of episodes")
    relationship_count: int = Field(default=0, description="Total number of relationships")
    knowledge_count: int = Field(default=0, description="Total semantic knowledge items")
    preference_count: int = Field(default=0, description="Total user preferences tracked")
    last_sync: Optional[datetime] = Field(default=None, description="Last sync timestamp")


class PersonSummary(BaseModel):
    """Summary of a person for list views."""

    id: str = Field(description="Person record URN or ID")
    name: str = Field(description="Person's canonical name")
    email: Optional[str] = Field(default=None, description="Primary email address")
    company: Optional[str] = Field(default=None, description="Current company/organization")
    title: Optional[str] = Field(default=None, description="Job title")
    relationship_type: Optional[str] = Field(
        default=None, description="Relationship type to user (friend, colleague, etc.)"
    )
    last_interaction: Optional[datetime] = Field(
        default=None, description="Date of last interaction/episode"
    )
    confidence: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Confidence score for this person record"
    )


class PersonDetail(PersonSummary):
    """Full person details including canonical record data."""

    phone: Optional[str] = Field(default=None, description="Phone number")
    location: Optional[str] = Field(default=None, description="Location or address")
    notes: Optional[str] = Field(default=None, description="Additional notes")
    aliases: List[str] = Field(default_factory=list, description="Alternative names or emails")
    tags: List[str] = Field(default_factory=list, description="Tags for categorization")
    is_verified: bool = Field(default=False, description="Whether this person info has been verified")
    episode_count: int = Field(default=0, description="Number of episodes involving this person")
    recent_episodes: List["EpisodeSummary"] = Field(
        default_factory=list, description="Recent episodes with this person"
    )
    created_at: Optional[datetime] = Field(default=None, description="Record creation timestamp")
    updated_at: Optional[datetime] = Field(default=None, description="Last update timestamp")
    version: int = Field(default=1, description="Record version")


class EpisodeSummary(BaseModel):
    """Summary of an episode for list views."""

    id: str = Field(description="Episode record URN or ID")
    summary: str = Field(description="Brief description of the episode")
    occurred_at: Optional[datetime] = Field(default=None, description="When the episode occurred")
    episode_type: str = Field(default="other", description="Type of episode (meeting, conversation, etc.)")
    participant_count: int = Field(default=0, description="Number of participants")
    significance: str = Field(default="minor", description="Significance level (major, moderate, minor)")


class PersonListResponse(BaseModel):
    """Paginated list of people."""

    items: List[PersonSummary]
    total: int = Field(description="Total number of people matching criteria")
    limit: int = Field(description="Maximum number of items returned")
    offset: int = Field(description="Offset from start of results")


class EpisodeListResponse(BaseModel):
    """Paginated list of episodes."""

    items: List[EpisodeSummary]
    total: int = Field(description="Total number of episodes matching criteria")
    limit: int = Field(description="Maximum number of items returned")
    offset: int = Field(description="Offset from start of results")


class PersonVerifyRequest(BaseModel):
    """Request to verify/correct person information."""

    name: Optional[str] = Field(default=None, description="Corrected name")
    email: Optional[str] = Field(default=None, description="Corrected email")
    company: Optional[str] = Field(default=None, description="Corrected company")
    title: Optional[str] = Field(default=None, description="Corrected title")
    phone: Optional[str] = Field(default=None, description="Corrected phone")
    location: Optional[str] = Field(default=None, description="Corrected location")
    notes: Optional[str] = Field(default=None, description="Additional notes")
    relationship_type: Optional[str] = Field(default=None, description="Relationship type")


class PersonVerifyResponse(BaseModel):
    """Response from verifying person information."""

    success: bool = Field(description="Whether the verification was successful")
    person: PersonDetail = Field(description="Updated person details")
    message: str = Field(default="Person verified successfully", description="Status message")


# Update forward reference for PersonDetail.recent_episodes
PersonDetail.model_rebuild()
