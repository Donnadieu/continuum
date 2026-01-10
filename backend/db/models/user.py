"""User model."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from uuid import UUID

from sqlalchemy import String, DateTime, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from backend.db.models.data_source import DataSource
    from backend.db.models.entity import Entity
    from backend.db.models.conversation import Conversation
    from backend.db.models.raw_artifact import RawArtifact
    from backend.db.models.user_prompt import UserPrompt


class User(Base, TimestampMixin):
    """
    User model - extends Supabase Auth.

    The id matches the Supabase auth.users(id) for seamless integration.

    Note: Cognitive memory data (decisions, preferences, narratives, etc.)
    is now stored in Supabase Storage as JSON-LD files, not in PostgreSQL.
    See backend/memory/schemas/ for the Pydantic schemas.
    """

    __tablename__ = "users"

    # ID comes from Supabase Auth
    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # User profile fields (collected during onboarding chat)
    profession: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    about: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Onboarding tracking - NULL means not completed
    onboarding_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    # Onboarding chat completion - NULL means chat not completed
    onboarding_chat_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    # Relationships (PostgreSQL-backed only)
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
    raw_artifacts: Mapped[List["RawArtifact"]] = relationship(
        "RawArtifact",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    prompts: Mapped[List["UserPrompt"]] = relationship(
        "UserPrompt",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<User {self.email}>"
