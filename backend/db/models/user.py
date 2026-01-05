"""User model."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from uuid import UUID

from sqlalchemy import String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from backend.db.models.data_source import DataSource
    from backend.db.models.entity import Entity
    from backend.db.models.conversation import Conversation
    from backend.db.models.semantic import SemanticKnowledge, KnowledgeDomain
    from backend.db.models.decision import Decision, DecisionPattern
    from backend.db.models.narrative import AutobiographicalNarrative
    from backend.db.models.reasoning import CommunicationProfile, ReasoningPattern
    from backend.db.models.preference import Preference, CoreValue


class User(Base, TimestampMixin):
    """
    User model - extends Supabase Auth.

    The id matches the Supabase auth.users(id) for seamless integration.
    """

    __tablename__ = "users"

    # ID comes from Supabase Auth
    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Onboarding tracking - NULL means not completed
    onboarding_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    # Relationships
    data_sources: Mapped[List["DataSource"]] = relationship(
        "DataSource",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    entities: Mapped[List["Entity"]] = relationship(
        "Entity",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    conversations: Mapped[List["Conversation"]] = relationship(
        "Conversation",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    decisions: Mapped[List["Decision"]] = relationship(
        "Decision",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    decision_patterns: Mapped[List["DecisionPattern"]] = relationship(
        "DecisionPattern",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    semantic_knowledge: Mapped[List["SemanticKnowledge"]] = relationship(
        "SemanticKnowledge",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    knowledge_domains: Mapped[List["KnowledgeDomain"]] = relationship(
        "KnowledgeDomain",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    narratives: Mapped[List["AutobiographicalNarrative"]] = relationship(
        "AutobiographicalNarrative",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    reasoning_patterns: Mapped[List["ReasoningPattern"]] = relationship(
        "ReasoningPattern",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    communication_profile: Mapped[Optional["CommunicationProfile"]] = relationship(
        "CommunicationProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    preferences: Mapped[List["Preference"]] = relationship(
        "Preference",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    core_values: Mapped[List["CoreValue"]] = relationship(
        "CoreValue",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<User {self.email}>"
