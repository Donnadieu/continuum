"""User prompt model for progressive capture system."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin


class UserPrompt(Base, UUIDMixin, TimestampMixin):
    """Model for user prompts in the progressive capture system.

    Stores prompts that ask users to clarify or confirm information
    about entities in their knowledge graph.
    """

    __tablename__ = "user_prompts"

    # User reference
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Prompt content
    prompt_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Type: relationship, preference, significance, disambiguation, confirmation",
    )
    question: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="The question to display to the user",
    )
    context: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Additional context for the question",
    )

    # Entity reference
    entity_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="URN reference to the entity",
    )
    entity_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Type: person, organization, place, episode, event",
    )
    entity_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Display name for the entity",
    )

    # Answer options
    options: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Array of {value, label} answer options",
    )
    allow_custom: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether to allow custom free-form answers",
    )

    # Status tracking
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        nullable=False,
        index=True,
        comment="Status: pending, answered, skipped, dismissed, expired",
    )
    answer: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Selected answer value",
    )
    custom_input: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Custom input if user chose 'other'",
    )
    answered_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the prompt was answered",
    )

    # Priority and scheduling
    priority: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Display priority - higher values shown first",
    )
    show_after: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="For skipped prompts, when to show again",
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Auto-expire after this time",
    )

    # Relationship to user
    user = relationship("User", back_populates="prompts")

    def __repr__(self) -> str:
        return f"<UserPrompt(id={self.id}, type={self.prompt_type}, status={self.status})>"
