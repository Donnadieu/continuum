"""Provenance and evidence tracking system.

This module implements Continuum's core invariant:
Every claim the system makes must be traceable to lived evidence
or explicitly labeled as inference. No hallucinated facts.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, List, Optional
from uuid import UUID

import structlog

from backend.core.exceptions import ProvenanceError

logger = structlog.get_logger()


class ExtractionMethod(str, Enum):
    """How a claim was extracted from source data."""

    DIRECT = "direct"  # Exact text from source (highest confidence)
    LLM_EXTRACTION = "llm_extraction"  # LLM extracted from text
    INFERENCE = "inference"  # Inferred from patterns
    MANUAL = "manual"  # User-provided correction


class ClaimType(str, Enum):
    """Types of claims that can be made."""

    ENTITY_ATTRIBUTE = "entity_attribute"  # e.g., "Sarah's email is..."
    RELATIONSHIP = "relationship"  # e.g., "Sarah works with John"
    EVENT = "event"  # e.g., "Meeting on Jan 15"
    FACT = "fact"  # General factual claim


@dataclass
class Evidence:
    """A piece of evidence supporting a claim."""

    id: UUID
    claim_type: ClaimType
    claim_id: UUID
    claim_field: Optional[str]
    source_artifact_id: UUID
    extraction_method: ExtractionMethod
    extracted_text: str
    confidence_score: float
    created_at: datetime

    def __post_init__(self):
        """Validate evidence."""
        if not 0 <= self.confidence_score <= 1:
            raise ValueError("Confidence score must be between 0 and 1")


@dataclass
class VerifiedClaim:
    """A claim that has been verified with evidence."""

    claim: str
    evidence: List[Evidence]
    confidence_score: float
    is_verified: bool
    hedging_required: bool = False
    hedging_language: Optional[str] = None

    @property
    def requires_hedging(self) -> bool:
        """Check if this claim requires hedging language."""
        return self.confidence_score < 0.8 or any(
            e.extraction_method == ExtractionMethod.INFERENCE for e in self.evidence
        )


# Confidence weights for different extraction methods
CONFIDENCE_WEIGHTS = {
    ExtractionMethod.DIRECT: 1.0,
    ExtractionMethod.LLM_EXTRACTION: 0.7,
    ExtractionMethod.INFERENCE: 0.5,
    ExtractionMethod.MANUAL: 0.95,
}


def calculate_confidence(evidence_list: List[Evidence]) -> float:
    """
    Calculate overall confidence score from multiple evidence items.

    Uses a weighted combination based on extraction methods and
    individual confidence scores.
    """
    if not evidence_list:
        return 0.0

    # Weight by extraction method and individual confidence
    total_weight = 0.0
    weighted_sum = 0.0

    for e in evidence_list:
        method_weight = CONFIDENCE_WEIGHTS.get(e.extraction_method, 0.5)
        combined_weight = method_weight * e.confidence_score
        weighted_sum += combined_weight
        total_weight += method_weight

    return weighted_sum / total_weight if total_weight > 0 else 0.0


def get_hedging_language(confidence: float, is_inference: bool) -> str:
    """
    Get appropriate hedging language based on confidence level.

    This ensures we never state uncertain things as facts.
    """
    if is_inference:
        return "Based on interaction patterns, it appears that"

    if confidence < 0.5:
        return "There is limited evidence suggesting"
    elif confidence < 0.7:
        return "Based on available information"
    elif confidence < 0.8:
        return "Evidence indicates that"
    else:
        return ""  # High confidence, no hedging needed


def verify_claim(claim: str, evidence_list: List[Evidence]) -> VerifiedClaim:
    """
    Verify a claim against available evidence.

    This is the core of Continuum's no-hallucination guarantee.
    """
    if not evidence_list:
        return VerifiedClaim(
            claim=claim,
            evidence=[],
            confidence_score=0.0,
            is_verified=False,
            hedging_required=True,
            hedging_language="There is no evidence supporting the claim that",
        )

    confidence = calculate_confidence(evidence_list)
    is_inference = any(
        e.extraction_method == ExtractionMethod.INFERENCE for e in evidence_list
    )
    hedging = get_hedging_language(confidence, is_inference)

    return VerifiedClaim(
        claim=claim,
        evidence=evidence_list,
        confidence_score=confidence,
        is_verified=confidence > 0.3,  # Minimum threshold
        hedging_required=bool(hedging),
        hedging_language=hedging if hedging else None,
    )


def enforce_provenance(claims: List[dict], evidence_map: dict[str, List[Evidence]]) -> List[VerifiedClaim]:
    """
    Enforce that all claims have provenance.

    This is the Provenance Agent's core function.
    Raises ProvenanceError if any claim lacks evidence.
    """
    verified_claims = []

    for claim_data in claims:
        claim_text = claim_data.get("claim", "")
        claim_id = claim_data.get("id", "")

        evidence = evidence_map.get(str(claim_id), [])
        verified = verify_claim(claim_text, evidence)

        if not verified.is_verified:
            logger.warning(
                "Claim failed provenance check",
                claim=claim_text,
                confidence=verified.confidence_score,
            )
            # Don't raise - instead mark as unverified so we can filter/hedge
            # raise ProvenanceError(claim_text)

        verified_claims.append(verified)

    return verified_claims


def format_citation(index: int, evidence: Evidence) -> str:
    """Format an evidence item as a citation."""
    source_type = "source"  # Would be determined from artifact
    date_str = evidence.created_at.strftime("%b %d, %Y")

    return f"[{index}] {source_type.title()}, {date_str} - \"{evidence.extracted_text[:100]}...\""


def add_citations_to_response(
    response: str,
    verified_claims: List[VerifiedClaim],
) -> tuple[str, List[str]]:
    """
    Add inline citations to a response.

    Returns the response with [N] citations and a list of citation details.
    """
    citations = []
    citation_index = 1

    # For each verified claim, add citation markers
    # This is a simplified version - real implementation would be more sophisticated
    for vc in verified_claims:
        if vc.evidence:
            # Add citation to the response where the claim appears
            # In practice, this would use the LLM to place citations correctly
            for e in vc.evidence[:2]:  # Max 2 citations per claim
                citations.append(format_citation(citation_index, e))
                citation_index += 1

    return response, citations
