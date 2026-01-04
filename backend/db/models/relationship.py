"""Relationship model for connections between entities."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, Float, DateTime, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User
    from backend.db.models.entity import Entity


class Relationship(Base, UUIDMixin, TimestampMixin):
    """
    A relationship between two entities.

    Relationships are either extracted directly from data (e.g., email signatures)
    or inferred from patterns (e.g., frequent email exchange).
    """

    __tablename__ = "relationships"
    __table_args__ = (
        UniqueConstraint(
            "from_entity_id", "to_entity_id", "relationship_type",
            name="uq_relationship",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # The two entities in the relationship
    from_entity_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("entities.id", ondelete="CASCADE"),
        nullable=False,
    )
    to_entity_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("entities.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Relationship type
    relationship_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'works_with', 'family', 'friend', 'reports_to', 'manages', 'knows'

    # Relationship strength (0-1) based on interaction frequency
    strength: Mapped[float] = mapped_column(
        Float,
        default=0.5,
        nullable=False,
    )

    # How confident are we in this relationship?
    confidence_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    # Was this inferred or directly stated?
    is_inferred: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    inference_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )  # If inferred, why?

    # Temporal validity
    valid_from: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    valid_until: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    from_entity: Mapped["Entity"] = relationship(
        "Entity",
        foreign_keys=[from_entity_id],
        back_populates="relationships_from",
    )
    to_entity: Mapped["Entity"] = relationship(
        "Entity",
        foreign_keys=[to_entity_id],
        back_populates="relationships_to",
    )

    def __repr__(self) -> str:
        return f"<Relationship {self.from_entity_id} --{self.relationship_type}--> {self.to_entity_id}>"
