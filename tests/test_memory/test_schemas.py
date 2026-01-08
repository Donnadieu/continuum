"""Tests for memory schemas following the Continuum Technical Spec v3.

Tests cover:
- URN generation and parsing
- CanonicalRecord base class serialization
- RefLink and EvidenceRefLink
- All schema types: ClaimRecord, EvidenceRecord, DecisionRecord,
  NarrativeRecord, PreferenceRecord, ReasoningRecord, SemanticRecord
- Validation edge cases
"""

import json
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.memory.schemas import (
    SCHEMA_CONTEXT,
    CanonicalRecord,
    ClaimRecord,
    DecisionRecord,
    DecisionPatternRecord,
    EvidenceRecord,
    EvidenceRefLink,
    PreferenceRecord,
    CoreValueRecord,
    RefLink,
    VerificationStatus,
    create_urn,
    extract_id_from_urn,
    SemanticKnowledgeRecord,
    KnowledgeDomainRecord,
    AutobiographicalNarrativeRecord,
    NarrativeChapterRecord,
    ReasoningPatternRecord,
    CommunicationProfileRecord,
)


# ==============================================================================
# URN Generation and Parsing Tests
# ==============================================================================

class TestCreateUrn:
    """Tests for the create_urn function."""

    def test_create_urn_with_uuid(self):
        """Test URN creation with UUID objects."""
        user_id = uuid4()
        record_id = uuid4()
        urn = create_urn("evidence", user_id, record_id)

        assert urn.startswith("urn:continuum:evidence:")
        assert str(user_id) in urn
        assert str(record_id) in urn

    def test_create_urn_with_string_ids(self):
        """Test URN creation with string IDs."""
        user_id = "user-123"
        record_id = "record-456"
        urn = create_urn("claim", user_id, record_id)

        assert urn == "urn:continuum:claim:user-123:record-456"

    def test_create_urn_without_record_id_generates_new(self):
        """Test that URN creation without record_id generates a new ID."""
        user_id = "user-123"
        urn1 = create_urn("evidence", user_id)
        urn2 = create_urn("evidence", user_id)

        # Both should have proper format but different record IDs
        assert urn1.startswith("urn:continuum:evidence:user-123:")
        assert urn2.startswith("urn:continuum:evidence:user-123:")
        assert urn1 != urn2

    def test_create_urn_lowercases_record_type(self):
        """Test that record type is lowercased in URN."""
        urn = create_urn("EvidenceRecord", "user-123", "record-456")
        assert "evidencerecord" in urn

    def test_create_urn_preserves_user_id_format(self):
        """Test that user_id format is preserved."""
        user_id = "ABC-123-XYZ"
        urn = create_urn("claim", user_id, "rec-1")
        assert "ABC-123-XYZ" in urn


class TestExtractIdFromUrn:
    """Tests for the extract_id_from_urn function."""

    def test_extract_valid_urn(self):
        """Test extraction from a valid URN."""
        urn = "urn:continuum:evidence:user-123:record-456"
        result = extract_id_from_urn(urn)

        assert result is not None
        record_type, user_id, record_id = result
        assert record_type == "evidence"
        assert user_id == "user-123"
        assert record_id == "record-456"

    def test_extract_urn_with_uuid(self):
        """Test extraction from URN with UUIDs."""
        user_uuid = str(uuid4())
        record_uuid = str(uuid4())
        urn = f"urn:continuum:claim:{user_uuid}:{record_uuid}"
        result = extract_id_from_urn(urn)

        assert result is not None
        record_type, user_id, record_id = result
        assert record_type == "claim"
        assert user_id == user_uuid
        assert record_id == record_uuid

    def test_extract_invalid_urn_returns_none(self):
        """Test that invalid URN returns None."""
        assert extract_id_from_urn("invalid") is None
        assert extract_id_from_urn("urn:other:format") is None
        assert extract_id_from_urn("") is None

    def test_extract_none_urn_returns_none(self):
        """Test that None input returns None."""
        assert extract_id_from_urn(None) is None

    def test_extract_urn_backwards_compatibility(self):
        """Test backwards compatibility with old URN format (no user_id)."""
        urn = "urn:continuum:evidence:record-456"
        result = extract_id_from_urn(urn)

        assert result is not None
        record_type, user_id, record_id = result
        assert record_type == "evidence"
        assert user_id == ""  # Empty for old format
        assert record_id == "record-456"


# ==============================================================================
# RefLink and EvidenceRefLink Tests
# ==============================================================================

class TestRefLink:
    """Tests for RefLink schema."""

    def test_reflink_creation_with_alias(self):
        """Test RefLink creation using @id alias."""
        ref = RefLink(**{"@id": "urn:continuum:claim:user:123"})
        assert ref.id == "urn:continuum:claim:user:123"

    def test_reflink_creation_with_id(self):
        """Test RefLink creation using id field."""
        ref = RefLink(id="urn:continuum:claim:user:123")
        assert ref.id == "urn:continuum:claim:user:123"

    def test_reflink_with_confidence(self):
        """Test RefLink with confidence score."""
        ref = RefLink(id="urn:test", confidence=0.85)
        assert ref.confidence == 0.85

    def test_reflink_confidence_validation_min(self):
        """Test that confidence below 0 is rejected."""
        with pytest.raises(ValidationError):
            RefLink(id="urn:test", confidence=-0.1)

    def test_reflink_confidence_validation_max(self):
        """Test that confidence above 1 is rejected."""
        with pytest.raises(ValidationError):
            RefLink(id="urn:test", confidence=1.5)

    def test_reflink_with_role(self):
        """Test RefLink with role context."""
        ref = RefLink(id="urn:test", role="supporting_evidence")
        assert ref.role == "supporting_evidence"

    def test_reflink_hash(self):
        """Test RefLink hash for set membership."""
        ref1 = RefLink(id="urn:test:1")
        ref2 = RefLink(id="urn:test:1")
        ref3 = RefLink(id="urn:test:2")

        assert hash(ref1) == hash(ref2)
        assert {ref1, ref2} == {ref1}
        assert ref1 != ref3


class TestEvidenceRefLink:
    """Tests for EvidenceRefLink schema."""

    def test_evidence_reflink_creation(self):
        """Test EvidenceRefLink creation with type."""
        ref = EvidenceRefLink(
            **{
                "@id": "urn:continuum:evidence:user:123",
                "@type": "EvidenceRecord"
            }
        )
        assert ref.id == "urn:continuum:evidence:user:123"
        assert ref.type == "EvidenceRecord"

    def test_evidence_reflink_with_id_and_type(self):
        """Test EvidenceRefLink using field names."""
        ref = EvidenceRefLink(id="urn:test", type="ClaimRecord")
        assert ref.id == "urn:test"
        assert ref.type == "ClaimRecord"

    def test_evidence_reflink_hash_includes_type(self):
        """Test EvidenceRefLink hash includes type."""
        ref1 = EvidenceRefLink(id="urn:test", type="EvidenceRecord")
        ref2 = EvidenceRefLink(id="urn:test", type="EvidenceRecord")
        ref3 = EvidenceRefLink(id="urn:test", type="ClaimRecord")

        assert hash(ref1) == hash(ref2)
        assert hash(ref1) != hash(ref3)


# ==============================================================================
# CanonicalRecord Base Tests
# ==============================================================================

class TestCanonicalRecord:
    """Tests for CanonicalRecord base class."""

    @pytest.fixture
    def user_id(self) -> str:
        """Create a test user ID."""
        return str(uuid4())

    def test_canonical_record_creation(self, user_id):
        """Test basic CanonicalRecord creation."""
        record = CanonicalRecord(user_id=user_id)

        assert record.user_id == user_id
        assert record.context == SCHEMA_CONTEXT
        assert record.type_name == "CanonicalRecord"
        assert record.version == 1

    def test_canonical_record_auto_generates_id(self, user_id):
        """Test that CanonicalRecord auto-generates URN ID."""
        record = CanonicalRecord(user_id=user_id)

        assert record.id.startswith("urn:continuum:record:")

    def test_canonical_record_timestamps(self, user_id):
        """Test that timestamps are set automatically."""
        record = CanonicalRecord(user_id=user_id)

        assert record.created_at is not None
        assert record.updated_at is not None
        assert isinstance(record.created_at, datetime)
        assert isinstance(record.updated_at, datetime)

    def test_canonical_record_serialization_to_json(self, user_id):
        """Test JSON-LD serialization."""
        record = CanonicalRecord(user_id=user_id)
        json_str = record.model_dump_json(by_alias=True)
        data = json.loads(json_str)

        assert "@context" in data
        assert "@type" in data
        assert "@id" in data
        assert data["@context"] == SCHEMA_CONTEXT
        assert data["@type"] == "CanonicalRecord"

    def test_canonical_record_generate_id(self, user_id):
        """Test generate_id method."""
        record = CanonicalRecord(user_id=user_id)
        new_id = record.generate_id("evidence")

        assert new_id.startswith(f"urn:continuum:evidence:{user_id}:")

    def test_canonical_record_to_storage_path(self, user_id):
        """Test storage path generation."""
        record_id = uuid4().hex
        urn = f"urn:continuum:evidence:{user_id}:{record_id}"
        record = CanonicalRecord(id=urn, user_id=user_id)
        record.type_name = "EvidenceRecord"

        path = record.to_storage_path()

        assert user_id in path
        assert record_id in path
        assert path.endswith(".json")

    def test_canonical_record_to_storage_path_fallback(self, user_id):
        """Test storage path fallback for invalid URN."""
        record = CanonicalRecord(user_id=user_id)
        record.id = "invalid-urn"

        path = record.to_storage_path()

        assert user_id in path
        assert path.endswith(".json")

    def test_canonical_record_version_validation(self, user_id):
        """Test that version must be >= 1."""
        with pytest.raises(ValidationError):
            CanonicalRecord(user_id=user_id, version=0)


# ==============================================================================
# EvidenceRecord Tests
# ==============================================================================

class TestEvidenceRecord:
    """Tests for EvidenceRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_evidence_record_creation(self, user_id):
        """Test basic EvidenceRecord creation."""
        record = EvidenceRecord(
            user_id=user_id,
            source_type="email",
            source_integration="gmail",
            source_id="msg-123",
        )

        assert record.user_id == user_id
        assert record.source_type == "email"
        assert record.source_integration == "gmail"
        assert record.source_id == "msg-123"
        assert record.type_name == "EvidenceRecord"

    def test_evidence_record_factory_method(self, user_id):
        """Test EvidenceRecord.create factory method."""
        record = EvidenceRecord.create(
            user_id=user_id,
            source_type="calendar",
            source_integration="google_calendar",
            source_id="event-456",
            extracted_text="Meeting with John",
            occurred_at=datetime.now(timezone.utc),
            metadata={"participants": ["john@example.com"]},
        )

        assert record.user_id == user_id
        assert record.source_type == "calendar"
        assert record.id.startswith(f"urn:continuum:evidence:{user_id}:")
        assert record.extracted_text == "Meeting with John"
        assert record.metadata["participants"] == ["john@example.com"]

    def test_evidence_record_optional_fields(self, user_id):
        """Test EvidenceRecord with optional fields."""
        record = EvidenceRecord(
            user_id=user_id,
            source_type="note",
            source_integration="manual",
            source_id="note-1",
        )

        assert record.raw_data_ref is None
        assert record.extracted_text is None
        assert record.occurred_at is None
        assert record.metadata == {}

    def test_evidence_record_json_serialization(self, user_id):
        """Test EvidenceRecord JSON-LD serialization."""
        record = EvidenceRecord.create(
            user_id=user_id,
            source_type="email",
            source_integration="gmail",
            source_id="msg-123",
        )
        json_str = record.model_dump_json(by_alias=True)
        data = json.loads(json_str)

        assert data["@type"] == "EvidenceRecord"
        assert data["source_type"] == "email"


# ==============================================================================
# ClaimRecord Tests
# ==============================================================================

class TestClaimRecord:
    """Tests for ClaimRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_claim_record_creation(self, user_id):
        """Test basic ClaimRecord creation."""
        record = ClaimRecord(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text="John works at Acme Corp",
            confidence=0.85,
        )

        assert record.claim_type == "fact"
        assert record.subject_type == "person"
        assert record.claim_text == "John works at Acme Corp"
        assert record.confidence == 0.85
        assert record.verification_status == VerificationStatus.UNVERIFIED

    def test_claim_record_factory_method(self, user_id):
        """Test ClaimRecord.create factory method."""
        evidence_ref = EvidenceRefLink(
            id="urn:continuum:evidence:user:123",
            type="EvidenceRecord"
        )
        record = ClaimRecord.create(
            user_id=user_id,
            claim_type="relationship",
            subject_type="person",
            claim_text="John knows Sarah",
            confidence=0.7,
            evidence=[evidence_ref],
        )

        assert record.id.startswith(f"urn:continuum:claim:{user_id}:")
        assert len(record.evidence) == 1
        assert record.evidence[0].type == "EvidenceRecord"

    def test_claim_record_confidence_validation(self, user_id):
        """Test confidence score validation."""
        with pytest.raises(ValidationError):
            ClaimRecord(
                user_id=user_id,
                claim_type="fact",
                subject_type="person",
                claim_text="Test",
                confidence=1.5,  # Invalid
            )

    def test_claim_record_add_evidence(self, user_id):
        """Test add_evidence method."""
        record = ClaimRecord(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text="Test claim",
            confidence=0.8,
        )

        record.add_evidence("urn:continuum:evidence:user:123", "EvidenceRecord")

        assert len(record.evidence) == 1
        assert record.evidence[0].id == "urn:continuum:evidence:user:123"

    def test_claim_record_add_evidence_no_duplicates(self, user_id):
        """Test that duplicate evidence is not added."""
        record = ClaimRecord(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text="Test claim",
            confidence=0.8,
        )

        record.add_evidence("urn:test", "EvidenceRecord")
        record.add_evidence("urn:test", "EvidenceRecord")

        assert len(record.evidence) == 1

    def test_claim_record_verify(self, user_id):
        """Test verify method."""
        record = ClaimRecord(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text="Test",
            confidence=0.8,
        )

        record.verify(verified_by="user")

        assert record.verification_status == VerificationStatus.VERIFIED
        assert record.verified_by == "user"
        assert record.verified_at is not None

    def test_claim_record_contradict(self, user_id):
        """Test contradict method."""
        record = ClaimRecord(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text="Test",
            confidence=0.8,
        )

        record.contradict(verified_by="system")

        assert record.verification_status == VerificationStatus.CONTRADICTED
        assert record.verified_by == "system"


class TestVerificationStatus:
    """Tests for VerificationStatus enum."""

    def test_verification_status_values(self):
        """Test all verification status values."""
        assert VerificationStatus.UNVERIFIED.value == "unverified"
        assert VerificationStatus.PENDING.value == "pending"
        assert VerificationStatus.VERIFIED.value == "verified"
        assert VerificationStatus.CONTRADICTED.value == "contradicted"
        assert VerificationStatus.DEPRECATED.value == "deprecated"


# ==============================================================================
# PreferenceRecord and CoreValueRecord Tests
# ==============================================================================

class TestPreferenceRecord:
    """Tests for PreferenceRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_preference_record_creation(self, user_id):
        """Test basic PreferenceRecord creation."""
        record = PreferenceRecord(
            user_id=user_id,
            preference_type="like",
            category="food",
            subject="Italian cuisine",
            description="Enjoys pasta and pizza",
            strength="strong",
            confidence=0.9,
            source_type="stated",
            is_verified=True,
        )

        assert record.preference_type == "like"
        assert record.category == "food"
        assert record.subject == "Italian cuisine"
        assert record.confidence == 0.9
        assert record.is_verified is True

    def test_preference_record_defaults(self, user_id):
        """Test PreferenceRecord default values."""
        record = PreferenceRecord(
            user_id=user_id,
            preference_type="dislike",
            category="communication",
            subject="long meetings",
            description="Prefers brief meetings",
            strength="moderate",
            confidence=0.7,
            source_type="inferred",
            is_verified=False,
        )

        assert record.last_accessed_at is None
        assert record.access_count == 0
        assert record.claims == []
        assert record.evidence == []
        assert record.embedding is None


class TestCoreValueRecord:
    """Tests for CoreValueRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_core_value_record_creation(self, user_id):
        """Test basic CoreValueRecord creation."""
        record = CoreValueRecord(
            user_id=user_id,
            value_name="honesty",
            description="Values truthfulness in all interactions",
            priority_rank=1,
            confidence=0.95,
            source_type="stated",
            is_verified=True,
        )

        assert record.value_name == "honesty"
        assert record.priority_rank == 1
        assert record.confidence == 0.95


# ==============================================================================
# SemanticKnowledgeRecord and KnowledgeDomainRecord Tests
# ==============================================================================

class TestSemanticKnowledgeRecord:
    """Tests for SemanticKnowledgeRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_semantic_knowledge_creation(self, user_id):
        """Test basic SemanticKnowledgeRecord creation."""
        record = SemanticKnowledgeRecord(
            user_id=user_id,
            domain="technology",
            topic="Python",
            fact="Python uses indentation for block scoping",
            fact_type="rule",
            confidence=0.95,
            source_type="learned",
            is_verified=True,
        )

        assert record.domain == "technology"
        assert record.topic == "Python"
        assert record.fact_type == "rule"
        assert record.confidence == 0.95


class TestKnowledgeDomainRecord:
    """Tests for KnowledgeDomainRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_knowledge_domain_creation(self, user_id):
        """Test basic KnowledgeDomainRecord creation."""
        now = datetime.utcnow()
        record = KnowledgeDomainRecord(
            user_id=user_id,
            domain_name="technology",
            description="Technical knowledge and skills",
            expertise_level="proficient",
            knowledge_count=42,
            first_learned=now,
            last_updated=now,
            confidence=0.85,
        )

        assert record.domain_name == "technology"
        assert record.expertise_level == "proficient"
        assert record.knowledge_count == 42


# ==============================================================================
# NarrativeRecord Tests
# ==============================================================================

class TestAutobiographicalNarrativeRecord:
    """Tests for AutobiographicalNarrativeRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_narrative_record_creation(self, user_id):
        """Test basic AutobiographicalNarrativeRecord creation."""
        now = datetime.utcnow()
        record = AutobiographicalNarrativeRecord(
            user_id=user_id,
            version=1,
            identity_summary="Software engineer passionate about AI",
            current_focus="Building personal knowledge systems",
            aspirations="Create impactful AI tools",
            challenges="Balancing work and learning",
            is_current=True,
            generated_at=now,
            source_data_cutoff=now,
            confidence=0.8,
        )

        assert record.version == 1
        assert record.is_current is True
        assert record.identity_summary == "Software engineer passionate about AI"


class TestNarrativeChapterRecord:
    """Tests for NarrativeChapterRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_narrative_chapter_creation(self, user_id):
        """Test basic NarrativeChapterRecord creation."""
        narrative_ref = RefLink(id="urn:continuum:narrative:user:123")
        now = datetime.utcnow()
        record = NarrativeChapterRecord(
            user_id=user_id,
            narrative_ref=narrative_ref,
            chapter_name="Early Career",
            time_period="2015-2018",
            start_date=now,
            summary="First years in software development",
            lessons="Learned importance of testing",
            order_index=1,
        )

        assert record.chapter_name == "Early Career"
        assert record.order_index == 1
        assert record.end_date is None


# ==============================================================================
# ReasoningRecord Tests
# ==============================================================================

class TestReasoningPatternRecord:
    """Tests for ReasoningPatternRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_reasoning_pattern_creation(self, user_id):
        """Test basic ReasoningPatternRecord creation."""
        now = datetime.utcnow()
        record = ReasoningPatternRecord(
            user_id=user_id,
            pattern_type="problem_solving",
            pattern_name="Divide and Conquer",
            description="Breaks problems into smaller parts",
            examples=["Code refactoring", "Project planning"],
            confidence=0.85,
            source_type="observed",
            is_verified=False,
            first_observed=now,
            last_observed=now,
            occurrence_count=5,
        )

        assert record.pattern_type == "problem_solving"
        assert record.pattern_name == "Divide and Conquer"
        assert len(record.examples) == 2
        assert record.occurrence_count == 5

    def test_reasoning_pattern_occurrence_validation(self, user_id):
        """Test that occurrence_count must be >= 1."""
        now = datetime.utcnow()
        with pytest.raises(ValidationError):
            ReasoningPatternRecord(
                user_id=user_id,
                pattern_type="problem_solving",
                pattern_name="Test",
                description="Test",
                confidence=0.5,
                source_type="observed",
                first_observed=now,
                last_observed=now,
                occurrence_count=0,
            )


class TestCommunicationProfileRecord:
    """Tests for CommunicationProfileRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_communication_profile_creation(self, user_id):
        """Test basic CommunicationProfileRecord creation."""
        record = CommunicationProfileRecord(
            user_id=user_id,
            formality_level="adaptive",
            directness="balanced",
            detail_preference="context_dependent",
            tone=["professional", "warm"],
            vocabulary_level="advanced",
            preferred_channels=["email", "chat"],
            response_speed="thoughtful",
            confidence=0.8,
            is_verified=True,
        )

        assert record.formality_level == "adaptive"
        assert record.directness == "balanced"
        assert len(record.tone) == 2
        assert "email" in record.preferred_channels


# ==============================================================================
# DecisionRecord Tests
# ==============================================================================

class TestDecisionRecord:
    """Tests for DecisionRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_decision_record_creation(self, user_id):
        """Test basic DecisionRecord creation."""
        now = datetime.utcnow()
        record = DecisionRecord(
            user_id=user_id,
            decision_date=now,
            domain="career",
            summary="Changed jobs to join startup",
            context="Opportunity for growth",
            decision_made="Accepted offer at startup",
            reasoning="Better learning opportunities",
            significance="major",
            confidence=0.9,
            source_type="stated",
            is_verified=True,
        )

        assert record.domain == "career"
        assert record.summary == "Changed jobs to join startup"
        assert record.significance == "major"

    def test_decision_record_optional_fields(self, user_id):
        """Test DecisionRecord with optional fields."""
        now = datetime.utcnow()
        record = DecisionRecord(
            user_id=user_id,
            decision_date=now,
            domain="personal",
            summary="Test decision",
            context="Test context",
            decision_made="Test choice",
            reasoning="Test reasoning",
            significance="minor",
            confidence=0.7,
            source_type="inferred",
            is_verified=False,
        )

        assert record.outcome is None
        assert record.outcome_evaluation is None
        assert record.lessons_learned is None


class TestDecisionPatternRecord:
    """Tests for DecisionPatternRecord schema."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_decision_pattern_creation(self, user_id):
        """Test basic DecisionPatternRecord creation."""
        now = datetime.utcnow()
        record = DecisionPatternRecord(
            user_id=user_id,
            domain="career",
            pattern_name="Risk-taking for growth",
            pattern_description="Tends to take calculated risks for growth",
            confidence=0.75,
            first_observed=now,
            last_observed=now,
            occurrence_count=3,
        )

        assert record.domain == "career"
        assert record.pattern_name == "Risk-taking for growth"
        assert record.occurrence_count == 3


# ==============================================================================
# Edge Cases and Validation Tests
# ==============================================================================

class TestValidationEdgeCases:
    """Tests for validation edge cases across all schemas."""

    @pytest.fixture
    def user_id(self) -> str:
        return str(uuid4())

    def test_confidence_boundary_zero(self, user_id):
        """Test confidence score at lower boundary (0.0)."""
        record = ClaimRecord(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text="Test",
            confidence=0.0,
        )
        assert record.confidence == 0.0

    def test_confidence_boundary_one(self, user_id):
        """Test confidence score at upper boundary (1.0)."""
        record = ClaimRecord(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text="Test",
            confidence=1.0,
        )
        assert record.confidence == 1.0

    def test_empty_string_user_id(self):
        """Test that empty string user_id is accepted (validation happens elsewhere)."""
        # Pydantic allows empty strings; business logic should validate
        record = CanonicalRecord(user_id="")
        assert record.user_id == ""

    def test_special_characters_in_ids(self, user_id):
        """Test handling of special characters in IDs."""
        record = EvidenceRecord(
            user_id=user_id,
            source_type="email",
            source_integration="gmail",
            source_id="msg-with-special-chars-!@#$%",
        )
        assert "!@#$%" in record.source_id

    def test_long_text_fields(self, user_id):
        """Test handling of very long text content."""
        long_text = "a" * 10000
        record = EvidenceRecord(
            user_id=user_id,
            source_type="document",
            source_integration="notion",
            source_id="doc-1",
            extracted_text=long_text,
        )
        assert len(record.extracted_text) == 10000

    def test_unicode_in_text_fields(self, user_id):
        """Test handling of unicode characters."""
        record = ClaimRecord(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text="User speaks Japanese: konnichiwa",
            confidence=0.8,
        )
        assert "konnichiwa" in record.claim_text

    def test_nested_metadata_serialization(self, user_id):
        """Test that nested metadata serializes correctly."""
        record = EvidenceRecord(
            user_id=user_id,
            source_type="email",
            source_integration="gmail",
            source_id="msg-1",
            metadata={
                "headers": {
                    "from": "sender@example.com",
                    "to": ["recipient@example.com"],
                },
                "attachments": [
                    {"name": "file.pdf", "size": 1024}
                ],
            },
        )

        json_str = record.model_dump_json()
        data = json.loads(json_str)

        assert data["metadata"]["headers"]["from"] == "sender@example.com"
        assert len(data["metadata"]["attachments"]) == 1
