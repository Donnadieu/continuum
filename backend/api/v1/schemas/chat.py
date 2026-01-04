"""Chat-related Pydantic schemas."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from backend.api.v1.schemas.entities import EntityBrief


class EvidenceItem(BaseModel):
    """A piece of evidence supporting a claim in the response."""

    id: UUID
    claim: str = Field(..., description="The specific claim this evidence supports")
    source_type: str = Field(..., description="Type of source: email, calendar, contact")
    source_date: datetime = Field(..., description="When the source artifact was created")
    source_snippet: str = Field(..., description="Relevant text from the source")
    confidence: float = Field(..., ge=0, le=1, description="Confidence score 0-1")
    extraction_method: str = Field(..., description="How this was extracted: direct, llm_extraction, inference")


class ChatRequest(BaseModel):
    """Request to send a chat message."""

    message: str = Field(..., min_length=1, max_length=10000, description="User's message")
    conversation_id: Optional[UUID] = Field(
        None, description="Continue existing conversation, or None for new"
    )
    include_evidence: bool = Field(True, description="Include evidence in response")


class ChatResponse(BaseModel):
    """Response from the chat endpoint."""

    message: str = Field(..., description="AI's response with inline citations")
    conversation_id: UUID = Field(..., description="Conversation ID for continuity")
    evidence: List[EvidenceItem] = Field(
        default_factory=list, description="Evidence supporting claims"
    )
    entities_mentioned: List[EntityBrief] = Field(
        default_factory=list, description="Entities referenced in the response"
    )
    confidence_score: float = Field(..., ge=0, le=1, description="Overall confidence")


class MessageResponse(BaseModel):
    """A single message in a conversation."""

    id: UUID
    role: str = Field(..., description="user or assistant")
    content: str
    evidence_ids: List[UUID] = Field(default_factory=list)
    entity_ids: List[UUID] = Field(default_factory=list)
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationResponse(BaseModel):
    """A conversation with message history."""

    id: UUID
    title: Optional[str] = None
    messages: List[MessageResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
