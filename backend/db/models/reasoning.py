"""Reasoning pattern and communication profile models."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import ARRAY, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User


class ReasoningPattern(Base, UUIDMixin, TimestampMixin):
    """
    Patterns in how user thinks and solves problems.

    Captures recurring reasoning patterns like argumentation style,
    problem-solving approaches, and risk assessment tendencies.
    """

    __tablename__ = "reasoning_patterns"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Pattern classification
    pattern_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'argumentation', 'problem_solving', 'risk_assessment'

    pattern_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        String(2000),
        nullable=False,
    )

    # Example instances of this pattern
    examples: Mapped[List[str]] = mapped_column(
        ARRAY(String),
        default=list,
        nullable=False,
    )

    # Exceptions or counter-examples to the pattern
    counter_examples: Mapped[List[str]] = mapped_column(
        ARRAY(String),
        default=list,
        nullable=False,
    )

    # Confidence in this pattern (0-1)
    confidence: Mapped[float] = mapped_column(
        Float,
        default=0.5,
        nullable=False,
    )

    # Where this pattern was learned from
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'observed', 'stated', 'inferred'

    # Whether user has confirmed this pattern
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    # Observation timeline
    first_observed: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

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
    user: Mapped["User"] = relationship("User", back_populates="reasoning_patterns")

    def __repr__(self) -> str:
        return f"<ReasoningPattern {self.pattern_type}: {self.pattern_name}>"


class CommunicationProfile(Base, UUIDMixin, TimestampMixin):
    """
    User's communication style and preferences.

    Captures how the user prefers to communicate, including formality,
    directness, detail level, and preferred channels.
    """

    __tablename__ = "communication_profiles"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,  # One profile per user
        index=True,
    )

    # Formality level
    formality_level: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'formal', 'casual', 'adaptive'

    # Directness preference
    directness: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'direct', 'diplomatic', 'balanced'

    # Detail preference
    detail_preference: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'high_detail', 'summary', 'context_dependent'

    # Tone characteristics (can have multiple)
    tone: Mapped[List[str]] = mapped_column(
        ARRAY(String),
        default=list,
        nullable=False,
    )  # 'warm', 'professional', 'analytical', etc.

    # Vocabulary complexity level
    vocabulary_level: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'simple', 'moderate', 'advanced', 'technical'

    # Preferred communication channels
    preferred_channels: Mapped[List[str]] = mapped_column(
        ARRAY(String),
        default=list,
        nullable=False,
    )  # 'email', 'chat', 'call', etc.

    # Response speed preference
    response_speed: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'quick', 'thoughtful', 'varies'

    # Confidence in this profile (0-1)
    confidence: Mapped[float] = mapped_column(
        Float,
        default=0.5,
        nullable=False,
    )

    # Whether user has confirmed this profile
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="communication_profile")

    def __repr__(self) -> str:
        return f"<CommunicationProfile user={self.user_id} formality={self.formality_level}>"
