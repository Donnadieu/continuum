"""Evidence link model - the core of provenance tracking."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import ForeignKey, String, Float, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.raw_artifact import RawArtifact


class EvidenceLink(Base, UUIDMixin, TimestampMixin):
    """
    Links a claim to its source evidence.

    This is the core of Continuum's no-hallucination guarantee.
    Every claim the system makes must have an evidence link
    pointing to the raw artifact that supports it.
    """

    __tablename__ = "evidence_links"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # What type of claim is this evidence for?
    claim_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'entity_attribute', 'relationship', 'event', 'fact'

    # ID of the entity/relationship/event this evidence supports
    claim_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    # Which specific field/aspect of the claim?
    claim_field: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )  # e.g., 'canonical_name', 'email', 'relationship_type'

    # The source artifact providing evidence
    source_artifact_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("raw_artifacts.id", ondelete="CASCADE"),
        nullable=False,
    )

    # How was this evidence extracted?
    extraction_method: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'direct', 'llm_extraction', 'inference', 'manual'

    # If LLM extraction, what prompt was used?
    extraction_prompt: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # The specific text that supports this claim
    extracted_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Confidence in this evidence
    confidence_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    # Relationships
    source_artifact: Mapped["RawArtifact"] = relationship(
        "RawArtifact",
        back_populates="evidence_links",
    )

    def __repr__(self) -> str:
        return f"<EvidenceLink {self.claim_type}:{self.claim_id} <- {self.extraction_method}>"
