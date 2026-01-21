"""MessageRepository for database operations on chat messages."""

from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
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
    ) -> List[Message]:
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
        evidence_ids: Optional[List[UUID]] = None,
        entity_ids: Optional[List[UUID]] = None,
    ) -> Message:
        """Create a new message in a conversation.

        Args:
            conversation_id: The conversation's UUID
            role: Message role ('user' or 'assistant')
            content: Message content
            evidence_ids: Optional list of evidence UUIDs
            entity_ids: Optional list of entity UUIDs

        Returns:
            The created Message instance
        """
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            evidence_ids=evidence_ids,
            entity_ids=entity_ids,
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
        evidence_ids: Optional[List[UUID]] = None,
        entity_ids: Optional[List[UUID]] = None,
    ) -> Message:
        """Create an assistant message.

        Args:
            conversation_id: The conversation's UUID
            content: Message content
            evidence_ids: Optional list of evidence UUIDs
            entity_ids: Optional list of entity UUIDs

        Returns:
            The created Message instance
        """
        return await self.create_message(
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            evidence_ids=evidence_ids,
            entity_ids=entity_ids,
        )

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
            conversation.updated_at = datetime.now(timezone.utc)
            await self.session.flush()
