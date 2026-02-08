"""ConversationRepository for database operations on chat conversations."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.models.conversation import Conversation, Message
from backend.db.repositories.base import BaseRepository


class ConversationRepository(BaseRepository[Conversation]):
    """Repository for Conversation model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(Conversation, session)

    async def get_by_id_for_user(
        self,
        conversation_id: UUID,
        user_id: UUID,
    ) -> Optional[Conversation]:
        """Get a conversation by ID for a specific user.

        Args:
            conversation_id: The conversation's UUID
            user_id: The user's UUID

        Returns:
            The Conversation if found and belongs to user, None otherwise
        """
        result = await self.session.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_with_messages(
        self,
        conversation_id: UUID,
        user_id: UUID,
    ) -> Optional[Conversation]:
        """Get a conversation with all its messages loaded.

        Args:
            conversation_id: The conversation's UUID
            user_id: The user's UUID

        Returns:
            The Conversation with messages if found, None otherwise
        """
        result = await self.session.execute(
            select(Conversation)
            .options(
                selectinload(Conversation.messages).selectinload(Message.feedback)
            )
            .where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(
        self,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> List[Conversation]:
        """List conversations for a user with pagination.

        Args:
            user_id: The user's UUID
            page: Page number (1-indexed)
            page_size: Number of items per page

        Returns:
            List of Conversation instances ordered by updated_at desc
        """
        offset = (page - 1) * page_size
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        return list(result.scalars().all())

    async def list_by_user_with_preview(
        self,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict]:
        """List conversations with message count and last message snippet.

        Returns lightweight dicts instead of full ORM objects to avoid
        loading all messages into memory.
        """
        from sqlalchemy import case, literal_column

        # Subquery for message count per conversation
        msg_count_sq = (
            select(
                Message.conversation_id,
                func.count(Message.id).label("message_count"),
            )
            .group_by(Message.conversation_id)
            .subquery()
        )

        # Subquery for last message per conversation
        last_msg_sq = (
            select(
                Message.conversation_id,
                Message.content.label("last_content"),
                func.row_number().over(
                    partition_by=Message.conversation_id,
                    order_by=Message.created_at.desc(),
                ).label("rn"),
            )
            .subquery()
        )

        offset = (page - 1) * page_size
        result = await self.session.execute(
            select(
                Conversation.id,
                Conversation.title,
                Conversation.created_at,
                Conversation.updated_at,
                func.coalesce(msg_count_sq.c.message_count, 0).label("message_count"),
                last_msg_sq.c.last_content.label("last_message_snippet"),
            )
            .outerjoin(msg_count_sq, Conversation.id == msg_count_sq.c.conversation_id)
            .outerjoin(
                last_msg_sq,
                (Conversation.id == last_msg_sq.c.conversation_id) & (last_msg_sq.c.rn == 1),
            )
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
            .offset(offset)
            .limit(page_size)
        )

        rows = result.all()
        return [
            {
                "id": row.id,
                "title": row.title,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
                "message_count": row.message_count,
                "last_message_snippet": (
                    row.last_message_snippet[:100] if row.last_message_snippet else None
                ),
            }
            for row in rows
        ]

    async def count_by_user(self, user_id: UUID) -> int:
        """Count total conversations for a user.

        Args:
            user_id: The user's UUID

        Returns:
            Total count of conversations
        """
        result = await self.session.execute(
            select(func.count(Conversation.id)).where(
                Conversation.user_id == user_id
            )
        )
        return result.scalar() or 0

    async def create_conversation(
        self,
        user_id: UUID,
        title: Optional[str] = None,
        conversation_type: str = "general",
    ) -> Conversation:
        """Create a new conversation.

        Args:
            user_id: The user's UUID
            title: Optional conversation title
            conversation_type: Type of conversation (default: 'general')

        Returns:
            The created Conversation instance
        """
        conversation = Conversation(
            user_id=user_id,
            title=title,
            conversation_type=conversation_type,
        )
        self.session.add(conversation)
        await self.session.flush()
        await self.session.refresh(conversation)
        return conversation

    async def delete_conversation(
        self,
        conversation_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Delete a conversation if it belongs to the user.

        Args:
            conversation_id: The conversation's UUID
            user_id: The user's UUID

        Returns:
            True if deleted, False if not found
        """
        conversation = await self.get_by_id_for_user(conversation_id, user_id)
        if not conversation:
            return False

        await self.session.delete(conversation)
        await self.session.flush()
        return True

    async def get_latest_by_type(
        self,
        user_id: UUID,
        conversation_type: str,
    ) -> Optional[Conversation]:
        """Get the most recent conversation of a specific type for a user.

        Args:
            user_id: The user's UUID
            conversation_type: Type of conversation (e.g., 'onboarding', 'general')

        Returns:
            The most recent Conversation of that type if found, None otherwise
        """
        result = await self.session.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(
                Conversation.user_id == user_id,
                Conversation.conversation_type == conversation_type,
            )
            .order_by(Conversation.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_by_id_and_type_for_user(
        self,
        conversation_id: UUID,
        user_id: UUID,
        conversation_type: str,
    ) -> Optional[Conversation]:
        """Get a conversation by ID and type for a specific user.

        Args:
            conversation_id: The conversation's UUID
            user_id: The user's UUID
            conversation_type: Expected type of conversation

        Returns:
            The Conversation with messages if found, None otherwise
        """
        result = await self.session.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.conversation_type == conversation_type,
            )
        )
        return result.scalar_one_or_none()
