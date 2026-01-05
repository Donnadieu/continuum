"""Autobiographical Narrative models for identity synthesis."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Float, Integer, Boolean, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User


class AutobiographicalNarrative(Base, UUIDMixin, TimestampMixin):
    """
    Synthesized identity narrative from all memory layers.

    Represents a point-in-time snapshot of the user's identity,
    synthesized from episodic memories, semantic knowledge, and
    emotional patterns. Each update creates a new version.
    """

    __tablename__ = "autobiographical_narratives"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Versioning - increments with each update
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    # Core identity synthesis - "Who am I?"
    identity_summary: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Major life periods as structured data
    life_chapters: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # Important people and their roles
    key_relationships: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # Derived from CoreValue model - snapshot at generation time
    core_values_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # Formative events that shaped identity
    defining_experiences: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # Current state fields
    current_focus: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    aspirations: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    challenges: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Version management
    is_current: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True,
    )

    # Generation metadata
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Data cutoff - narrative includes data up to this point
    source_data_cutoff: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Overall confidence in the narrative synthesis
    confidence: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="narratives")
    chapters: Mapped[List["NarrativeChapter"]] = relationship(
        "NarrativeChapter",
        back_populates="narrative",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<AutobiographicalNarrative v{self.version} (current={self.is_current})>"


class NarrativeChapter(Base, UUIDMixin, TimestampMixin):
    """
    Individual life chapter within a narrative.

    Represents a distinct period in the user's life with its own
    themes, key events, and lessons. Chapters are ordered and
    can overlap in time.
    """

    __tablename__ = "narrative_chapters"

    narrative_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("autobiographical_narratives.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Note: user_id is accessed via self.narrative.user_id to avoid redundancy

    # Chapter identification
    chapter_name: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # Human-readable time period (e.g., "2020-2023", "College Years")
    time_period: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    # Precise date boundaries
    start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Nullable for current/ongoing chapters
    end_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Chapter content
    summary: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # References to Event model IDs
    key_event_ids: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # References to Entity (person) IDs
    key_person_ids: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # Recurring themes in this chapter
    themes: Mapped[Optional[List[str]]] = mapped_column(
        ARRAY(String(200)),
        nullable=True,
    )

    # What was learned during this period
    lessons: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Ordering within the narrative
    order_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Relationships
    narrative: Mapped["AutobiographicalNarrative"] = relationship(
        "AutobiographicalNarrative",
        back_populates="chapters",
    )
    # Note: Access user via self.narrative.user to avoid redundant relationship

    def __repr__(self) -> str:
        return f"<NarrativeChapter '{self.chapter_name}' ({self.time_period})>"
