"""Prompt queue service for progressive capture.

Manages the lifecycle of user prompts:
- Creating prompts for low-confidence entities
- Retrieving pending prompts for display
- Processing user responses and applying corrections
"""

import structlog
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.user_prompt import UserPrompt
from backend.db.repositories.prompts import PromptRepository

logger = structlog.get_logger(__name__)


# Prompt type definitions with default options
PROMPT_TEMPLATES = {
    "relationship": {
        "question_template": "How would you describe your relationship with {entity_name}?",
        "options": [
            {"value": "manager", "label": "Manager/Supervisor"},
            {"value": "direct_report", "label": "Direct Report"},
            {"value": "colleague", "label": "Colleague/Peer"},
            {"value": "mentor", "label": "Mentor"},
            {"value": "mentee", "label": "Mentee"},
            {"value": "friend", "label": "Friend"},
            {"value": "family", "label": "Family Member"},
            {"value": "acquaintance", "label": "Acquaintance"},
            {"value": "client", "label": "Client/Customer"},
            {"value": "vendor", "label": "Vendor/Service Provider"},
        ],
    },
    "significance": {
        "question_template": "How significant was this event: {entity_name}?",
        "options": [
            {"value": "major", "label": "Major - Life-changing or highly memorable"},
            {"value": "significant", "label": "Significant - Important milestone"},
            {"value": "moderate", "label": "Moderate - Noteworthy"},
            {"value": "minor", "label": "Minor - Routine"},
            {"value": "trivial", "label": "Trivial - Not worth remembering"},
        ],
    },
    "confirmation": {
        "question_template": "Is this information correct: {entity_name}?",
        "options": [
            {"value": "correct", "label": "Yes, this is correct"},
            {"value": "incorrect", "label": "No, this is wrong"},
            {"value": "partially", "label": "Partially correct"},
            {"value": "unknown", "label": "I don't know"},
        ],
    },
    "disambiguation": {
        "question_template": "Are these the same person: {entity_name}?",
        "options": [
            {"value": "same", "label": "Yes, same person"},
            {"value": "different", "label": "No, different people"},
            {"value": "unsure", "label": "Not sure"},
        ],
    },
    "preference": {
        "question_template": "What is your preference regarding {entity_name}?",
        "options": [
            {"value": "strong_like", "label": "Strongly like"},
            {"value": "like", "label": "Like"},
            {"value": "neutral", "label": "Neutral"},
            {"value": "dislike", "label": "Dislike"},
            {"value": "strong_dislike", "label": "Strongly dislike"},
        ],
    },
}


class PromptQueueService:
    """Service for managing the user prompt queue."""

    def __init__(self, session: AsyncSession):
        """Initialize with database session.

        Args:
            session: Async SQLAlchemy session
        """
        self.session = session
        self.repository = PromptRepository(session)

    async def get_pending_prompts(
        self,
        user_id: UUID,
        limit: int = 10,
        offset: int = 0,
        prompt_type: Optional[str] = None,
    ) -> List[UserPrompt]:
        """Get pending prompts for a user.

        Args:
            user_id: User's UUID
            limit: Maximum prompts to return (default 10)
            offset: Number of prompts to skip (for pagination)
            prompt_type: Optional filter by prompt type

        Returns:
            List of pending UserPrompt objects ordered by priority
        """
        now = datetime.now(timezone.utc)

        # Build query conditions
        conditions = [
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
        ]

        if prompt_type:
            conditions.append(UserPrompt.prompt_type == prompt_type)

        query = (
            select(UserPrompt)
            .where(and_(*conditions))
            .order_by(UserPrompt.priority.desc(), UserPrompt.created_at.asc())
            .offset(offset)
            .limit(limit)
        )

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def count_pending_prompts(
        self,
        user_id: UUID,
        prompt_type: Optional[str] = None,
    ) -> int:
        """Count pending prompts for a user.

        Args:
            user_id: User's UUID
            prompt_type: Optional filter by prompt type

        Returns:
            Total count of pending prompts matching criteria
        """
        now = datetime.now(timezone.utc)

        conditions = [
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
        ]

        if prompt_type:
            conditions.append(UserPrompt.prompt_type == prompt_type)

        query = select(func.count(UserPrompt.id)).where(and_(*conditions))
        result = await self.session.execute(query)
        return result.scalar() or 0

    async def get_prompt_by_id(
        self,
        prompt_id: UUID,
        user_id: UUID,
    ) -> Optional[UserPrompt]:
        """Get a specific prompt by ID.

        Args:
            prompt_id: Prompt UUID
            user_id: User's UUID (for authorization)

        Returns:
            UserPrompt if found and owned by user, None otherwise
        """
        query = select(UserPrompt).where(
            and_(
                UserPrompt.id == prompt_id,
                UserPrompt.user_id == user_id,
            )
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def create_prompt(
        self,
        user_id: UUID,
        prompt_type: str,
        question: str,
        entity_id: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_name: Optional[str] = None,
        context: Optional[str] = None,
        options: Optional[List[dict]] = None,
        allow_custom: bool = True,
        priority: int = 0,
        expires_in_days: Optional[int] = 30,
    ) -> UserPrompt:
        """Create a new prompt in the queue.

        Args:
            user_id: User's UUID
            prompt_type: Type of prompt (relationship, significance, etc.)
            question: The question text to display
            entity_id: Optional URN of related entity
            entity_type: Optional entity type
            entity_name: Optional entity display name
            context: Optional additional context
            options: Optional list of answer options
            allow_custom: Whether to allow custom answers
            priority: Display priority (higher = more important)
            expires_in_days: Days until expiration (None = never)

        Returns:
            Created UserPrompt instance
        """
        # Use default options if not provided
        if options is None and prompt_type in PROMPT_TEMPLATES:
            options = PROMPT_TEMPLATES[prompt_type]["options"]

        expires_at = None
        if expires_in_days is not None:
            expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)

        prompt = UserPrompt(
            user_id=user_id,
            prompt_type=prompt_type,
            question=question,
            entity_id=entity_id,
            entity_type=entity_type,
            entity_name=entity_name,
            context=context,
            options=options,
            allow_custom=allow_custom,
            priority=priority,
            expires_at=expires_at,
        )

        self.session.add(prompt)
        await self.session.flush()
        await self.session.refresh(prompt)

        logger.info("Created prompt", prompt_id=str(prompt.id), user_id=str(user_id), prompt_type=prompt_type)
        return prompt

    async def respond_to_prompt(
        self,
        prompt_id: UUID,
        user_id: UUID,
        answer: str,
        custom_input: Optional[str] = None,
    ) -> Optional[UserPrompt]:
        """Record a user's response to a prompt.

        Args:
            prompt_id: Prompt UUID
            user_id: User's UUID
            answer: Selected answer value
            custom_input: Optional custom text input

        Returns:
            Updated UserPrompt if successful, None if not found
        """
        prompt = await self.get_prompt_by_id(prompt_id, user_id)
        if not prompt:
            return None

        if prompt.status != "pending":
            logger.warning("Prompt already has status", prompt_id=str(prompt_id), status=prompt.status)
            return prompt

        prompt.answer = answer
        prompt.custom_input = custom_input
        prompt.status = "answered"
        prompt.answered_at = datetime.now(timezone.utc)

        await self.session.flush()
        await self.session.refresh(prompt)

        logger.info("User answered prompt", user_id=str(user_id), prompt_id=str(prompt_id), answer=answer)
        return prompt

    async def skip_prompt(
        self,
        prompt_id: UUID,
        user_id: UUID,
        show_after_hours: int = 24,
    ) -> Optional[UserPrompt]:
        """Skip a prompt for later.

        Args:
            prompt_id: Prompt UUID
            user_id: User's UUID
            show_after_hours: Hours until prompt should be shown again

        Returns:
            Updated UserPrompt if successful, None if not found
        """
        prompt = await self.get_prompt_by_id(prompt_id, user_id)
        if not prompt:
            return None

        if prompt.status != "pending":
            logger.warning("Prompt already has status", prompt_id=str(prompt_id), status=prompt.status)
            return prompt

        prompt.status = "skipped"
        prompt.show_after = datetime.now(timezone.utc) + timedelta(hours=show_after_hours)

        # Reset status to pending so it shows up again
        prompt.status = "pending"

        await self.session.flush()
        await self.session.refresh(prompt)

        logger.info("User skipped prompt", user_id=str(user_id), prompt_id=str(prompt_id), show_after_hours=show_after_hours)
        return prompt

    async def dismiss_prompt(
        self,
        prompt_id: UUID,
        user_id: UUID,
    ) -> Optional[UserPrompt]:
        """Permanently dismiss a prompt.

        Args:
            prompt_id: Prompt UUID
            user_id: User's UUID

        Returns:
            Updated UserPrompt if successful, None if not found
        """
        prompt = await self.get_prompt_by_id(prompt_id, user_id)
        if not prompt:
            return None

        prompt.status = "dismissed"
        prompt.answered_at = datetime.now(timezone.utc)

        await self.session.flush()
        await self.session.refresh(prompt)

        logger.info("User dismissed prompt", user_id=str(user_id), prompt_id=str(prompt_id))
        return prompt

    async def get_prompt_stats(self, user_id: UUID) -> dict:
        """Get statistics about prompts for a user.

        Args:
            user_id: User's UUID

        Returns:
            Dictionary with prompt statistics
        """
        # Count by status
        status_query = (
            select(UserPrompt.status, func.count(UserPrompt.id))
            .where(UserPrompt.user_id == user_id)
            .group_by(UserPrompt.status)
        )
        status_result = await self.session.execute(status_query)
        status_counts = dict(status_result.all())

        # Count by type (pending only)
        type_query = (
            select(UserPrompt.prompt_type, func.count(UserPrompt.id))
            .where(
                and_(
                    UserPrompt.user_id == user_id,
                    UserPrompt.status == "pending",
                )
            )
            .group_by(UserPrompt.prompt_type)
        )
        type_result = await self.session.execute(type_query)
        type_counts = dict(type_result.all())

        return {
            "total_pending": status_counts.get("pending", 0),
            "total_answered": status_counts.get("answered", 0),
            "total_skipped": status_counts.get("skipped", 0),
            "total_dismissed": status_counts.get("dismissed", 0),
            "by_type": type_counts,
        }

    async def expire_old_prompts(self, user_id: Optional[UUID] = None) -> int:
        """Expire prompts past their expiration date.

        Args:
            user_id: Optional user ID to limit expiration to

        Returns:
            Number of prompts expired
        """
        now = datetime.now(timezone.utc)

        conditions = [
            UserPrompt.status == "pending",
            UserPrompt.expires_at.isnot(None),
            UserPrompt.expires_at < now,
        ]

        if user_id:
            conditions.append(UserPrompt.user_id == user_id)

        stmt = (
            update(UserPrompt)
            .where(and_(*conditions))
            .values(status="expired")
        )

        result = await self.session.execute(stmt)
        count = result.rowcount

        if count > 0:
            logger.info("Expired prompts", count=count)

        return count

    async def create_prompt_from_template(
        self,
        user_id: UUID,
        prompt_type: str,
        entity_id: str,
        entity_type: str,
        entity_name: str,
        context: Optional[str] = None,
        priority: int = 0,
    ) -> UserPrompt:
        """Create a prompt using predefined templates.

        Args:
            user_id: User's UUID
            prompt_type: Type of prompt (must be in PROMPT_TEMPLATES)
            entity_id: URN of related entity
            entity_type: Entity type
            entity_name: Display name for template interpolation
            context: Optional additional context
            priority: Display priority

        Returns:
            Created UserPrompt instance

        Raises:
            ValueError: If prompt_type is not in templates
        """
        if prompt_type not in PROMPT_TEMPLATES:
            raise ValueError(f"Unknown prompt type: {prompt_type}")

        template = PROMPT_TEMPLATES[prompt_type]
        question = template["question_template"].format(entity_name=entity_name)

        return await self.create_prompt(
            user_id=user_id,
            prompt_type=prompt_type,
            question=question,
            entity_id=entity_id,
            entity_type=entity_type,
            entity_name=entity_name,
            context=context,
            options=template["options"],
            priority=priority,
        )

    async def has_existing_prompt(
        self,
        user_id: UUID,
        entity_id: str,
        prompt_type: str,
    ) -> bool:
        """Check if a prompt already exists for an entity.

        Args:
            user_id: User's UUID
            entity_id: Entity URN
            prompt_type: Type of prompt

        Returns:
            True if a pending prompt exists, False otherwise
        """
        return await self.repository.has_pending_prompt_for_entity(
            user_id=user_id,
            entity_id=entity_id,
            prompt_type=prompt_type,
        )
