"""Tests for confidence scoring logic."""

import pytest

from backend.core.confidence import (
    RELATIONSHIP_CONFIDENCE,
    SOURCE_CONFIDENCE,
    ConfidenceLevel,
    ConfidenceScore,
    calculate_entity_confidence,
    calculate_relationship_confidence,
    combine_confidence_scores,
)


# ConfidenceLevel tests
class TestConfidenceLevel:
    """Test ConfidenceLevel enum."""

    def test_confidence_level_values(self):
        """Test that all confidence levels have correct string values."""
        assert ConfidenceLevel.VERY_HIGH.value == "very_high"
        assert ConfidenceLevel.HIGH.value == "high"
        assert ConfidenceLevel.MEDIUM.value == "medium"
        assert ConfidenceLevel.LOW.value == "low"
        assert ConfidenceLevel.VERY_LOW.value == "very_low"


# ConfidenceScore tests
class TestConfidenceScore:
    """Test ConfidenceScore dataclass and factory method."""

    def test_from_score_very_high(self):
        """Test that score >= 0.9 is VERY_HIGH."""
        result = ConfidenceScore.from_score(0.95)
        assert result.score == 0.95
        assert result.level == ConfidenceLevel.VERY_HIGH
        assert "very high" in result.explanation.lower()

    def test_from_score_high(self):
        """Test that score >= 0.7 and < 0.9 is HIGH."""
        result = ConfidenceScore.from_score(0.75)
        assert result.level == ConfidenceLevel.HIGH
        assert "high" in result.explanation.lower()

    def test_from_score_medium(self):
        """Test that score >= 0.5 and < 0.7 is MEDIUM."""
        result = ConfidenceScore.from_score(0.55)
        assert result.level == ConfidenceLevel.MEDIUM
        assert "moderate" in result.explanation.lower()

    def test_from_score_low(self):
        """Test that score >= 0.3 and < 0.5 is LOW."""
        result = ConfidenceScore.from_score(0.35)
        assert result.level == ConfidenceLevel.LOW
        assert "low" in result.explanation.lower()

    def test_from_score_very_low(self):
        """Test that score < 0.3 is VERY_LOW."""
        result = ConfidenceScore.from_score(0.1)
        assert result.level == ConfidenceLevel.VERY_LOW
        assert "very low" in result.explanation.lower()

    def test_from_score_at_threshold_high(self):
        """Test score exactly at 0.9 threshold."""
        result = ConfidenceScore.from_score(0.9)
        assert result.level == ConfidenceLevel.VERY_HIGH

    def test_from_score_at_threshold_medium(self):
        """Test score exactly at 0.7 threshold."""
        result = ConfidenceScore.from_score(0.7)
        assert result.level == ConfidenceLevel.HIGH

    def test_from_score_with_factors(self):
        """Test from_score with custom factors."""
        factors = ["Source: email", "Recency: +0.1"]
        result = ConfidenceScore.from_score(0.8, factors)
        assert result.factors == factors

    def test_from_score_without_factors(self):
        """Test from_score without factors defaults to empty list."""
        result = ConfidenceScore.from_score(0.8)
        assert result.factors == []


# SOURCE_CONFIDENCE tests
class TestSourceConfidence:
    """Test SOURCE_CONFIDENCE mapping."""

    def test_email_body_confidence(self):
        """Test email body has expected confidence."""
        assert SOURCE_CONFIDENCE["email_body"] == 0.8

    def test_email_signature_confidence(self):
        """Test email signature has high confidence."""
        assert SOURCE_CONFIDENCE["email_signature"] == 0.95

    def test_calendar_event_confidence(self):
        """Test calendar event confidence."""
        assert SOURCE_CONFIDENCE["calendar_event"] == 0.9

    def test_contact_info_confidence(self):
        """Test contact info has high confidence."""
        assert SOURCE_CONFIDENCE["contact_info"] == 0.95

    def test_llm_extracted_confidence(self):
        """Test LLM extracted has lower confidence."""
        assert SOURCE_CONFIDENCE["llm_extracted"] == 0.7

    def test_pattern_inference_confidence(self):
        """Test pattern inference has low confidence."""
        assert SOURCE_CONFIDENCE["pattern_inference"] == 0.5

    def test_user_correction_highest(self):
        """Test user correction has highest confidence."""
        assert SOURCE_CONFIDENCE["user_correction"] == 0.98


# RELATIONSHIP_CONFIDENCE tests
class TestRelationshipConfidence:
    """Test RELATIONSHIP_CONFIDENCE mapping."""

    def test_works_with_relationships(self):
        """Test works_with relationship confidences."""
        works_with = RELATIONSHIP_CONFIDENCE["works_with"]
        assert works_with["email_frequent"] == 0.8
        assert works_with["email_occasional"] == 0.5
        assert works_with["same_meeting"] == 0.6
        assert works_with["email_signature"] == 0.9

    def test_reports_to_relationships(self):
        """Test reports_to relationship confidences."""
        reports_to = RELATIONSHIP_CONFIDENCE["reports_to"]
        assert reports_to["email_pattern"] == 0.6
        assert reports_to["calendar_1on1"] == 0.7
        assert reports_to["signature_title"] == 0.8

    def test_knows_relationships(self):
        """Test knows relationship confidences."""
        knows = RELATIONSHIP_CONFIDENCE["knows"]
        assert knows["any_contact"] == 0.9
        assert knows["meeting_once"] == 0.7
        assert knows["email_once"] == 0.6


# calculate_entity_confidence tests
class TestCalculateEntityConfidence:
    """Test entity confidence calculation."""

    def test_base_score_from_source_type(self):
        """Test that base score comes from source type."""
        result = calculate_entity_confidence("email_body", evidence_count=1)
        assert result.score == 0.8
        assert "email_body" in result.factors[0]

    def test_unknown_source_type_defaults(self):
        """Test that unknown source type defaults to 0.5."""
        result = calculate_entity_confidence("unknown_source", evidence_count=1)
        assert result.score == 0.5

    def test_multiple_evidence_boosts_score(self):
        """Test that multiple evidence items boost score."""
        single = calculate_entity_confidence("email_body", evidence_count=1)
        multiple = calculate_entity_confidence("email_body", evidence_count=3)
        assert multiple.score > single.score
        assert any("Multiple sources" in f for f in multiple.factors)

    def test_evidence_boost_capped(self):
        """Test that evidence boost is capped at 0.2."""
        result = calculate_entity_confidence("email_body", evidence_count=100)
        # Base 0.8 + max boost 0.2 = 1.0
        assert result.score <= 1.0

    def test_old_evidence_penalized(self):
        """Test that old evidence reduces score."""
        recent = calculate_entity_confidence("email_body", evidence_count=1, time_span_days=30)
        old = calculate_entity_confidence("email_body", evidence_count=1, time_span_days=500)
        assert old.score < recent.score
        assert any("age" in f.lower() for f in old.factors)

    def test_very_old_evidence_still_has_minimum(self):
        """Test that very old evidence still has minimum score."""
        result = calculate_entity_confidence("email_body", evidence_count=1, time_span_days=10000)
        assert result.score >= 0.1

    def test_confidence_level_assigned(self):
        """Test that confidence level is correctly assigned."""
        result = calculate_entity_confidence("email_signature", evidence_count=1)
        assert result.level == ConfidenceLevel.VERY_HIGH


# calculate_relationship_confidence tests
class TestCalculateRelationshipConfidence:
    """Test relationship confidence calculation."""

    def test_base_score_from_relationship_type(self):
        """Test base score from relationship and evidence type."""
        result = calculate_relationship_confidence(
            relationship_type="works_with",
            evidence_type="email_frequent",
            interaction_count=1,
        )
        assert result.score == 0.8
        assert "works_with/email_frequent" in result.factors[0]

    def test_unknown_relationship_defaults(self):
        """Test unknown relationship type defaults to 0.5."""
        result = calculate_relationship_confidence(
            relationship_type="unknown_rel",
            evidence_type="unknown_evidence",
            interaction_count=1,
        )
        assert result.score == 0.5

    def test_frequent_interaction_boosts_score(self):
        """Test that frequent interactions boost score."""
        few = calculate_relationship_confidence(
            relationship_type="works_with",
            evidence_type="email_frequent",
            interaction_count=5,
        )
        many = calculate_relationship_confidence(
            relationship_type="works_with",
            evidence_type="email_frequent",
            interaction_count=50,
        )
        assert many.score > few.score
        assert any("frequency" in f.lower() for f in many.factors)

    def test_interaction_boost_capped(self):
        """Test that interaction boost is capped."""
        result = calculate_relationship_confidence(
            relationship_type="works_with",
            evidence_type="email_frequent",
            interaction_count=1000,
        )
        assert result.score <= 1.0

    def test_stale_relationship_penalized(self):
        """Test that stale relationships are penalized."""
        recent = calculate_relationship_confidence(
            relationship_type="works_with",
            evidence_type="email_frequent",
            interaction_count=10,
            last_interaction_days=30,
        )
        stale = calculate_relationship_confidence(
            relationship_type="works_with",
            evidence_type="email_frequent",
            interaction_count=10,
            last_interaction_days=365,
        )
        assert stale.score < recent.score
        assert any("recency" in f.lower() for f in stale.factors)

    def test_very_stale_still_minimum(self):
        """Test that very stale relationships have minimum score."""
        result = calculate_relationship_confidence(
            relationship_type="works_with",
            evidence_type="email_frequent",
            interaction_count=1,
            last_interaction_days=2000,
        )
        assert result.score >= 0.1


# combine_confidence_scores tests
class TestCombineConfidenceScores:
    """Test combining multiple confidence scores."""

    def test_empty_list_returns_zero(self):
        """Test that empty list returns 0."""
        assert combine_confidence_scores([]) == 0.0

    def test_max_method(self):
        """Test max combination method."""
        scores = [0.3, 0.7, 0.5]
        result = combine_confidence_scores(scores, method="max")
        assert result == 0.7

    def test_min_method(self):
        """Test min combination method."""
        scores = [0.3, 0.7, 0.5]
        result = combine_confidence_scores(scores, method="min")
        assert result == 0.3

    def test_avg_method(self):
        """Test average combination method."""
        scores = [0.3, 0.6, 0.9]
        result = combine_confidence_scores(scores, method="avg")
        assert result == 0.6

    def test_weighted_method(self):
        """Test weighted average method favors higher scores."""
        scores = [0.2, 0.8]
        result = combine_confidence_scores(scores, method="weighted")
        # Weighted should be closer to 0.8 than simple average
        assert result > 0.5  # Simple avg would be 0.5

    def test_weighted_all_zeros(self):
        """Test weighted with all zeros returns zero."""
        scores = [0.0, 0.0, 0.0]
        result = combine_confidence_scores(scores, method="weighted")
        assert result == 0.0

    def test_default_method_is_max(self):
        """Test that default method is max."""
        scores = [0.3, 0.7, 0.5]
        default = combine_confidence_scores(scores)
        explicit_max = combine_confidence_scores(scores, method="max")
        assert default == explicit_max

    def test_unknown_method_falls_back_to_avg(self):
        """Test that unknown method falls back to average."""
        scores = [0.3, 0.6, 0.9]
        result = combine_confidence_scores(scores, method="unknown")
        assert result == 0.6
