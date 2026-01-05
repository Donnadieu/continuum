"""Preference memory layer models for user preferences and core values."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from uuid import UUID

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, DateTime
from sqlalchemy.dialects.postgresql import ARRAY, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User


class Preference(Base, UUIDMixin, TimestampMixin):
    """
    User preferences - likes, dislikes, habits.

    Captures what users prefer, avoid, or do habitually across various
    life domains. Preferences can be stated directly, inferred from behavior,
    or observed from patterns.
    """

    __tablename__ = "preferences"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Preference classification
    preference_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'like', 'dislike', 'value', 'habit', 'aversion'

    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )  # 'food', 'communication', 'work', 'leisure', 'relationships'

    # What the preference is about
    subject: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # Detailed description
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Strength of preference
    strength: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="moderate",
    )  # 'strong', 'moderate', 'mild'

    # Confidence in this preference (0.0-1.0)
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.5,
    )

    # How this preference was determined
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="inferred",
    )  # 'stated', 'inferred', 'observed'

    # Whether user has confirmed this preference
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    # Access tracking for memory decay/reinforcement
    last_accessed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    access_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="preferences")

    def __repr__(self) -> str:
        return f"<Preference {self.preference_type}: {self.subject}>"


class CoreValue(Base, UUIDMixin, TimestampMixin):
    """
    User's core values and priorities.

    Represents fundamental values that guide user's decisions and behaviors.
    These are higher-level than preferences and inform long-term patterns.
    """

    __tablename__ = "core_values"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # The value name (e.g., 'honesty', 'family', 'achievement', 'creativity')
    value_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # Detailed description of what this value means to the user
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Priority rank (1 = highest priority)
    priority_rank: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Confidence in this value assessment (0.0-1.0)
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.5,
    )

    # How this value was determined
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="inferred",
    )  # 'stated', 'inferred', 'observed'

    # Whether user has confirmed this value
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    # Links to evidence supporting this value (EvidenceLink IDs)
    supporting_evidence_ids: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="core_values")

    def __repr__(self) -> str:
        return f"<CoreValue {self.value_name} (rank {self.priority_rank})>"
