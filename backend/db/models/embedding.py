"""Embedding model for vector search."""

from typing import TYPE_CHECKING, List
from uuid import UUID

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

# pgvector support
try:
    from pgvector.sqlalchemy import Vector
except ImportError:
    # Fallback if pgvector not installed
    Vector = None


class Embedding(Base, UUIDMixin, TimestampMixin):
    """
    Vector embeddings for semantic search.

    Embeddings are created from artifacts, entities, and events
    to enable semantic similarity search.

    IMPORTANT: Embeddings are for search only, never authoritative.
    All results from embedding search must be backed by structured data.
    """

    __tablename__ = "embeddings"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # What type of content was embedded?
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'artifact', 'entity', 'event'

    # ID of the source record
    source_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    # The text that was embedded
    content_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # The embedding vector (1536 dimensions for OpenAI ada-002/text-embedding-3-small)
    # Note: This column needs to be created with raw SQL for pgvector
    # embedding: Mapped[List[float]] = mapped_column(Vector(1536), nullable=False)

    def __repr__(self) -> str:
        return f"<Embedding {self.source_type}:{self.source_id}>"
