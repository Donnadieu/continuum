"""Event model for calendar events, meetings, milestones."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import ForeignKey, String, DateTime, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.raw_artifact import RawArtifact


class Event(Base, UUIDMixin, TimestampMixin):
    """
    An event: meeting, milestone, or significant occurrence.

    Events are extracted from calendar data and email threads.
    """

    __tablename__ = "events"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Event type
    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'meeting', 'email_thread', 'milestone', 'call'

    # Event details
    title: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Timing
    start_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    end_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Location (physical or virtual)
    location: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    # Participants (references to entity IDs)
    participant_entity_ids: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # Link to source artifact
    source_artifact_id: Mapped[Optional[UUID]] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("raw_artifacts.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Additional attributes
    attributes: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # Relationships
    source_artifact: Mapped[Optional["RawArtifact"]] = relationship("RawArtifact")

    def __repr__(self) -> str:
        return f"<Event {self.event_type}: {self.title or 'Untitled'}>"
