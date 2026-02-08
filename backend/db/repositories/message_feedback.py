"""Repository for message feedback operations."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.message_feedback import MessageFeedback


class MessageFeedbackRepository:
    """Repository for MessageFeedback CRUD operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert(
        self,
        message_id: UUID,
        user_id: UUID,
        rating: str,
        comment: str | None = None,
    ) -> MessageFeedback:
        """Create or update feedback for a message.

        Uses PostgreSQL ON CONFLICT to upsert (one feedback per user per message).
        """
        stmt = insert(MessageFeedback).values(
            message_id=message_id,
            user_id=user_id,
            rating=rating,
            comment=comment,
        )
        stmt = stmt.on_conflict_do_update(
            constraint="message_feedback_message_id_user_id_key",
            set_={"rating": rating, "comment": comment},
        )
        await self.session.execute(stmt)
        await self.session.flush()

        # Fetch the upserted record
        result = await self.session.execute(
            select(MessageFeedback).where(
                MessageFeedback.message_id == message_id,
                MessageFeedback.user_id == user_id,
            )
        )
        return result.scalar_one()

    async def get_by_message(
        self,
        message_id: UUID,
        user_id: UUID,
    ) -> MessageFeedback | None:
        """Get feedback for a specific message by a specific user."""
        result = await self.session.execute(
            select(MessageFeedback).where(
                MessageFeedback.message_id == message_id,
                MessageFeedback.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def delete_feedback(
        self,
        message_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Delete feedback for a message. Returns True if deleted."""
        result = await self.session.execute(
            delete(MessageFeedback).where(
                MessageFeedback.message_id == message_id,
                MessageFeedback.user_id == user_id,
            )
        )
        await self.session.flush()
        return result.rowcount > 0
