"""Data source model for connected integrations."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import ForeignKey, Integer, String, LargeBinary, DateTime, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.enums import ExtractionStatus, SyncStatus
from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User


class DataSource(Base, UUIDMixin, TimestampMixin):
    """
    A connected data source (e.g., Google Gmail, Calendar, Contacts).

    Stores encrypted OAuth tokens and sync state.
    """

    __tablename__ = "data_sources"
    __table_args__ = (
        UniqueConstraint("user_id", "source_type", name="uq_user_source_type"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'google_gmail', 'google_calendar', 'google_contacts'

    # Encrypted OAuth tokens (Fernet encryption)
    credentials_encrypted: Mapped[Optional[bytes]] = mapped_column(
        LargeBinary,
        nullable=True,
    )

    # Sync state
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    sync_status: Mapped[str] = mapped_column(
        String(20),
        default=SyncStatus.PENDING.value,
    )  # 'pending', 'syncing', 'completed', 'error'
    sync_cursor: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )  # For incremental sync (e.g., Gmail historyId)
    sync_error: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
    )

    # Extraction state (separate from sync)
    extraction_status: Mapped[str] = mapped_column(
        String(20),
        default=ExtractionStatus.PENDING.value,
    )  # 'pending', 'extracting', 'completed', 'error'
    last_extraction_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    extraction_error: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
    )
    items_extracted: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )
    extraction_retry_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )  # Number of retry attempts for failed extractions

    # Background task tracking for extraction
    # Stores the asyncio task name to detect orphaned tasks on restart
    extraction_task_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )

    # Relationships
    # Note: artifacts have been moved to Supabase Storage as part of
    # Technical Spec v3 migration. See backend/storage/ for details.
    user: Mapped["User"] = relationship("User", back_populates="data_sources")

    def __repr__(self) -> str:
        return f"<DataSource {self.source_type} for user {self.user_id}>"
