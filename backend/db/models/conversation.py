"""Conversation and message models for chat history."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from uuid import UUID

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.message_feedback import MessageFeedback
    from backend.db.models.user import User


class Conversation(Base, UUIDMixin, TimestampMixin):
    """
    A conversation with the AI assistant.

    Conversations contain multiple messages and track
    which entities and evidence were referenced.
    """

    __tablename__ = "conversations"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Optional title (auto-generated or user-provided)
    title: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    # Conversation type for categorizing (e.g., 'general', 'onboarding')
    conversation_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="general",
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="conversations")
    messages: Mapped[List["Message"]] = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )

    def __repr__(self) -> str:
        return f"<Conversation {self.id}: {self.title or 'Untitled'}>"


class Message(Base, UUIDMixin, TimestampMixin):
    """
    A single message in a conversation.

    Messages track which evidence and entities were used
    to generate the response.
    """

    __tablename__ = "messages"

    conversation_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Who sent this message?
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )  # 'user', 'assistant'

    # Message content
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Evidence links used in this message (for assistant messages)
    evidence_ids: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # Entities mentioned in this message
    entity_ids: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # Full evidence payload for assistant messages (persisted for conversation reload)
    evidence_data: Mapped[Optional[list]] = mapped_column(
        JSONB,
        nullable=True,
    )

    # File attachments linked to this message
    attachment_ids: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship(
        "Conversation",
        back_populates="messages",
    )
    feedback: Mapped[Optional["MessageFeedback"]] = relationship(
        "MessageFeedback",
        cascade="all, delete-orphan",
        uselist=False,
        foreign_keys="MessageFeedback.message_id",
    )

    def __repr__(self) -> str:
        preview = self.content[:50] + "..." if len(self.content) > 50 else self.content
        return f"<Message {self.role}: {preview}>"
