"""Raw artifact model for original data from sources."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import ForeignKey, String, DateTime, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User
    from backend.db.models.data_source import DataSource
    from backend.db.models.evidence import EvidenceLink


class RawArtifact(Base, UUIDMixin, TimestampMixin):
    """
    Original data from sources (emails, calendar events, contacts).

    This is the source of truth for all evidence. Every claim must be
    traceable back to a raw artifact.
    """

    __tablename__ = "raw_artifacts"
    __table_args__ = (
        UniqueConstraint("data_source_id", "external_id", name="uq_source_external_id"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    data_source_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Artifact identification
    artifact_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'email', 'calendar_event', 'contact'
    external_id: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )  # Source system ID (e.g., Gmail message ID)

    # Content
    raw_content: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
    )  # Original API response
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )  # SHA-256 for deduplication

    # Metadata
    artifact_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )  # When the artifact occurred
    storage_path: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )  # Path in Supabase Storage for large content

    # Relationships
    data_source: Mapped["DataSource"] = relationship(
        "DataSource",
        back_populates="artifacts",
    )
    evidence_links: Mapped[List["EvidenceLink"]] = relationship(
        "EvidenceLink",
        back_populates="source_artifact",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<RawArtifact {self.artifact_type} {self.external_id[:20]}...>"
