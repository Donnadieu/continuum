"""Prompt queue repository for database operations."""

from datetime import datetime
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.user_prompt import UserPrompt
from backend.db.repositories.base import BaseRepository


class PromptRepository(BaseRepository[UserPrompt]):
    """Repository for UserPrompt model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(UserPrompt, session)

    async def get_pending_prompts(
        self,
        user_id: UUID,
        limit: int = 10,
        offset: int = 0,
    ) -> List[UserPrompt]:
        """Get pending prompts for a user, ordered by priority.

        Only returns prompts where:
        - status is 'pending'
        - show_after is null or in the past
        - expires_at is null or in the future

        Args:
            user_id: The user's UUID
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of UserPrompt instances ordered by priority (descending)
        """
        now = datetime.utcnow()
        result = await self.session.execute(
            select(UserPrompt)
            .where(
                UserPrompt.user_id == user_id,
                UserPrompt.status == "pending",
                or_(
                    UserPrompt.show_after.is_(None),
                    UserPrompt.show_after <= now,
                ),
                or_(
                    UserPrompt.expires_at.is_(None),
                    UserPrompt.expires_at > now,
                ),
            )
            .order_by(UserPrompt.priority.desc(), UserPrompt.created_at.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_prompt_by_id(
        self,
        prompt_id: UUID,
        user_id: UUID,
    ) -> Optional[UserPrompt]:
        """Get a single prompt by ID with user isolation.

        Args:
            prompt_id: The prompt's UUID
            user_id: The user's UUID (for isolation)

        Returns:
            The UserPrompt if found and owned by user, None otherwise
        """
        result = await self.session.execute(
            select(UserPrompt).where(
                UserPrompt.id == prompt_id,
                UserPrompt.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def create_prompt(
        self,
        user_id: UUID,
        prompt_type: str,
        question: str,
        options: List[Dict],
        context: Optional[str] = None,
        entity_id: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_name: Optional[str] = None,
        entity_id_secondary: Optional[str] = None,
        entity_name_secondary: Optional[str] = None,
        allow_custom: bool = False,
        priority: int = 0,
        expires_at: Optional[datetime] = None,
    ) -> UserPrompt:
        """Create a new prompt.

        Args:
            user_id: The user's UUID
            prompt_type: Type of prompt ('relationship', 'significance', etc.)
            question: The question to ask the user
            options: List of answer option dicts with 'value' and 'label'
            context: Optional context for the prompt
            entity_id: Optional reference to entity being verified
            entity_type: Optional type of entity
            entity_name: Optional name of entity for display
            entity_id_secondary: Optional secondary entity ID (for disambiguation)
            entity_name_secondary: Optional secondary entity name
            allow_custom: Whether custom input is allowed
            priority: Higher priority = shown first
            expires_at: Optional expiration datetime

        Returns:
            The created UserPrompt instance
        """
        prompt = UserPrompt(
            user_id=user_id,
            prompt_type=prompt_type,
            question=question,
            options=options,
            context=context,
            entity_id=entity_id,
            entity_type=entity_type,
            entity_name=entity_name,
            entity_id_secondary=entity_id_secondary,
            entity_name_secondary=entity_name_secondary,
            allow_custom=allow_custom,
            priority=priority,
            expires_at=expires_at,
        )
        self.session.add(prompt)
        await self.session.flush()
        await self.session.refresh(prompt)
        return prompt

    async def update_prompt_status(
        self,
        prompt_id: UUID,
        user_id: UUID,
        status: str,
        answer: Optional[str] = None,
        custom_input: Optional[str] = None,
        show_after: Optional[datetime] = None,
    ) -> Optional[UserPrompt]:
        """Update a prompt's status and optionally its answer.

        Args:
            prompt_id: The prompt's UUID
            user_id: The user's UUID (for isolation)
            status: New status ('answered', 'skipped', 'dismissed')
            answer: Optional selected answer
            custom_input: Optional custom input
            show_after: Optional datetime to show again (for skipped prompts)

        Returns:
            The updated UserPrompt if found, None otherwise
        """
        prompt = await self.get_prompt_by_id(prompt_id, user_id)
        if not prompt:
            return None

        prompt.status = status
        if answer is not None:
            prompt.answer = answer
        if custom_input is not None:
            prompt.custom_input = custom_input
        if show_after is not None:
            prompt.show_after = show_after
        if status == "answered":
            prompt.answered_at = datetime.utcnow()

        await self.session.flush()
        await self.session.refresh(prompt)
        return prompt

    async def get_prompt_stats(
        self,
        user_id: UUID,
    ) -> Dict[str, int]:
        """Get prompt counts grouped by status.

        Args:
            user_id: The user's UUID

        Returns:
            Dictionary mapping status to count
        """
        result = await self.session.execute(
            select(
                UserPrompt.status,
                func.count(UserPrompt.id).label("count"),
            )
            .where(UserPrompt.user_id == user_id)
            .group_by(UserPrompt.status)
        )
        rows = result.all()
        return {str(row[0]): int(row[1]) for row in rows}

    async def get_prompts_for_entity(
        self,
        user_id: UUID,
        entity_id: str,
        status: Optional[str] = None,
    ) -> List[UserPrompt]:
        """Get all prompts for a specific entity.

        Args:
            user_id: The user's UUID
            entity_id: The entity's ID string
            status: Optional status filter

        Returns:
            List of UserPrompt instances for the entity
        """
        query = select(UserPrompt).where(
            UserPrompt.user_id == user_id,
            UserPrompt.entity_id == entity_id,
        )
        if status:
            query = query.where(UserPrompt.status == status)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def has_pending_prompt_for_entity(
        self,
        user_id: UUID,
        entity_id: str,
        prompt_type: Optional[str] = None,
    ) -> bool:
        """Check if a pending prompt already exists for an entity.

        Args:
            user_id: The user's UUID
            entity_id: The entity's ID string
            prompt_type: Optional prompt type to check for

        Returns:
            True if a pending prompt exists, False otherwise
        """
        query = select(func.count(UserPrompt.id)).where(
            UserPrompt.user_id == user_id,
            UserPrompt.entity_id == entity_id,
            UserPrompt.status == "pending",
        )
        if prompt_type:
            query = query.where(UserPrompt.prompt_type == prompt_type)

        result = await self.session.execute(query)
        count = result.scalar() or 0
        return count > 0

    async def has_answered_prompt_for_entity(
        self,
        user_id: UUID,
        entity_name: str,
        prompt_type: Optional[str] = None,
    ) -> bool:
        """Check if a prompt was already answered for an entity by name.

        Args:
            user_id: The user's UUID
            entity_name: The entity's display name (case-insensitive)
            prompt_type: Optional prompt type to check for

        Returns:
            True if an answered prompt exists, False otherwise
        """
        query = select(func.count(UserPrompt.id)).where(
            UserPrompt.user_id == user_id,
            func.lower(UserPrompt.entity_name) == entity_name.lower(),
            UserPrompt.status == "answered",
        )
        if prompt_type:
            query = query.where(UserPrompt.prompt_type == prompt_type)

        result = await self.session.execute(query)
        count = result.scalar() or 0
        return count > 0

    async def get_answered_prompt_for_entity(
        self,
        user_id: UUID,
        entity_name: str,
        prompt_type: str,
    ) -> Optional[UserPrompt]:
        """Get the answered prompt for an entity by name.

        Args:
            user_id: The user's UUID
            entity_name: The entity's display name (case-insensitive)
            prompt_type: The prompt type to look for

        Returns:
            The answered UserPrompt if found, None otherwise
        """
        result = await self.session.execute(
            select(UserPrompt)
            .where(
                UserPrompt.user_id == user_id,
                func.lower(UserPrompt.entity_name) == entity_name.lower(),
                UserPrompt.prompt_type == prompt_type,
                UserPrompt.status == "answered",
            )
            .order_by(UserPrompt.answered_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
