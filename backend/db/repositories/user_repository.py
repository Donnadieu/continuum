"""User repository for database operations."""

from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.user import User
from backend.db.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Repository for User model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(User, session)

    async def get_by_email(self, email: str) -> Optional[User]:
        """Get a user by email address."""
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def create_user(
        self,
        user_id: UUID,
        email: str,
        display_name: Optional[str] = None,
    ) -> User:
        """Create a new user with the given ID (from Supabase Auth).

        Args:
            user_id: The UUID from Supabase Auth
            email: User's email address
            display_name: Optional display name

        Returns:
            The created User instance
        """
        user = User(
            id=user_id,
            email=email,
            display_name=display_name,
        )
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user

    async def mark_onboarding_complete(self, user: User) -> User:
        """Mark onboarding as complete for a user.

        Args:
            user: The User instance to update

        Returns:
            The updated User instance
        """
        from datetime import datetime, timezone

        user.onboarding_completed_at = datetime.now(timezone.utc)
        await self.session.flush()
        await self.session.refresh(user)
        return user

    async def is_onboarding_complete(self, user: User) -> bool:
        """Check if a user has completed onboarding.

        Args:
            user: The User instance to check

        Returns:
            True if onboarding is complete, False otherwise
        """
        return user.onboarding_completed_at is not None

    async def update_profile(
        self,
        user_id: UUID,
        profession: Optional[str] = None,
        location: Optional[str] = None,
        about: Optional[str] = None,
        display_name: Optional[str] = None,
    ) -> Optional[User]:
        """Update a user's profile fields.

        Only updates fields that are provided (not None).

        Args:
            user_id: The user's UUID
            profession: User's profession/job
            location: User's location
            about: About text
            display_name: Display name

        Returns:
            The updated User instance, or None if user not found
        """
        user = await self.get_by_id(user_id)
        if not user:
            return None

        if profession is not None:
            user.profession = profession
        if location is not None:
            user.location = location
        if about is not None:
            user.about = about
        if display_name is not None:
            user.display_name = display_name

        await self.session.flush()
        await self.session.refresh(user)
        return user
