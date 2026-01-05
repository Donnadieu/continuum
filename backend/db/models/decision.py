"""Decision memory layer models for tracking user decisions and patterns."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Float, Text, Integer
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User


class Decision(Base, UUIDMixin, TimestampMixin):
    """
    Records of user decisions with context and reasoning.

    Captures the full context around decisions including what was decided,
    alternatives considered, reasoning, and eventual outcomes.
    """

    __tablename__ = "decisions"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # When the decision was made
    decision_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Domain categorization
    domain: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # career, financial, personal, health, relationships

    # Brief description of the decision
    summary: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # Situation that led to the decision
    context: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # What was actually decided
    decision_made: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Alternative options that were considered
    alternatives_considered: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # Why this option was chosen
    reasoning: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # What happened as a result (populated later)
    outcome: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Evaluation of the outcome
    outcome_evaluation: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
    )  # positive, negative, neutral, mixed

    # Lessons learned from this decision
    lessons_learned: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # How significant was this decision
    significance: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )  # major, moderate, minor

    # Confidence in the decision record accuracy (0-1)
    confidence: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False,
    )

    # How this decision was recorded
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # user_input, extracted, inferred

    # Whether this decision has been verified by the user
    is_verified: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="decisions")

    def __repr__(self) -> str:
        return f"<Decision {self.domain}: {self.summary[:50]}>"


class DecisionPattern(Base, UUIDMixin, TimestampMixin):
    """
    Patterns identified across multiple decisions.

    Represents recurring themes, tendencies, or behaviors observed
    in a user's decision-making process.
    """

    __tablename__ = "decision_patterns"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Domain where this pattern applies
    domain: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # career, financial, personal, health, relationships

    # Name of the identified pattern
    pattern_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    # Detailed description of the pattern
    pattern_description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # IDs of decisions that support this pattern
    supporting_decision_ids: Mapped[List[UUID]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=False,
    )

    # Confidence in the pattern identification (0-1)
    confidence: Mapped[float] = mapped_column(
        Float,
        default=0.5,
        nullable=False,
    )

    # When this pattern was first observed
    first_observed: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # When this pattern was last observed
    last_observed: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # How many times this pattern has been observed
    occurrence_count: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="decision_patterns")

    def __repr__(self) -> str:
        return f"<DecisionPattern {self.domain}: {self.pattern_name}>"
