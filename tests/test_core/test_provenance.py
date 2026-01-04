"""Tests for the provenance and evidence tracking system."""

from datetime import datetime
from uuid import uuid4

import pytest

from backend.core.provenance import (
    CONFIDENCE_WEIGHTS,
    ClaimType,
    Evidence,
    ExtractionMethod,
    VerifiedClaim,
    add_citations_to_response,
    calculate_confidence,
    enforce_provenance,
    format_citation,
    get_hedging_language,
    verify_claim,
)


# Fixtures
@pytest.fixture
def sample_evidence() -> Evidence:
    """Create sample evidence for testing."""
    return Evidence(
        id=uuid4(),
        claim_type=ClaimType.ENTITY_ATTRIBUTE,
        claim_id=uuid4(),
        claim_field="email",
        source_artifact_id=uuid4(),
        extraction_method=ExtractionMethod.DIRECT,
        extracted_text="john@example.com",
        confidence_score=0.9,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def sample_evidence_llm() -> Evidence:
    """Create sample LLM-extracted evidence."""
    return Evidence(
        id=uuid4(),
        claim_type=ClaimType.RELATIONSHIP,
        claim_id=uuid4(),
        claim_field=None,
        source_artifact_id=uuid4(),
        extraction_method=ExtractionMethod.LLM_EXTRACTION,
        extracted_text="Works at Acme Corp",
        confidence_score=0.7,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def sample_evidence_inference() -> Evidence:
    """Create sample inferred evidence."""
    return Evidence(
        id=uuid4(),
        claim_type=ClaimType.RELATIONSHIP,
        claim_id=uuid4(),
        claim_field=None,
        source_artifact_id=uuid4(),
        extraction_method=ExtractionMethod.INFERENCE,
        extracted_text="Likely knows Sarah based on email patterns",
        confidence_score=0.5,
        created_at=datetime.utcnow(),
    )


# Evidence validation tests
class TestEvidenceValidation:
    """Test Evidence dataclass validation."""

    def test_evidence_valid_confidence(self, sample_evidence: Evidence):
        """Test that valid confidence scores are accepted."""
        assert sample_evidence.confidence_score == 0.9

    def test_evidence_confidence_at_zero(self):
        """Test evidence with confidence score of 0."""
        evidence = Evidence(
            id=uuid4(),
            claim_type=ClaimType.FACT,
            claim_id=uuid4(),
            claim_field=None,
            source_artifact_id=uuid4(),
            extraction_method=ExtractionMethod.INFERENCE,
            extracted_text="Some text",
            confidence_score=0.0,
            created_at=datetime.utcnow(),
        )
        assert evidence.confidence_score == 0.0

    def test_evidence_confidence_at_one(self):
        """Test evidence with confidence score of 1."""
        evidence = Evidence(
            id=uuid4(),
            claim_type=ClaimType.FACT,
            claim_id=uuid4(),
            claim_field=None,
            source_artifact_id=uuid4(),
            extraction_method=ExtractionMethod.DIRECT,
            extracted_text="Direct quote",
            confidence_score=1.0,
            created_at=datetime.utcnow(),
        )
        assert evidence.confidence_score == 1.0

    def test_evidence_confidence_below_zero_raises(self):
        """Test that confidence score below 0 raises ValueError."""
        with pytest.raises(ValueError, match="Confidence score must be between 0 and 1"):
            Evidence(
                id=uuid4(),
                claim_type=ClaimType.FACT,
                claim_id=uuid4(),
                claim_field=None,
                source_artifact_id=uuid4(),
                extraction_method=ExtractionMethod.DIRECT,
                extracted_text="Text",
                confidence_score=-0.1,
                created_at=datetime.utcnow(),
            )

    def test_evidence_confidence_above_one_raises(self):
        """Test that confidence score above 1 raises ValueError."""
        with pytest.raises(ValueError, match="Confidence score must be between 0 and 1"):
            Evidence(
                id=uuid4(),
                claim_type=ClaimType.FACT,
                claim_id=uuid4(),
                claim_field=None,
                source_artifact_id=uuid4(),
                extraction_method=ExtractionMethod.DIRECT,
                extracted_text="Text",
                confidence_score=1.1,
                created_at=datetime.utcnow(),
            )


# Calculate confidence tests
class TestCalculateConfidence:
    """Test confidence calculation logic."""

    def test_empty_evidence_list_returns_zero(self):
        """Test that empty evidence list returns 0.0 confidence."""
        assert calculate_confidence([]) == 0.0

    def test_single_direct_evidence(self, sample_evidence: Evidence):
        """Test confidence with single direct evidence."""
        confidence = calculate_confidence([sample_evidence])
        # Direct extraction weight is 1.0, evidence score is 0.9
        # Expected: (1.0 * 0.9) / 1.0 = 0.9
        assert confidence == 0.9

    def test_single_llm_evidence(self, sample_evidence_llm: Evidence):
        """Test confidence with single LLM-extracted evidence."""
        confidence = calculate_confidence([sample_evidence_llm])
        # LLM extraction weight is 0.7, evidence score is 0.7
        # Expected: (0.7 * 0.7) / 0.7 = 0.7
        assert confidence == 0.7

    def test_multiple_evidence_combined(
        self, sample_evidence: Evidence, sample_evidence_llm: Evidence
    ):
        """Test confidence with multiple evidence items."""
        confidence = calculate_confidence([sample_evidence, sample_evidence_llm])
        # Direct: 1.0 * 0.9 = 0.9, weight = 1.0
        # LLM: 0.7 * 0.7 = 0.49, weight = 0.7
        # Expected: (0.9 + 0.49) / (1.0 + 0.7) = 1.39 / 1.7 ≈ 0.818
        assert 0.8 < confidence < 0.85

    def test_confidence_weights_are_correct(self):
        """Test that confidence weights match expected values."""
        assert CONFIDENCE_WEIGHTS[ExtractionMethod.DIRECT] == 1.0
        assert CONFIDENCE_WEIGHTS[ExtractionMethod.LLM_EXTRACTION] == 0.7
        assert CONFIDENCE_WEIGHTS[ExtractionMethod.INFERENCE] == 0.5
        assert CONFIDENCE_WEIGHTS[ExtractionMethod.MANUAL] == 0.95


# Hedging language tests
class TestGetHedgingLanguage:
    """Test hedging language generation."""

    def test_inference_gets_inference_hedging(self):
        """Test that inferred claims get inference-specific hedging."""
        hedging = get_hedging_language(confidence=0.9, is_inference=True)
        assert "interaction patterns" in hedging.lower()

    def test_low_confidence_gets_limited_evidence_hedging(self):
        """Test that very low confidence gets 'limited evidence' hedging."""
        hedging = get_hedging_language(confidence=0.4, is_inference=False)
        assert "limited evidence" in hedging.lower()

    def test_medium_confidence_gets_available_info_hedging(self):
        """Test that medium confidence gets 'available information' hedging."""
        hedging = get_hedging_language(confidence=0.6, is_inference=False)
        assert "available information" in hedging.lower()

    def test_moderate_confidence_gets_indicates_hedging(self):
        """Test that moderate-high confidence gets 'indicates' hedging."""
        hedging = get_hedging_language(confidence=0.75, is_inference=False)
        assert "indicates" in hedging.lower()

    def test_high_confidence_gets_no_hedging(self):
        """Test that high confidence returns empty string."""
        hedging = get_hedging_language(confidence=0.85, is_inference=False)
        assert hedging == ""


# Verify claim tests
class TestVerifyClaim:
    """Test claim verification logic."""

    def test_no_evidence_returns_unverified(self):
        """Test that claims without evidence are unverified."""
        result = verify_claim("John's email is john@example.com", [])
        assert result.is_verified is False
        assert result.confidence_score == 0.0
        assert result.hedging_required is True
        assert "no evidence" in result.hedging_language.lower()

    def test_with_evidence_returns_verified(self, sample_evidence: Evidence):
        """Test that claims with evidence are verified."""
        result = verify_claim("John's email is john@example.com", [sample_evidence])
        assert result.is_verified is True
        assert result.confidence_score == 0.9
        assert result.claim == "John's email is john@example.com"

    def test_low_confidence_still_verified_if_above_threshold(self):
        """Test that low but sufficient confidence is still verified."""
        evidence = Evidence(
            id=uuid4(),
            claim_type=ClaimType.FACT,
            claim_id=uuid4(),
            claim_field=None,
            source_artifact_id=uuid4(),
            extraction_method=ExtractionMethod.INFERENCE,
            extracted_text="Pattern suggests...",
            confidence_score=0.5,
            created_at=datetime.utcnow(),
        )
        result = verify_claim("Some claim", [evidence])
        # Confidence: 0.5 * 0.5 / 0.5 = 0.5, which is > 0.3 threshold
        assert result.is_verified is True

    def test_very_low_confidence_is_unverified(self):
        """Test that very low confidence claims are unverified."""
        evidence = Evidence(
            id=uuid4(),
            claim_type=ClaimType.FACT,
            claim_id=uuid4(),
            claim_field=None,
            source_artifact_id=uuid4(),
            extraction_method=ExtractionMethod.INFERENCE,
            extracted_text="Weak pattern...",
            confidence_score=0.2,
            created_at=datetime.utcnow(),
        )
        result = verify_claim("Some claim", [evidence])
        # Confidence: 0.5 * 0.2 / 0.5 = 0.2, which is < 0.3 threshold
        assert result.is_verified is False


# VerifiedClaim tests
class TestVerifiedClaim:
    """Test VerifiedClaim dataclass."""

    def test_requires_hedging_low_confidence(self, sample_evidence: Evidence):
        """Test that low confidence requires hedging."""
        claim = VerifiedClaim(
            claim="Some fact",
            evidence=[sample_evidence],
            confidence_score=0.6,
            is_verified=True,
        )
        assert claim.requires_hedging is True

    def test_requires_hedging_with_inference(self, sample_evidence_inference: Evidence):
        """Test that inference evidence requires hedging."""
        claim = VerifiedClaim(
            claim="Inferred fact",
            evidence=[sample_evidence_inference],
            confidence_score=0.9,  # High confidence but still inference
            is_verified=True,
        )
        assert claim.requires_hedging is True

    def test_no_hedging_high_confidence_direct(self, sample_evidence: Evidence):
        """Test that high confidence direct evidence doesn't require hedging."""
        claim = VerifiedClaim(
            claim="Direct fact",
            evidence=[sample_evidence],
            confidence_score=0.9,
            is_verified=True,
        )
        assert claim.requires_hedging is False


# Enforce provenance tests
class TestEnforceProvenance:
    """Test provenance enforcement."""

    def test_empty_claims_returns_empty(self):
        """Test that empty claims list returns empty verified list."""
        result = enforce_provenance([], {})
        assert result == []

    def test_claim_with_evidence_verified(self, sample_evidence: Evidence):
        """Test that claims with evidence in map are verified."""
        claim_id = str(uuid4())
        claims = [{"id": claim_id, "claim": "Test claim"}]
        evidence_map = {claim_id: [sample_evidence]}

        result = enforce_provenance(claims, evidence_map)

        assert len(result) == 1
        assert result[0].is_verified is True
        assert len(result[0].evidence) == 1

    def test_claim_without_evidence_unverified(self):
        """Test that claims without evidence are marked unverified."""
        claim_id = str(uuid4())
        claims = [{"id": claim_id, "claim": "Unsupported claim"}]
        evidence_map = {}  # No evidence

        result = enforce_provenance(claims, evidence_map)

        assert len(result) == 1
        assert result[0].is_verified is False
        assert result[0].confidence_score == 0.0


# Format citation tests
class TestFormatCitation:
    """Test citation formatting."""

    def test_format_citation_structure(self, sample_evidence: Evidence):
        """Test that citation has expected structure."""
        citation = format_citation(1, sample_evidence)
        assert citation.startswith("[1]")
        assert "Source" in citation
        assert "john@example.com" in citation

    def test_format_citation_truncates_long_text(self):
        """Test that long extracted text is truncated."""
        long_text = "x" * 200
        evidence = Evidence(
            id=uuid4(),
            claim_type=ClaimType.FACT,
            claim_id=uuid4(),
            claim_field=None,
            source_artifact_id=uuid4(),
            extraction_method=ExtractionMethod.DIRECT,
            extracted_text=long_text,
            confidence_score=0.9,
            created_at=datetime.utcnow(),
        )
        citation = format_citation(1, evidence)
        assert "..." in citation
        assert len(citation) < len(long_text) + 50


# Add citations tests
class TestAddCitationsToResponse:
    """Test adding citations to responses."""

    def test_no_verified_claims_no_citations(self):
        """Test that response without claims has no citations."""
        response, citations = add_citations_to_response("Hello", [])
        assert response == "Hello"
        assert citations == []

    def test_verified_claim_adds_citations(self, sample_evidence: Evidence):
        """Test that verified claims add citations."""
        verified = VerifiedClaim(
            claim="Test claim",
            evidence=[sample_evidence],
            confidence_score=0.9,
            is_verified=True,
        )
        response, citations = add_citations_to_response("Response text", [verified])
        assert len(citations) == 1
        assert "[1]" in citations[0]


# Enum tests
class TestEnums:
    """Test enum values."""

    def test_extraction_methods(self):
        """Test ExtractionMethod enum values."""
        assert ExtractionMethod.DIRECT.value == "direct"
        assert ExtractionMethod.LLM_EXTRACTION.value == "llm_extraction"
        assert ExtractionMethod.INFERENCE.value == "inference"
        assert ExtractionMethod.MANUAL.value == "manual"

    def test_claim_types(self):
        """Test ClaimType enum values."""
        assert ClaimType.ENTITY_ATTRIBUTE.value == "entity_attribute"
        assert ClaimType.RELATIONSHIP.value == "relationship"
        assert ClaimType.EVENT.value == "event"
        assert ClaimType.FACT.value == "fact"
