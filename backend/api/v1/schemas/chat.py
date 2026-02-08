"""Chat-related Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.api.v1.schemas.common import PaginationMetadata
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


class SuggestedPromptOption(BaseModel):
    """An option for a suggested prompt."""

    value: str = Field(..., description="Option value to send when selected")
    label: str = Field(..., description="Display label for the option")


class SuggestedPrompt(BaseModel):
    """A suggested prompt for progressive capture inline in chat."""

    prompt_type: str = Field(
        ...,
        description="Type of prompt: relationship, significance, preference, disambiguation, confirmation"
    )
    question: str = Field(..., description="The question to ask the user")
    entity_id: Optional[UUID] = Field(None, description="ID of the entity this prompt is about")
    entity_name: Optional[str] = Field(None, description="Name of the entity for display")
    options: List[SuggestedPromptOption] = Field(
        default_factory=list,
        description="Quick-answer options for the user"
    )


class ChatRequest(BaseModel):
    """Request to send a chat message."""

    message: str = Field(..., min_length=1, max_length=10000, description="User's message")
    conversation_id: Optional[UUID] = Field(
        None, description="Continue existing conversation, or None for new"
    )
    include_evidence: bool = Field(True, description="Include evidence in response")
    attachment_ids: Optional[List[UUID]] = Field(
        None, description="IDs of uploaded attachments to include"
    )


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
    suggested_prompts: List[SuggestedPrompt] = Field(
        default_factory=list,
        description="Suggested prompts for progressive capture based on low-confidence entities"
    )


class StreamChunk(BaseModel):
    """A single chunk in a streaming response."""

    token: str = Field(..., description="The token or text chunk")
    done: bool = Field(False, description="Whether this is the final chunk")
    error: bool = Field(False, description="Whether this chunk represents an error")
    conversation_id: Optional[UUID] = Field(
        None, description="Conversation ID for continuity (only in final chunk)"
    )
    entities: Optional[List[Dict[str, Any]]] = Field(
        None, description="Entities mentioned (only in final chunk)"
    )
    confidence: Optional[float] = Field(
        None, ge=0, le=1, description="Overall confidence (only in final chunk)"
    )
    suggested_prompts: Optional[List[SuggestedPrompt]] = Field(
        None,
        description="Suggested prompts for progressive capture (only in final chunk)"
    )
    evidence: Optional[List["EvidenceItem"]] = Field(
        None,
        description="Evidence supporting the response (only in final chunk)"
    )
    user_message_id: Optional[UUID] = Field(
        None, description="Backend ID of the user message (only in final chunk)"
    )
    assistant_message_id: Optional[UUID] = Field(
        None, description="Backend ID of the assistant message (only in final chunk)"
    )


# ============================================
# Feedback schemas
# ============================================

class FeedbackRequest(BaseModel):
    """Request to submit feedback on a message."""

    rating: str = Field(..., description="Feedback rating: 'up' or 'down'", pattern="^(up|down)$")
    comment: Optional[str] = Field(None, max_length=2000, description="Optional comment (for thumbs down)")


class FeedbackResponse(BaseModel):
    """Response after submitting feedback."""

    id: UUID
    message_id: UUID
    rating: str
    comment: Optional[str] = None
    created_at: datetime


# ============================================
# Message management schemas
# ============================================

class MessageUpdateRequest(BaseModel):
    """Request to edit a message's content."""

    content: str = Field(..., min_length=1, max_length=10000, description="New message content")


# ============================================
# Attachment schemas
# ============================================

class AttachmentResponse(BaseModel):
    """Response after uploading an attachment."""

    id: UUID
    filename: str
    mime_type: str
    size_bytes: int


# ============================================
# Message and conversation responses
# ============================================

class MessageResponse(BaseModel):
    """A single message in a conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str = Field(..., description="user or assistant")
    content: str
    evidence_ids: List[UUID] = Field(default_factory=list)
    entity_ids: List[UUID] = Field(default_factory=list)
    evidence: List[EvidenceItem] = Field(
        default_factory=list, description="Evidence items supporting the response"
    )
    feedback: Optional[str] = Field(None, description="User's feedback rating: 'up', 'down', or null")
    created_at: datetime


class ConversationResponse(BaseModel):
    """A conversation with message history."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: Optional[str] = None
    messages: List[MessageResponse] = Field(default_factory=list)
    message_count: int = Field(0, description="Total number of messages")
    last_message_snippet: Optional[str] = Field(None, description="Preview of last message")
    created_at: datetime
    updated_at: datetime


class ConversationListResponse(BaseModel):
    """Paginated list of conversations."""

    items: List[ConversationResponse] = Field(
        default_factory=list, description="List of conversations"
    )
    pagination: PaginationMetadata = Field(..., description="Pagination metadata")
