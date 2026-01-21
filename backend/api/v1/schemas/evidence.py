"""Evidence-related Pydantic schemas."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.api.v1.schemas.common import PaginationMetadata


class EvidenceLinkResponse(BaseModel):
    """An evidence link connecting a claim to its source."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_type: str = Field(..., description="Type: entity_attribute, relationship, event, fact")
    claim_id: UUID = Field(..., description="ID of the entity/relationship/event")
    claim_field: Optional[str] = Field(None, description="Specific field being claimed")
    source_artifact_id: UUID
    source_artifact_type: Optional[str] = None
    source_artifact_date: Optional[datetime] = None
    extraction_method: str = Field(..., description="Method: direct, llm_extraction, inference")
    extraction_prompt: Optional[str] = None
    extracted_text: str = Field(..., description="The text supporting this claim")
    confidence_score: float = Field(..., ge=0, le=1)
    created_at: datetime


class EvidenceVerifyRequest(BaseModel):
    """Request to verify a claim against evidence (legacy text-based)."""

    claim: str = Field(..., description="The claim to verify")
    entity_ids: list[UUID] = Field(default_factory=list, description="Entities to check")


class ClaimVerificationRequest(BaseModel):
    """Request to verify or reject a specific claim."""

    claim_id: UUID = Field(..., description="ID of the claim to verify/reject")
    verified: bool = Field(..., description="Whether the claim is verified (True) or rejected (False)")
    notes: Optional[str] = Field(None, description="Optional notes about the verification")


class ClaimResponse(BaseModel):
    """Response with claim details."""

    id: UUID = Field(..., description="Claim ID")
    claim_type: str = Field(..., description="Type of claim (fact, preference, relationship)")
    subject_type: str = Field(..., description="Type of subject (person, place, project)")
    subject_id: Optional[str] = Field(None, description="URN reference to subject entity")
    claim_text: str = Field(..., description="Natural language claim description")
    confidence: float = Field(..., ge=0, le=1, description="Confidence score")
    verification_status: str = Field(..., description="Verification status")
    verified_at: Optional[datetime] = Field(None, description="When claim was verified")
    verified_by: Optional[str] = Field(None, description="How claim was verified")
    evidence_count: int = Field(..., description="Number of supporting evidence records")


class ClaimVerificationResponse(BaseModel):
    """Response from claim verification."""

    claim: ClaimResponse = Field(..., description="Updated claim with verification status")
    verification_evidence_id: UUID = Field(..., description="ID of the verification evidence record")
    message: str = Field(..., description="Human-readable verification result")


class EvidenceVerifyResponse(BaseModel):
    """Response from evidence verification."""

    claim: str
    is_verified: bool
    confidence: float
    supporting_evidence: list[EvidenceLinkResponse]
    contradicting_evidence: list[EvidenceLinkResponse] = Field(default_factory=list)
    summary: str = Field(..., description="Human-readable verification summary")


class EvidenceListResponse(BaseModel):
    """Paginated list of evidence links."""

    items: List[EvidenceLinkResponse]
    pagination: PaginationMetadata
