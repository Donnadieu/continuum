"""Confidence scoring logic for Continuum.

This module provides confidence scoring for various types of claims
and evidence combinations.
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional


class ConfidenceLevel(str, Enum):
    """Human-readable confidence levels."""

    VERY_HIGH = "very_high"  # 0.9-1.0: Direct quote, explicit statement
    HIGH = "high"  # 0.7-0.9: Strong evidence, multiple sources
    MEDIUM = "medium"  # 0.5-0.7: Reasonable inference, single source
    LOW = "low"  # 0.3-0.5: Weak evidence, pattern-based
    VERY_LOW = "very_low"  # 0.0-0.3: Speculation, minimal evidence


@dataclass
class ConfidenceScore:
    """A confidence score with explanation."""

    score: float
    level: ConfidenceLevel
    factors: List[str]
    explanation: str

    @classmethod
    def from_score(cls, score: float, factors: Optional[List[str]] = None) -> "ConfidenceScore":
        """Create a ConfidenceScore from a numeric score."""
        if score >= 0.9:
            level = ConfidenceLevel.VERY_HIGH
            explanation = "Very high confidence based on direct evidence"
        elif score >= 0.7:
            level = ConfidenceLevel.HIGH
            explanation = "High confidence with strong supporting evidence"
        elif score >= 0.5:
            level = ConfidenceLevel.MEDIUM
            explanation = "Moderate confidence, some supporting evidence"
        elif score >= 0.3:
            level = ConfidenceLevel.LOW
            explanation = "Low confidence, limited evidence"
        else:
            level = ConfidenceLevel.VERY_LOW
            explanation = "Very low confidence, insufficient evidence"

        return cls(
            score=score,
            level=level,
            factors=factors or [],
            explanation=explanation,
        )


# Source-based confidence scores
SOURCE_CONFIDENCE = {
    "email_body": 0.8,  # Direct content from emails
    "email_signature": 0.95,  # Structured data from signatures
    "calendar_event": 0.9,  # Calendar event details
    "calendar_attendee": 0.85,  # Attendee information
    "contact_info": 0.95,  # Direct from contacts
    "llm_extracted": 0.7,  # LLM extracted from unstructured text
    "pattern_inference": 0.5,  # Based on patterns
    "fuzzy_match": 0.4,  # Fuzzy string matching
    "user_correction": 0.98,  # User-provided correction
}


# Relationship type confidence adjustments
RELATIONSHIP_CONFIDENCE = {
    "works_with": {
        "email_frequent": 0.8,  # Frequent email exchange
        "email_occasional": 0.5,  # Occasional emails
        "same_meeting": 0.6,  # Both in same meeting
        "email_signature": 0.9,  # Same company in signatures
    },
    "reports_to": {
        "email_pattern": 0.6,  # Reporting-style emails
        "calendar_1on1": 0.7,  # Regular 1:1 meetings
        "signature_title": 0.8,  # Manager title in signature
    },
    "knows": {
        "any_contact": 0.9,  # Any form of contact
        "meeting_once": 0.7,  # Met once
        "email_once": 0.6,  # One email exchange
    },
}


def calculate_entity_confidence(
    source_type: str,
    evidence_count: int,
    time_span_days: Optional[int] = None,
) -> ConfidenceScore:
    """
    Calculate confidence score for an entity claim.

    Factors:
    - Source type (how reliable is the source?)
    - Evidence count (more evidence = higher confidence)
    - Time span (recent evidence is more valuable)
    """
    base_score = SOURCE_CONFIDENCE.get(source_type, 0.5)
    factors = [f"Source type: {source_type} (base: {base_score})"]

    # Boost for multiple evidence items
    if evidence_count > 1:
        evidence_boost = min(0.1 * (evidence_count - 1), 0.2)
        base_score = min(1.0, base_score + evidence_boost)
        factors.append(f"Multiple sources: +{evidence_boost:.2f}")

    # Reduce for old evidence
    if time_span_days and time_span_days > 365:
        age_penalty = min(0.2, (time_span_days - 365) / 3650)
        base_score = max(0.1, base_score - age_penalty)
        factors.append(f"Evidence age: -{age_penalty:.2f}")

    return ConfidenceScore.from_score(base_score, factors)


def calculate_relationship_confidence(
    relationship_type: str,
    evidence_type: str,
    interaction_count: int,
    last_interaction_days: Optional[int] = None,
) -> ConfidenceScore:
    """
    Calculate confidence score for a relationship claim.

    Factors:
    - Relationship type
    - Evidence type supporting the relationship
    - Frequency of interaction
    - Recency of interaction
    """
    # Get base confidence for this relationship/evidence combination
    relationship_scores = RELATIONSHIP_CONFIDENCE.get(relationship_type, {})
    base_score = relationship_scores.get(evidence_type, 0.5)
    factors = [f"Relationship: {relationship_type}/{evidence_type} (base: {base_score})"]

    # Boost for frequent interaction
    if interaction_count > 10:
        interaction_boost = min(0.2, 0.02 * (interaction_count - 10))
        base_score = min(1.0, base_score + interaction_boost)
        factors.append(f"Interaction frequency: +{interaction_boost:.2f}")

    # Reduce for stale relationships
    if last_interaction_days and last_interaction_days > 180:
        recency_penalty = min(0.3, (last_interaction_days - 180) / 600)
        base_score = max(0.1, base_score - recency_penalty)
        factors.append(f"Recency: -{recency_penalty:.2f}")

    return ConfidenceScore.from_score(base_score, factors)


def combine_confidence_scores(scores: List[float], method: str = "max") -> float:
    """
    Combine multiple confidence scores.

    Methods:
    - max: Take the highest score (for claims supported by any strong evidence)
    - avg: Average all scores (for overall confidence)
    - min: Take the lowest score (for chains where all links must be strong)
    - weighted: Weighted average favoring higher scores
    """
    if not scores:
        return 0.0

    if method == "max":
        return max(scores)
    elif method == "min":
        return min(scores)
    elif method == "avg":
        return sum(scores) / len(scores)
    elif method == "weighted":
        # Weight higher scores more heavily
        weights = [s ** 2 for s in scores]
        total_weight = sum(weights)
        if total_weight == 0:
            return 0.0
        return sum(s * w for s, w in zip(scores, weights)) / total_weight
    else:
        return sum(scores) / len(scores)
