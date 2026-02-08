"""MessageRepository for database operations on chat messages."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.conversation import Conversation, Message
from backend.db.repositories.base import BaseRepository


class MessageRepository(BaseRepository[Message]):
    """Repository for Message model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(Message, session)

    async def get_by_conversation(
        self,
        conversation_id: UUID,
    ) -> list[Message]:
        """Get all messages for a conversation.

        Args:
            conversation_id: The conversation's UUID

        Returns:
            List of Message instances ordered by created_at
        """
        result = await self.session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
        return list(result.scalars().all())

    async def create_message(
        self,
        conversation_id: UUID,
        role: str,
        content: str,
        evidence_ids: list[UUID] | None = None,
        entity_ids: list[UUID] | None = None,
        evidence_data: list | None = None,
    ) -> Message:
        """Create a new message in a conversation.

        Args:
            conversation_id: The conversation's UUID
            role: Message role ('user' or 'assistant')
            content: Message content
            evidence_ids: Optional list of evidence UUIDs
            entity_ids: Optional list of entity UUIDs
            evidence_data: Optional full evidence payload (JSONB)

        Returns:
            The created Message instance
        """
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            evidence_ids=evidence_ids,
            entity_ids=entity_ids,
            evidence_data=evidence_data,
        )
        self.session.add(message)
        await self.session.flush()
        await self.session.refresh(message)
        return message

    async def create_user_message(
        self,
        conversation_id: UUID,
        content: str,
    ) -> Message:
        """Create a user message.

        Args:
            conversation_id: The conversation's UUID
            content: Message content

        Returns:
            The created Message instance
        """
        return await self.create_message(
            conversation_id=conversation_id,
            role="user",
            content=content,
        )

    async def create_assistant_message(
        self,
        conversation_id: UUID,
        content: str,
        evidence_ids: list[UUID] | None = None,
        entity_ids: list[UUID] | None = None,
        evidence_data: list | None = None,
    ) -> Message:
        """Create an assistant message.

        Args:
            conversation_id: The conversation's UUID
            content: Message content
            evidence_ids: Optional list of evidence UUIDs
            entity_ids: Optional list of entity UUIDs
            evidence_data: Optional full evidence payload (JSONB)

        Returns:
            The created Message instance
        """
        return await self.create_message(
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            evidence_ids=evidence_ids,
            entity_ids=entity_ids,
            evidence_data=evidence_data,
        )

    async def get_by_id_for_user(
        self,
        message_id: UUID,
        user_id: UUID,
    ) -> Message | None:
        """Get a message by ID, verifying user ownership via conversation."""
        result = await self.session.execute(
            select(Message)
            .join(Conversation, Message.conversation_id == Conversation.id)
            .where(
                Message.id == message_id,
                Conversation.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def update_content(
        self,
        message_id: UUID,
        new_content: str,
    ) -> Message | None:
        """Update a message's content."""
        result = await self.session.execute(
            select(Message).where(Message.id == message_id)
        )
        message = result.scalar_one_or_none()
        if message:
            message.content = new_content
            message.updated_at = datetime.now(UTC)
            await self.session.flush()
        return message

    async def delete_message(self, message_id: UUID) -> bool:
        """Delete a single message. Returns True if deleted."""
        result = await self.session.execute(
            delete(Message).where(Message.id == message_id)
        )
        await self.session.flush()
        return result.rowcount > 0

    async def delete_next_assistant_message(
        self,
        conversation_id: UUID,
        after_created_at: datetime,
    ) -> bool:
        """Delete the next assistant message after a given timestamp.

        Only deletes a single assistant response, not all subsequent messages.
        Uses >= to handle same-transaction timestamps.

        Returns True if a message was deleted.
        """
        # Find the next assistant message
        result = await self.session.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.created_at >= after_created_at,
                Message.role == "assistant",
            )
            .order_by(Message.created_at)
            .limit(1)
        )
        next_assistant = result.scalar_one_or_none()
        if next_assistant:
            await self.session.execute(
                delete(Message).where(Message.id == next_assistant.id)
            )
            await self.session.flush()
            return True
        return False

    async def update_conversation_timestamp(
        self,
        conversation_id: UUID,
    ) -> None:
        """Update the conversation's updated_at timestamp.

        Args:
            conversation_id: The conversation's UUID
        """
        result = await self.session.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conversation = result.scalar_one_or_none()
        if conversation:
            conversation.updated_at = datetime.now(UTC)
            await self.session.flush()
