"""Claim record schema for provenance assertions.

Claims represent assertions about the user that are derived from evidence.
They form the intermediate layer between raw evidence and higher-level
knowledge (entities, preferences, patterns, etc.).
"""

from pydantic import Field
from typing import Optional, List, Literal
from datetime import datetime
from enum import Enum

from backend.memory.schemas.base import CanonicalRecord, EvidenceRefLink, create_urn


class VerificationStatus(str, Enum):
    """Status of claim verification."""
    UNVERIFIED = "unverified"
    PENDING = "pending"
    VERIFIED = "verified"
    CONTRADICTED = "contradicted"
    DEPRECATED = "deprecated"


class ClaimRecord(CanonicalRecord):
    """Claim record for provenance assertions.

    Represents an assertion about the user derived from evidence.
    Claims link evidence to higher-level knowledge constructs and
    form the foundation of the provenance chain.

    Attributes:
        claim_type: Category of claim (fact, preference, relationship, event, trait)
        subject_type: Type of entity the claim is about (person, place, project, concept)
        subject_id: URN reference to the subject entity (if exists)
        claim_text: Natural language description of the claim
        confidence: Confidence score from 0.0 to 1.0
        verification_status: Current verification state of the claim
        evidence: List of evidence references supporting this claim
        inference_chain: Optional chain of reasoning for inferred claims
        verified_at: Timestamp when the claim was verified
        verified_by: How the claim was verified (user, system, inference)
    """

    type_name: str = Field(
        alias='@type',
        default='ClaimRecord',
        description="Record type for JSON-LD"
    )

    # Claim classification
    claim_type: str = Field(
        description="Category of claim (fact, preference, relationship, event, trait, belief)"
    )
    subject_type: str = Field(
        description="Type of entity the claim is about (person, place, project, concept, self)"
    )
    subject_id: Optional[str] = Field(
        default=None,
        description="URN reference to the subject entity (if it exists)"
    )

    # Claim content
    claim_text: str = Field(
        description="Natural language description of the claim"
    )

    # Confidence and verification
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score from 0.0 (no confidence) to 1.0 (certain)"
    )
    verification_status: VerificationStatus = Field(
        default=VerificationStatus.UNVERIFIED,
        description="Current verification state of the claim"
    )

    # Provenance
    evidence: List[EvidenceRefLink] = Field(
        default_factory=list,
        description="List of evidence references supporting this claim"
    )
    inference_chain: Optional[List[str]] = Field(
        default=None,
        description="Chain of reasoning steps for inferred claims"
    )

    # Verification tracking
    verified_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the claim was verified"
    )
    verified_by: Optional[str] = Field(
        default=None,
        description="How the claim was verified (user, system, inference, contradiction)"
    )

    @classmethod
    def create(
        cls,
        user_id: str,
        claim_type: str,
        subject_type: str,
        claim_text: str,
        confidence: float,
        evidence: Optional[List[EvidenceRefLink]] = None,
        subject_id: Optional[str] = None,
        inference_chain: Optional[List[str]] = None,
        verification_status: VerificationStatus = VerificationStatus.UNVERIFIED,
    ) -> "ClaimRecord":
        """Factory method to create a ClaimRecord with auto-generated URN.

        Args:
            user_id: Owner user ID for data isolation
            claim_type: Category of claim (fact, preference, relationship)
            subject_type: Type of entity the claim is about
            claim_text: Natural language description of the claim
            confidence: Confidence score from 0.0 to 1.0
            evidence: Optional list of evidence references
            subject_id: Optional URN reference to the subject entity
            inference_chain: Optional chain of reasoning for inferred claims
            verification_status: Initial verification status

        Returns:
            A new ClaimRecord instance with generated URN
        """
        urn = create_urn("claim", user_id)
        return cls(
            id=urn,
            user_id=user_id,
            claim_type=claim_type,
            subject_type=subject_type,
            subject_id=subject_id,
            claim_text=claim_text,
            confidence=confidence,
            evidence=evidence or [],
            inference_chain=inference_chain,
            verification_status=verification_status,
        )

    def add_evidence(self, evidence_id: str, evidence_type: str = "EvidenceRecord") -> None:
        """Add an evidence reference to this claim.

        Args:
            evidence_id: URN of the evidence record
            evidence_type: Type of the evidence record
        """
        ref = EvidenceRefLink(id=evidence_id, type=evidence_type)
        if ref not in self.evidence:
            self.evidence.append(ref)
            self.updated_at = datetime.utcnow()

    def verify(self, verified_by: str = "user") -> None:
        """Mark this claim as verified.

        Args:
            verified_by: How the claim was verified (user, system, inference)
        """
        self.verification_status = VerificationStatus.VERIFIED
        self.verified_at = datetime.utcnow()
        self.verified_by = verified_by
        self.updated_at = datetime.utcnow()

    def contradict(self, verified_by: str = "system") -> None:
        """Mark this claim as contradicted by new evidence.

        Args:
            verified_by: How the contradiction was determined
        """
        self.verification_status = VerificationStatus.CONTRADICTED
        self.verified_at = datetime.utcnow()
        self.verified_by = verified_by
        self.updated_at = datetime.utcnow()
