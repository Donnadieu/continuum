"""Semantic memory layer models for knowledge and domains."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, Boolean
from sqlalchemy.dialects.postgresql import ARRAY, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User


class SemanticKnowledge(Base, UUIDMixin, TimestampMixin):
    """
    Facts and knowledge the user possesses.

    Represents explicit knowledge statements that have been learned,
    inferred, stated, or extracted from various sources. Knowledge
    is organized by domain and topic for efficient retrieval.
    """

    __tablename__ = "semantic_knowledge"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Knowledge categorization
    domain: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )  # technology, finance, cooking, music, etc.

    topic: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        index=True,
    )  # specific topic within domain

    # The knowledge itself
    fact: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )  # the knowledge statement

    fact_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # definition, relationship, procedure, rule

    # Confidence and source tracking
    confidence: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False,
    )

    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # learned, inferred, stated, extracted

    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    # Self-referential relationships for knowledge graph
    related_knowledge_ids: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # Access tracking for memory consolidation
    last_accessed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    access_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="semantic_knowledge")

    def __repr__(self) -> str:
        return f"<SemanticKnowledge {self.domain}/{self.topic}: {self.fact[:50]}...>"


class KnowledgeDomain(Base, UUIDMixin, TimestampMixin):
    """
    Aggregated view of user expertise in a domain.

    Tracks overall expertise level and statistics for each
    knowledge domain the user has accumulated knowledge in.
    """

    __tablename__ = "knowledge_domains"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    domain_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Expertise level assessment
    expertise_level: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="novice",
    )  # novice, familiar, proficient, expert

    # Domain statistics
    knowledge_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    first_learned: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_updated: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="knowledge_domains")

    def __repr__(self) -> str:
        return f"<KnowledgeDomain {self.domain_name}: {self.expertise_level}>"
