"""Tests for cognitive memory database models.

Tests for the new memory layer models:
- Preference, CoreValue
- SemanticKnowledge, KnowledgeDomain
- Decision, DecisionPattern
- ReasoningPattern, CommunicationProfile
- AutobiographicalNarrative, NarrativeChapter
"""

from datetime import datetime
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.db.models.base import Base
from backend.db.models.user import User
from backend.db.models.preference import Preference, CoreValue
from backend.db.models.semantic import SemanticKnowledge, KnowledgeDomain
from backend.db.models.decision import Decision, DecisionPattern
from backend.db.models.reasoning import ReasoningPattern, CommunicationProfile
from backend.db.models.narrative import AutobiographicalNarrative, NarrativeChapter

# Test database URL - matches docker-compose.test.yml
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5433/continuum_test"


@pytest_asyncio.fixture
async def session():
    """Create a database session for each test with fresh tables."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    # Create session
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session
        await session.rollback()

    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture
async def user(session: AsyncSession) -> User:
    """Create a test user for model tests."""
    user = User(id=uuid4(), email="cognitive_test@example.com")
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


# =============================================================================
# Schema Tests - No database required
# =============================================================================

class TestPreferenceSchema:
    """Test Preference model schema definition."""

    def test_preference_has_required_columns(self):
        """Test Preference model has expected columns."""
        columns = [col.name for col in Preference.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "preference_type" in columns
        assert "category" in columns
        assert "subject" in columns
        assert "description" in columns
        assert "strength" in columns
        assert "confidence" in columns
        assert "source_type" in columns
        assert "is_verified" in columns

    def test_preference_has_user_foreign_key(self):
        """Test Preference model has foreign key to User."""
        fk_columns = [
            fk.target_fullname
            for col in Preference.__table__.columns
            for fk in col.foreign_keys
        ]
        assert "users.id" in fk_columns


class TestCoreValueSchema:
    """Test CoreValue model schema definition."""

    def test_core_value_has_required_columns(self):
        """Test CoreValue model has expected columns."""
        columns = [col.name for col in CoreValue.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "value_name" in columns
        assert "description" in columns
        assert "priority_rank" in columns
        assert "confidence" in columns
        assert "is_verified" in columns


class TestSemanticKnowledgeSchema:
    """Test SemanticKnowledge model schema definition."""

    def test_semantic_knowledge_has_required_columns(self):
        """Test SemanticKnowledge model has expected columns."""
        columns = [col.name for col in SemanticKnowledge.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "domain" in columns
        assert "topic" in columns
        assert "fact" in columns
        assert "fact_type" in columns
        assert "confidence" in columns
        assert "source_type" in columns


class TestKnowledgeDomainSchema:
    """Test KnowledgeDomain model schema definition."""

    def test_knowledge_domain_has_required_columns(self):
        """Test KnowledgeDomain model has expected columns."""
        columns = [col.name for col in KnowledgeDomain.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "domain_name" in columns
        assert "expertise_level" in columns
        assert "knowledge_count" in columns


class TestDecisionSchema:
    """Test Decision model schema definition."""

    def test_decision_has_required_columns(self):
        """Test Decision model has expected columns."""
        columns = [col.name for col in Decision.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "decision_date" in columns
        assert "domain" in columns
        assert "summary" in columns
        assert "context" in columns
        assert "decision_made" in columns
        assert "reasoning" in columns
        assert "significance" in columns
        assert "confidence" in columns


class TestDecisionPatternSchema:
    """Test DecisionPattern model schema definition."""

    def test_decision_pattern_has_required_columns(self):
        """Test DecisionPattern model has expected columns."""
        columns = [col.name for col in DecisionPattern.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "domain" in columns
        assert "pattern_name" in columns
        assert "pattern_description" in columns
        assert "confidence" in columns


class TestReasoningPatternSchema:
    """Test ReasoningPattern model schema definition."""

    def test_reasoning_pattern_has_required_columns(self):
        """Test ReasoningPattern model has expected columns."""
        columns = [col.name for col in ReasoningPattern.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "pattern_type" in columns
        assert "pattern_name" in columns
        assert "description" in columns
        assert "confidence" in columns


class TestCommunicationProfileSchema:
    """Test CommunicationProfile model schema definition."""

    def test_communication_profile_has_required_columns(self):
        """Test CommunicationProfile model has expected columns."""
        columns = [col.name for col in CommunicationProfile.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "formality_level" in columns
        assert "directness" in columns
        assert "detail_preference" in columns
        assert "vocabulary_level" in columns


class TestAutobiographicalNarrativeSchema:
    """Test AutobiographicalNarrative model schema definition."""

    def test_narrative_has_required_columns(self):
        """Test AutobiographicalNarrative model has expected columns."""
        columns = [col.name for col in AutobiographicalNarrative.__table__.columns]
        assert "id" in columns
        assert "user_id" in columns
        assert "version" in columns
        assert "identity_summary" in columns
        assert "is_current" in columns
        assert "confidence" in columns


class TestNarrativeChapterSchema:
    """Test NarrativeChapter model schema definition."""

    def test_narrative_chapter_has_required_columns(self):
        """Test NarrativeChapter model has expected columns."""
        columns = [col.name for col in NarrativeChapter.__table__.columns]
        assert "id" in columns
        assert "narrative_id" in columns
        assert "chapter_name" in columns
        assert "time_period" in columns
        assert "start_date" in columns
        assert "summary" in columns
        assert "order_index" in columns

    def test_narrative_chapter_no_redundant_user_id(self):
        """Test NarrativeChapter does NOT have redundant user_id column."""
        columns = [col.name for col in NarrativeChapter.__table__.columns]
        assert "user_id" not in columns, "user_id should be accessed via narrative.user_id"


# =============================================================================
# Database Integration Tests - Require PostgreSQL
# =============================================================================

@pytest.mark.asyncio
class TestPreferenceModel:
    """Test Preference model with database."""

    async def test_create_preference(self, session: AsyncSession, user: User):
        """Test creating a preference."""
        preference = Preference(
            id=uuid4(),
            user_id=user.id,
            preference_type="like",
            category="food",
            subject="Italian cuisine",
            description="Enjoys pasta and pizza",
            strength="strong",
            confidence=0.9,
            source_type="stated",
        )
        session.add(preference)
        await session.commit()
        await session.refresh(preference)

        assert preference.id is not None
        assert preference.preference_type == "like"
        assert preference.confidence == 0.9

    async def test_preference_repr(self, session: AsyncSession, user: User):
        """Test Preference string representation."""
        preference = Preference(
            id=uuid4(),
            user_id=user.id,
            preference_type="dislike",
            category="communication",
            subject="Phone calls",
            description="Prefers text over calls",
        )
        assert "dislike" in repr(preference)
        assert "Phone calls" in repr(preference)


@pytest.mark.asyncio
class TestCoreValueModel:
    """Test CoreValue model with database."""

    async def test_create_core_value(self, session: AsyncSession, user: User):
        """Test creating a core value."""
        value = CoreValue(
            id=uuid4(),
            user_id=user.id,
            value_name="honesty",
            description="Values truthfulness in all interactions",
            priority_rank=1,
            confidence=0.95,
        )
        session.add(value)
        await session.commit()
        await session.refresh(value)

        assert value.value_name == "honesty"
        assert value.priority_rank == 1


@pytest.mark.asyncio
class TestSemanticKnowledgeModel:
    """Test SemanticKnowledge model with database."""

    async def test_create_semantic_knowledge(self, session: AsyncSession, user: User):
        """Test creating semantic knowledge."""
        knowledge = SemanticKnowledge(
            id=uuid4(),
            user_id=user.id,
            domain="technology",
            topic="Python",
            fact="Python is a high-level programming language",
            fact_type="definition",
            confidence=1.0,
            source_type="stated",
        )
        session.add(knowledge)
        await session.commit()
        await session.refresh(knowledge)

        assert knowledge.domain == "technology"
        assert knowledge.topic == "Python"


@pytest.mark.asyncio
class TestDecisionModel:
    """Test Decision model with database."""

    async def test_create_decision(self, session: AsyncSession, user: User):
        """Test creating a decision record."""
        decision = Decision(
            id=uuid4(),
            user_id=user.id,
            decision_date=datetime.now(),
            domain="career",
            summary="Accepted new job offer",
            context="Received offer from tech company",
            decision_made="Accepted the position",
            reasoning="Better growth opportunities",
            significance="major",
            confidence=1.0,
            source_type="user_input",
        )
        session.add(decision)
        await session.commit()
        await session.refresh(decision)

        assert decision.domain == "career"
        assert decision.significance == "major"


@pytest.mark.asyncio
class TestReasoningPatternModel:
    """Test ReasoningPattern model with database."""

    async def test_create_reasoning_pattern(self, session: AsyncSession, user: User):
        """Test creating a reasoning pattern."""
        pattern = ReasoningPattern(
            id=uuid4(),
            user_id=user.id,
            pattern_type="problem_solving",
            pattern_name="Systematic approach",
            description="Breaks down problems into smaller parts",
            confidence=0.8,
            source_type="observed",
            first_observed=datetime.now(),
            last_observed=datetime.now(),
        )
        session.add(pattern)
        await session.commit()
        await session.refresh(pattern)

        assert pattern.pattern_type == "problem_solving"


@pytest.mark.asyncio
class TestCommunicationProfileModel:
    """Test CommunicationProfile model with database."""

    async def test_create_communication_profile(self, session: AsyncSession, user: User):
        """Test creating a communication profile."""
        profile = CommunicationProfile(
            id=uuid4(),
            user_id=user.id,
            formality_level="casual",
            directness="direct",
            detail_preference="summary",
            vocabulary_level="moderate",
            response_speed="quick",
            confidence=0.7,
        )
        session.add(profile)
        await session.commit()
        await session.refresh(profile)

        assert profile.formality_level == "casual"
        assert profile.directness == "direct"


@pytest.mark.asyncio
class TestAutobiographicalNarrativeModel:
    """Test AutobiographicalNarrative model with database."""

    async def test_create_narrative(self, session: AsyncSession, user: User):
        """Test creating an autobiographical narrative."""
        narrative = AutobiographicalNarrative(
            id=uuid4(),
            user_id=user.id,
            version=1,
            identity_summary="A software engineer passionate about AI",
            is_current=True,
            generated_at=datetime.now(),
            source_data_cutoff=datetime.now(),
            confidence=0.85,
        )
        session.add(narrative)
        await session.commit()
        await session.refresh(narrative)

        assert narrative.version == 1
        assert narrative.is_current is True

    async def test_narrative_with_chapter(self, session: AsyncSession, user: User):
        """Test creating narrative with chapters."""
        narrative = AutobiographicalNarrative(
            id=uuid4(),
            user_id=user.id,
            version=1,
            identity_summary="Test narrative",
            is_current=True,
            generated_at=datetime.now(),
            source_data_cutoff=datetime.now(),
        )
        session.add(narrative)
        await session.commit()

        chapter = NarrativeChapter(
            id=uuid4(),
            narrative_id=narrative.id,
            chapter_name="College Years",
            time_period="2015-2019",
            start_date=datetime(2015, 9, 1),
            end_date=datetime(2019, 5, 15),
            summary="Studied computer science",
            order_index=0,
        )
        session.add(chapter)
        await session.commit()
        await session.refresh(chapter)

        assert chapter.narrative_id == narrative.id
        assert chapter.chapter_name == "College Years"

    async def test_chapter_accesses_user_via_narrative(self, session: AsyncSession, user: User):
        """Test that chapter can access user through narrative relationship."""
        narrative = AutobiographicalNarrative(
            id=uuid4(),
            user_id=user.id,
            version=1,
            identity_summary="Test",
            is_current=True,
            generated_at=datetime.now(),
            source_data_cutoff=datetime.now(),
        )
        session.add(narrative)
        await session.commit()

        chapter = NarrativeChapter(
            id=uuid4(),
            narrative_id=narrative.id,
            chapter_name="Test Chapter",
            time_period="2020",
            start_date=datetime(2020, 1, 1),
            summary="Test summary",
            order_index=0,
        )
        session.add(chapter)
        await session.commit()

        # Refresh to load relationships
        await session.refresh(chapter)
        await session.refresh(narrative)

        # Access user via narrative
        assert narrative.user_id == user.id


@pytest.mark.asyncio
class TestUserRelationships:
    """Test User model relationships to cognitive memory models."""

    async def test_user_has_preferences_relationship(self, session: AsyncSession, user: User):
        """Test User can access preferences."""
        pref = Preference(
            id=uuid4(),
            user_id=user.id,
            preference_type="like",
            category="music",
            subject="Jazz",
            description="Enjoys jazz music",
        )
        session.add(pref)
        await session.commit()

        await session.refresh(user)
        # Relationship should exist
        assert hasattr(user, "preferences")

    async def test_user_has_decisions_relationship(self, session: AsyncSession, user: User):
        """Test User can access decisions."""
        decision = Decision(
            id=uuid4(),
            user_id=user.id,
            decision_date=datetime.now(),
            domain="personal",
            summary="Test decision",
            context="Test context",
            decision_made="Test",
            reasoning="Test reasoning",
            significance="minor",
            source_type="user_input",
        )
        session.add(decision)
        await session.commit()

        await session.refresh(user)
        assert hasattr(user, "decisions")
