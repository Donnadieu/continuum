"""Tests for the prompt queue service."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.user import User
from backend.db.models.user_prompt import UserPrompt
from backend.services.prompt_queue import PromptQueueService, PROMPT_TEMPLATES


@pytest_asyncio.fixture
async def prompt_service(db_session: AsyncSession) -> PromptQueueService:
    """Create a prompt queue service for testing."""
    return PromptQueueService(db_session)


class TestPromptQueueService:
    """Test cases for PromptQueueService."""

    @pytest.mark.asyncio
    async def test_create_prompt(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test creating a new prompt."""
        prompt = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="How do you know John?",
            entity_id="urn:continuum:entity:123",
            entity_type="person",
            entity_name="John Doe",
            context="Found in your email",
        )
        await db_session.commit()

        assert prompt.id is not None
        assert prompt.user_id == test_user.id
        assert prompt.prompt_type == "relationship"
        assert prompt.question == "How do you know John?"
        assert prompt.status == "pending"
        assert prompt.entity_name == "John Doe"

    @pytest.mark.asyncio
    async def test_create_prompt_with_options(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test creating a prompt with custom options."""
        options = [
            {"value": "yes", "label": "Yes"},
            {"value": "no", "label": "No"},
        ]

        prompt = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Is this correct?",
            options=options,
        )
        await db_session.commit()

        assert prompt.options == options

    @pytest.mark.asyncio
    async def test_create_prompt_from_template(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test creating a prompt using predefined templates."""
        prompt = await prompt_service.create_prompt_from_template(
            user_id=test_user.id,
            prompt_type="relationship",
            entity_id="urn:continuum:entity:456",
            entity_type="person",
            entity_name="Jane Smith",
        )
        await db_session.commit()

        assert "Jane Smith" in prompt.question
        assert prompt.options == PROMPT_TEMPLATES["relationship"]["options"]

    @pytest.mark.asyncio
    async def test_get_pending_prompts(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test retrieving pending prompts."""
        # Create multiple prompts with different priorities
        for i in range(5):
            await prompt_service.create_prompt(
                user_id=test_user.id,
                prompt_type="confirmation",
                question=f"Question {i}?",
                priority=i,
            )
        await db_session.commit()

        prompts = await prompt_service.get_pending_prompts(
            user_id=test_user.id,
            limit=3,
        )

        # Should return 3 prompts ordered by priority (highest first)
        assert len(prompts) == 3
        assert prompts[0].priority == 4  # Highest priority first
        assert prompts[1].priority == 3
        assert prompts[2].priority == 2

    @pytest.mark.asyncio
    async def test_get_pending_prompts_filters_by_type(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test filtering pending prompts by type."""
        await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="Relationship question?",
        )
        await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Confirmation question?",
        )
        await db_session.commit()

        prompts = await prompt_service.get_pending_prompts(
            user_id=test_user.id,
            prompt_type="relationship",
        )

        assert len(prompts) == 1
        assert prompts[0].prompt_type == "relationship"

    @pytest.mark.asyncio
    async def test_get_pending_prompts_respects_show_after(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test that prompts with future show_after are not returned."""
        # Create a prompt that should show now
        await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Show now?",
        )

        # Create a prompt and then skip it
        skipped = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Show later?",
        )
        await prompt_service.skip_prompt(
            prompt_id=skipped.id,
            user_id=test_user.id,
            show_after_hours=24,
        )
        await db_session.commit()

        prompts = await prompt_service.get_pending_prompts(user_id=test_user.id)

        # Only the non-skipped prompt should show
        assert len(prompts) == 1
        assert prompts[0].question == "Show now?"

    @pytest.mark.asyncio
    async def test_respond_to_prompt(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test responding to a prompt."""
        prompt = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="How do you know them?",
        )
        await db_session.commit()

        updated = await prompt_service.respond_to_prompt(
            prompt_id=prompt.id,
            user_id=test_user.id,
            answer="colleague",
        )
        await db_session.commit()

        assert updated.status == "answered"
        assert updated.answer == "colleague"
        assert updated.answered_at is not None

    @pytest.mark.asyncio
    async def test_respond_to_prompt_with_custom_input(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test responding to a prompt with custom input."""
        prompt = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="How do you know them?",
            allow_custom=True,
        )
        await db_session.commit()

        updated = await prompt_service.respond_to_prompt(
            prompt_id=prompt.id,
            user_id=test_user.id,
            answer="other",
            custom_input="My neighbor",
        )
        await db_session.commit()

        assert updated.answer == "other"
        assert updated.custom_input == "My neighbor"

    @pytest.mark.asyncio
    async def test_skip_prompt(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test skipping a prompt."""
        prompt = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Skip me?",
        )
        await db_session.commit()

        updated = await prompt_service.skip_prompt(
            prompt_id=prompt.id,
            user_id=test_user.id,
            show_after_hours=48,
        )
        await db_session.commit()

        assert updated.show_after is not None
        # Show after should be approximately 48 hours from now
        expected = datetime.now(timezone.utc) + timedelta(hours=48)
        assert abs((updated.show_after - expected).total_seconds()) < 5

    @pytest.mark.asyncio
    async def test_dismiss_prompt(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test dismissing a prompt permanently."""
        prompt = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Dismiss me?",
        )
        await db_session.commit()

        updated = await prompt_service.dismiss_prompt(
            prompt_id=prompt.id,
            user_id=test_user.id,
        )
        await db_session.commit()

        assert updated.status == "dismissed"
        assert updated.answered_at is not None

    @pytest.mark.asyncio
    async def test_get_prompt_stats(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test getting prompt statistics."""
        # Create various prompts
        for _ in range(3):
            await prompt_service.create_prompt(
                user_id=test_user.id,
                prompt_type="relationship",
                question="Pending?",
            )

        answered = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Answered?",
        )
        await prompt_service.respond_to_prompt(
            prompt_id=answered.id,
            user_id=test_user.id,
            answer="yes",
        )

        dismissed = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="significance",
            question="Dismissed?",
        )
        await prompt_service.dismiss_prompt(
            prompt_id=dismissed.id,
            user_id=test_user.id,
        )
        await db_session.commit()

        stats = await prompt_service.get_prompt_stats(test_user.id)

        assert stats["total_pending"] == 3
        assert stats["total_answered"] == 1
        assert stats["total_dismissed"] == 1
        assert stats["by_type"]["relationship"] == 3

    @pytest.mark.asyncio
    async def test_has_existing_prompt(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test checking for existing prompts."""
        entity_id = "urn:continuum:entity:123"

        # No prompt yet
        exists = await prompt_service.has_existing_prompt(
            user_id=test_user.id,
            entity_id=entity_id,
            prompt_type="relationship",
        )
        assert exists is False

        # Create a prompt
        await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="How do you know them?",
            entity_id=entity_id,
        )
        await db_session.commit()

        # Now it should exist
        exists = await prompt_service.has_existing_prompt(
            user_id=test_user.id,
            entity_id=entity_id,
            prompt_type="relationship",
        )
        assert exists is True

        # Different type should not exist
        exists = await prompt_service.has_existing_prompt(
            user_id=test_user.id,
            entity_id=entity_id,
            prompt_type="confirmation",
        )
        assert exists is False

    @pytest.mark.asyncio
    async def test_get_prompt_by_id(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test getting a prompt by ID."""
        prompt = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Find me?",
        )
        await db_session.commit()

        found = await prompt_service.get_prompt_by_id(
            prompt_id=prompt.id,
            user_id=test_user.id,
        )

        assert found is not None
        assert found.id == prompt.id

    @pytest.mark.asyncio
    async def test_get_prompt_by_id_wrong_user(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test that prompts cannot be accessed by wrong user."""
        prompt = await prompt_service.create_prompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Not yours?",
        )
        await db_session.commit()

        # Try to access with different user
        other_user_id = uuid4()
        found = await prompt_service.get_prompt_by_id(
            prompt_id=prompt.id,
            user_id=other_user_id,
        )

        assert found is None

    @pytest.mark.asyncio
    async def test_respond_to_nonexistent_prompt(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
    ):
        """Test responding to a non-existent prompt."""
        result = await prompt_service.respond_to_prompt(
            prompt_id=uuid4(),
            user_id=test_user.id,
            answer="yes",
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_invalid_prompt_type_in_template(
        self,
        prompt_service: PromptQueueService,
        test_user: User,
    ):
        """Test that invalid prompt types raise an error."""
        with pytest.raises(ValueError, match="Unknown prompt type"):
            await prompt_service.create_prompt_from_template(
                user_id=test_user.id,
                prompt_type="invalid_type",
                entity_id="urn:test",
                entity_type="person",
                entity_name="Test",
            )
