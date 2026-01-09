"""Chat-related Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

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


class StreamChunk(BaseModel):
    """A single chunk in a streaming response."""

    token: str = Field(..., description="The token or text chunk")
    done: bool = Field(False, description="Whether this is the final chunk")
    entities: Optional[List[Dict[str, Any]]] = Field(
        None, description="Entities mentioned (only in final chunk)"
    )
    confidence: Optional[float] = Field(
        None, ge=0, le=1, description="Overall confidence (only in final chunk)"
    )


class MessageResponse(BaseModel):
    """A single message in a conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str = Field(..., description="user or assistant")
    content: str
    evidence_ids: List[UUID] = Field(default_factory=list)
    entity_ids: List[UUID] = Field(default_factory=list)
    created_at: datetime


class ConversationResponse(BaseModel):
    """A conversation with message history."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: Optional[str] = None
    messages: List[MessageResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ConversationListResponse(BaseModel):
    """Paginated list of conversations."""

    items: List[ConversationResponse] = Field(
        default_factory=list, description="List of conversations"
    )
    total: int = Field(..., description="Total number of conversations")
    page: int = Field(..., description="Current page number (1-indexed)")
    page_size: int = Field(..., description="Number of items per page")
