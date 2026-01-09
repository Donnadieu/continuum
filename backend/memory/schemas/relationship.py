"""Relationship record schema for connections between users and people.

RelationshipRecord represents the relationship between the user and a person
in their network. It captures relationship type, emotional context, trust,
and interaction history.
"""

from pydantic import Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

from backend.memory.schemas.base import CanonicalRecord, RefLink, create_urn


class RelationshipType(str, Enum):
    """Primary type of relationship."""
    FAMILY = "family"
    FRIEND = "friend"
    COLLEAGUE = "colleague"
    PROFESSIONAL = "professional"
    ACQUAINTANCE = "acquaintance"
    OTHER = "other"


class RelationshipSubtype(str, Enum):
    """More specific relationship subtype."""
    # Family subtypes
    SPOUSE = "spouse"
    PARENT = "parent"
    CHILD = "child"
    SIBLING = "sibling"
    EXTENDED_FAMILY = "extended_family"
    # Professional subtypes
    MANAGER = "manager"
    DIRECT_REPORT = "direct_report"
    PEER = "peer"
    MENTOR = "mentor"
    MENTEE = "mentee"
    CLIENT = "client"
    VENDOR = "vendor"
    # Social subtypes
    CLOSE_FRIEND = "close_friend"
    CASUAL_FRIEND = "casual_friend"
    NEIGHBOR = "neighbor"
    # Other
    UNSPECIFIED = "unspecified"


class TrustLevel(str, Enum):
    """Trust level in the relationship."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class EmotionalValence(str, Enum):
    """Emotional quality of the relationship."""
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    MIXED = "mixed"


class RelationshipRecord(CanonicalRecord):
    """Relationship record for connections between user and people.

    Represents the relationship between the user and a person in their
    network. Captures relationship type, trust level, emotional context,
    and interaction history.

    Attributes:
        person_ref: Reference to the Person this relationship is with
        relationship_type: Primary category (family, friend, colleague)
        relationship_subtype: More specific type (spouse, mentor, peer)
        trust_level: Level of trust (high, medium, low)
        emotional_valence: Emotional quality (positive, negative, mixed)
        how_met: Description of how the relationship started
        first_interaction_date: When the relationship began
        last_interaction_date: Most recent interaction
        interaction_count: Number of recorded interactions
        interaction_frequency: Typical frequency (daily, weekly, monthly)
        relationship_strength: Computed strength score (0.0-1.0)
        confidence: Confidence in relationship classification
        is_verified: Whether user has confirmed this relationship
        notes: Additional notes about the relationship
        evidence_refs: References to supporting evidence
    """

    type_name: str = Field(
        alias='@type',
        default='RelationshipRecord',
        description="Record type for JSON-LD"
    )

    # Person reference
    person_ref: RefLink = Field(
        description="Reference to the Person this relationship is with"
    )

    # Relationship classification
    relationship_type: RelationshipType = Field(
        default=RelationshipType.OTHER,
        description="Primary category of relationship"
    )
    relationship_subtype: RelationshipSubtype = Field(
        default=RelationshipSubtype.UNSPECIFIED,
        description="More specific relationship type"
    )

    # Trust and emotional context
    trust_level: TrustLevel = Field(
        default=TrustLevel.UNKNOWN,
        description="Level of trust in this relationship"
    )
    emotional_valence: EmotionalValence = Field(
        default=EmotionalValence.NEUTRAL,
        description="Emotional quality of the relationship"
    )

    # Origin
    how_met: Optional[str] = Field(
        default=None,
        description="Description of how the relationship started"
    )

    # Temporal tracking
    first_interaction_date: Optional[datetime] = Field(
        default=None,
        description="When the relationship began"
    )
    last_interaction_date: Optional[datetime] = Field(
        default=None,
        description="Most recent interaction"
    )
    interaction_count: int = Field(
        default=1,
        ge=0,
        description="Number of recorded interactions"
    )
    interaction_frequency: Optional[str] = Field(
        default=None,
        description="Typical frequency: daily, weekly, monthly, yearly, rarely"
    )

    # Computed metrics
    relationship_strength: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Computed relationship strength score"
    )

    # Confidence and verification
    confidence: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Confidence in relationship classification"
    )
    is_verified: bool = Field(
        default=False,
        description="Whether user has confirmed this relationship"
    )

    # Additional context
    notes: Optional[str] = Field(
        default=None,
        description="Additional notes about the relationship"
    )

    # References
    evidence_refs: List[RefLink] = Field(
        default_factory=list,
        description="References to supporting evidence"
    )

    @classmethod
    def create(
        cls,
        user_id: str,
        person_id: str,
        relationship_type: RelationshipType = RelationshipType.OTHER,
        relationship_subtype: RelationshipSubtype = RelationshipSubtype.UNSPECIFIED,
        trust_level: TrustLevel = TrustLevel.UNKNOWN,
        emotional_valence: EmotionalValence = EmotionalValence.NEUTRAL,
        how_met: Optional[str] = None,
        confidence: float = 0.5,
    ) -> "RelationshipRecord":
        """Factory method to create a RelationshipRecord with auto-generated URN.

        Args:
            user_id: Owner user ID for data isolation
            person_id: URN of the Person this relationship is with
            relationship_type: Primary category of relationship
            relationship_subtype: More specific type
            trust_level: Level of trust
            emotional_valence: Emotional quality
            how_met: How the relationship started
            confidence: Confidence in classification (0.0-1.0)

        Returns:
            A new RelationshipRecord instance with generated URN
        """
        urn = create_urn("relationship", user_id)
        now = datetime.utcnow()

        return cls(
            id=urn,
            user_id=user_id,
            person_ref=RefLink(id=person_id),
            relationship_type=relationship_type,
            relationship_subtype=relationship_subtype,
            trust_level=trust_level,
            emotional_valence=emotional_valence,
            how_met=how_met,
            confidence=confidence,
            first_interaction_date=now,
            last_interaction_date=now,
        )

    def update_interaction(self) -> None:
        """Record a new interaction in this relationship."""
        self.interaction_count += 1
        self.last_interaction_date = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        # Recalculate relationship strength based on interaction count
        self._recalculate_strength()

    def _recalculate_strength(self) -> None:
        """Recalculate relationship strength based on various factors."""
        # Base score from interaction count (logarithmic scaling)
        import math
        interaction_score = min(0.4, math.log1p(self.interaction_count) / 10)

        # Trust contribution
        trust_scores = {
            TrustLevel.HIGH: 0.3,
            TrustLevel.MEDIUM: 0.2,
            TrustLevel.LOW: 0.05,
            TrustLevel.UNKNOWN: 0.1,
        }
        trust_score = trust_scores.get(self.trust_level, 0.1)

        # Verification bonus
        verification_bonus = 0.1 if self.is_verified else 0.0

        # Recency factor (would need more complex calculation with actual dates)
        recency_score = 0.2  # Default

        self.relationship_strength = min(1.0, interaction_score + trust_score + verification_bonus + recency_score)

    def add_evidence(self, evidence_id: str) -> None:
        """Add an evidence reference.

        Args:
            evidence_id: URN of the evidence record
        """
        ref = RefLink(id=evidence_id)
        if ref not in self.evidence_refs:
            self.evidence_refs.append(ref)
            self.updated_at = datetime.utcnow()

    def set_trust_level(self, trust_level: TrustLevel) -> None:
        """Update the trust level and recalculate strength.

        Args:
            trust_level: New trust level
        """
        self.trust_level = trust_level
        self.updated_at = datetime.utcnow()
        self._recalculate_strength()

    def verify(self) -> None:
        """Mark this relationship as verified by the user."""
        self.is_verified = True
        self.confidence = max(self.confidence, 0.8)  # Boost confidence
        self.updated_at = datetime.utcnow()
        self._recalculate_strength()
