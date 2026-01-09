"""Reasoning pattern schemas for cognitive memory layer.

Defines schemas for capturing user's reasoning patterns and communication
profiles as part of the Cognitive Memory layer.
"""

from pydantic import ConfigDict, Field
from typing import Optional, List
from datetime import datetime
from backend.memory.schemas.base import CanonicalRecord, RefLink


class ReasoningPatternRecord(CanonicalRecord):
    """Patterns in how user thinks and solves problems.

    Captures recurring reasoning patterns observed across user's
    communications and decisions. Part of the Cognitive Memory layer.
    """
    type_name: str = Field(alias='@type', default='ReasoningPattern')
    pattern_type: str = Field(
        description="Type of reasoning pattern: argumentation, problem_solving, risk_assessment"
    )
    pattern_name: str = Field(description="Human-readable name for this pattern")
    description: str = Field(description="Description of the reasoning pattern")
    examples: List[str] = Field(
        default_factory=list,
        description="Example instances where this pattern was observed"
    )
    counter_examples: List[str] = Field(
        default_factory=list,
        description="Exceptions or cases where pattern was not followed"
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence in this pattern")
    source_type: str = Field(description="Source type where pattern was observed")
    is_verified: bool = Field(default=False, description="Whether user has verified this pattern")
    first_observed: datetime = Field(description="When this pattern was first observed")
    last_observed: datetime = Field(description="When this pattern was last observed")
    occurrence_count: int = Field(
        default=1,
        ge=1,
        description="Number of times this pattern has been observed"
    )
    claims: List[RefLink] = Field(
        default_factory=list,
        description="Claims derived from this reasoning pattern"
    )
    evidence: List[RefLink] = Field(
        default_factory=list,
        description="Evidence supporting this reasoning pattern"
    )

    model_config = ConfigDict(populate_by_name=True)


class CommunicationProfileRecord(CanonicalRecord):
    """User's communication style and preferences.

    Captures overall communication characteristics observed across
    user's interactions. Part of the Cognitive Memory layer.
    """
    type_name: str = Field(alias='@type', default='CommunicationProfile')
    formality_level: str = Field(
        description="Communication formality: formal, casual, adaptive"
    )
    directness: str = Field(
        description="Communication directness: direct, diplomatic, balanced"
    )
    detail_preference: str = Field(
        description="Detail preference: high_detail, summary, context_dependent"
    )
    tone: List[str] = Field(
        default_factory=list,
        description="Communication tones: warm, professional, analytical, etc."
    )
    vocabulary_level: str = Field(
        description="Vocabulary complexity: simple, moderate, advanced, technical"
    )
    preferred_channels: List[str] = Field(
        default_factory=list,
        description="Preferred communication channels: email, chat, call, etc."
    )
    response_speed: str = Field(
        description="Response speed preference: quick, thoughtful, varies"
    )
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence in this profile")
    is_verified: bool = Field(default=False, description="Whether user has verified this profile")
    claims: List[RefLink] = Field(
        default_factory=list,
        description="Claims derived from this communication profile"
    )
    evidence: List[RefLink] = Field(
        default_factory=list,
        description="Evidence supporting this communication profile"
    )

    model_config = ConfigDict(populate_by_name=True)
