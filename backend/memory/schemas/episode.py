"""Episode record schema for events and experiences.

Episodes represent discrete events, meetings, experiences, and milestones
that are extracted from calendar events, emails, and other sources.
They form the temporal backbone of the user's autobiographical memory.
"""

from pydantic import Field
from typing import Optional, List, Literal
from datetime import datetime
from enum import Enum

from backend.memory.schemas.base import CanonicalRecord, RefLink, create_urn


class EventType(str, Enum):
    """Type of event/episode."""
    MEETING = "meeting"
    CONVERSATION = "conversation"
    MILESTONE = "milestone"
    EXPERIENCE = "experience"
    TASK = "task"
    TRAVEL = "travel"
    OTHER = "other"


class LocationType(str, Enum):
    """Type of location for the event."""
    PHYSICAL = "physical"
    VIRTUAL = "virtual"
    UNKNOWN = "unknown"


class Significance(str, Enum):
    """Significance level of the event."""
    MAJOR = "major"
    MODERATE = "moderate"
    MINOR = "minor"


class EmotionalValence(str, Enum):
    """Emotional valence of the event."""
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    MIXED = "mixed"


class EpisodeRecord(CanonicalRecord):
    """Episode record for events and experiences.

    Represents a discrete event, meeting, or experience in the user's life.
    Episodes link to participants (Person entities) and are referenced by
    narrative chapters as key events.

    Attributes:
        event_type: Category of event (meeting, conversation, milestone, etc.)
        summary: Brief description of what happened
        occurred_at: When the event happened
        ended_at: When the event ended (for duration events)
        location: Where the event took place
        location_type: Whether location is physical, virtual, or unknown
        participants: List of references to Person entities who participated
        significance: Importance level (major, moderate, minor)
        significance_score: Numeric score 0.0-1.0 derived from significance
        emotional_valence: Emotional tone (positive, negative, neutral, mixed)
        confidence: Confidence in the extraction accuracy (0.0-1.0)
        source_type: Type of source this was extracted from (calendar, email)
        source_id: ID of the source record (calendar event ID, email ID)
        evidence_refs: References to evidence records that support this episode
        tags: Optional tags for categorization
        notes: Additional notes or context
    """

    type_name: str = Field(
        alias='@type',
        default='EpisodeRecord',
        description="Record type for JSON-LD"
    )

    # Event classification
    event_type: EventType = Field(
        default=EventType.OTHER,
        description="Category of event (meeting, conversation, milestone, experience)"
    )

    # Event content
    summary: str = Field(
        description="Brief description of what happened"
    )

    # Temporal context
    occurred_at: Optional[datetime] = Field(
        default=None,
        description="When the event happened"
    )
    ended_at: Optional[datetime] = Field(
        default=None,
        description="When the event ended (for duration events)"
    )

    # Location context
    location: Optional[str] = Field(
        default=None,
        description="Where the event took place"
    )
    location_type: LocationType = Field(
        default=LocationType.UNKNOWN,
        description="Whether location is physical, virtual, or unknown"
    )

    # Participants
    participants: List[RefLink] = Field(
        default_factory=list,
        description="List of references to Person entities who participated"
    )
    participant_names: List[str] = Field(
        default_factory=list,
        description="Names of participants (before Person entity linking)"
    )

    # Significance and emotional context
    significance: Significance = Field(
        default=Significance.MINOR,
        description="Importance level of the event"
    )
    significance_score: float = Field(
        default=0.2,
        ge=0.0,
        le=1.0,
        description="Numeric significance score (0.0-1.0)"
    )
    emotional_valence: EmotionalValence = Field(
        default=EmotionalValence.NEUTRAL,
        description="Emotional tone of the event"
    )

    # Confidence in extraction
    confidence: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Confidence in the extraction accuracy"
    )

    # Provenance
    source_type: str = Field(
        default="unknown",
        description="Type of source this was extracted from (calendar, email)"
    )
    source_id: Optional[str] = Field(
        default=None,
        description="ID of the source record (calendar event ID, email ID)"
    )
    evidence_refs: List[RefLink] = Field(
        default_factory=list,
        description="References to evidence records that support this episode"
    )

    # Optional metadata
    tags: List[str] = Field(
        default_factory=list,
        description="Optional tags for categorization"
    )
    notes: Optional[str] = Field(
        default=None,
        description="Additional notes or context"
    )

    @classmethod
    def create(
        cls,
        user_id: str,
        summary: str,
        event_type: EventType = EventType.OTHER,
        occurred_at: Optional[datetime] = None,
        ended_at: Optional[datetime] = None,
        location: Optional[str] = None,
        location_type: LocationType = LocationType.UNKNOWN,
        participant_names: Optional[List[str]] = None,
        significance: Significance = Significance.MINOR,
        emotional_valence: EmotionalValence = EmotionalValence.NEUTRAL,
        confidence: float = 0.5,
        source_type: str = "unknown",
        source_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        notes: Optional[str] = None,
    ) -> "EpisodeRecord":
        """Factory method to create an EpisodeRecord with auto-generated URN.

        Args:
            user_id: Owner user ID for data isolation
            summary: Brief description of what happened
            event_type: Category of event
            occurred_at: When the event happened
            ended_at: When the event ended
            location: Where the event took place
            location_type: Whether location is physical or virtual
            participant_names: Names of participants
            significance: Importance level
            emotional_valence: Emotional tone
            confidence: Confidence in extraction accuracy
            source_type: Type of source (calendar, email)
            source_id: ID of the source record
            tags: Optional tags
            notes: Additional notes

        Returns:
            A new EpisodeRecord instance with generated URN
        """
        urn = create_urn("episode", user_id)

        # Convert significance to score
        significance_score = {
            Significance.MAJOR: 0.9,
            Significance.MODERATE: 0.5,
            Significance.MINOR: 0.2,
        }.get(significance, 0.2)

        return cls(
            id=urn,
            user_id=user_id,
            summary=summary,
            event_type=event_type,
            occurred_at=occurred_at,
            ended_at=ended_at,
            location=location,
            location_type=location_type,
            participant_names=participant_names or [],
            significance=significance,
            significance_score=significance_score,
            emotional_valence=emotional_valence,
            confidence=confidence,
            source_type=source_type,
            source_id=source_id,
            tags=tags or [],
            notes=notes,
        )

    def add_participant(self, person_id: str, role: Optional[str] = None) -> None:
        """Add a participant reference to this episode.

        Args:
            person_id: URN of the Person entity
            role: Optional role of the participant in this episode
        """
        ref = RefLink(id=person_id, role=role)
        if ref not in self.participants:
            self.participants.append(ref)
            self.updated_at = datetime.utcnow()

    def add_evidence(self, evidence_id: str) -> None:
        """Add an evidence reference to this episode.

        Args:
            evidence_id: URN of the evidence record
        """
        ref = RefLink(id=evidence_id)
        if ref not in self.evidence_refs:
            self.evidence_refs.append(ref)
            self.updated_at = datetime.utcnow()
