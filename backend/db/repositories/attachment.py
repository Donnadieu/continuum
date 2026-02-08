"""Repository for chat attachment operations."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.chat_attachment import ChatAttachment


class AttachmentRepository:
    """Repository for ChatAttachment CRUD operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: UUID,
        filename: str,
        mime_type: str,
        size_bytes: int,
        storage_path: str,
        conversation_id: UUID | None = None,
    ) -> ChatAttachment:
        """Create a new attachment record."""
        attachment = ChatAttachment(
            user_id=user_id,
            conversation_id=conversation_id,
            filename=filename,
            mime_type=mime_type,
            size_bytes=size_bytes,
            storage_path=storage_path,
        )
        self.session.add(attachment)
        await self.session.flush()
        await self.session.refresh(attachment)
        return attachment

    async def get_by_id_for_user(
        self,
        attachment_id: UUID,
        user_id: UUID,
    ) -> ChatAttachment | None:
        """Get an attachment by ID, scoped to user."""
        result = await self.session.execute(
            select(ChatAttachment).where(
                ChatAttachment.id == attachment_id,
                ChatAttachment.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_ids_for_user(
        self,
        attachment_ids: list[UUID],
        user_id: UUID,
    ) -> list[ChatAttachment]:
        """Get multiple attachments by IDs, scoped to user."""
        if not attachment_ids:
            return []
        result = await self.session.execute(
            select(ChatAttachment).where(
                ChatAttachment.id.in_(attachment_ids),
                ChatAttachment.user_id == user_id,
            )
        )
        return list(result.scalars().all())
