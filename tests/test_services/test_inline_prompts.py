"""Tests for inline prompt generation service."""

import pytest
from uuid import uuid4

from backend.services.inline_prompts import (
    generate_inline_prompts,
    generate_prompts_from_result,
    _create_relationship_prompt,
    INLINE_PROMPT_CONFIDENCE_THRESHOLD,
    MAX_SUGGESTED_PROMPTS,
)


class TestGenerateInlinePrompts:
    """Tests for generate_inline_prompts function."""

    def test_generates_prompts_for_low_confidence_entities(self):
        """Should generate prompts for entities below confidence threshold."""
        entities = [
            {"name": "John Smith", "type": "person", "confidence": 0.5},
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 1
        assert prompts[0].entity_name == "John Smith"
        assert prompts[0].prompt_type == "relationship"
        assert "John Smith" in prompts[0].question

    def test_skips_high_confidence_entities(self):
        """Should not generate prompts for entities at or above threshold."""
        entities = [
            {"name": "John Smith", "type": "person", "confidence": 0.8},
            {"name": "Jane Doe", "type": "person", "confidence": 0.7},  # At threshold
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 0

    def test_skips_non_person_entities(self):
        """Should not generate prompts for non-person entity types."""
        entities = [
            {"name": "Acme Corp", "type": "organization", "confidence": 0.3},
            {"name": "New York", "type": "place", "confidence": 0.3},
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 0

    def test_includes_unknown_type_entities(self):
        """Should include entities with 'unknown' type (may be persons)."""
        entities = [
            {"name": "Mystery Person", "type": "unknown", "confidence": 0.4},
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 1
        assert prompts[0].entity_name == "Mystery Person"

    def test_respects_max_prompts_limit(self):
        """Should not exceed max_prompts limit."""
        entities = [
            {"name": f"Person {i}", "type": "person", "confidence": 0.3}
            for i in range(10)
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[], max_prompts=2)

        assert len(prompts) == 2

    def test_deduplicates_by_name(self):
        """Should not create multiple prompts for the same name."""
        entities = [
            {"name": "John Smith", "type": "person", "confidence": 0.3},
            {"name": "john smith", "type": "person", "confidence": 0.4},  # Same name, different case
            {"name": "John Smith", "type": "person", "confidence": 0.5},  # Exact duplicate
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 1

    def test_processes_evidence_items(self):
        """Should also check evidence items for low-confidence entities."""
        evidence = [
            {"name": "Sarah Connor", "type": "person", "confidence": 0.4},
        ]
        prompts = generate_inline_prompts(entities=[], evidence=evidence)

        assert len(prompts) == 1
        assert prompts[0].entity_name == "Sarah Connor"

    def test_entities_take_priority_over_evidence(self):
        """Entities should be processed first, before evidence."""
        entities = [
            {"name": "Entity Person", "type": "person", "confidence": 0.3},
        ]
        evidence = [
            {"name": "Evidence Person", "type": "person", "confidence": 0.3},
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=evidence, max_prompts=1)

        assert len(prompts) == 1
        assert prompts[0].entity_name == "Entity Person"

    def test_skips_entities_with_no_name(self):
        """Should skip entities without a name."""
        entities = [
            {"name": "", "type": "person", "confidence": 0.3},
            {"name": None, "type": "person", "confidence": 0.3},
            {"type": "person", "confidence": 0.3},  # No name field
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 0

    def test_handles_none_confidence(self):
        """Should skip entities with None confidence."""
        entities = [
            {"name": "No Confidence", "type": "person", "confidence": None},
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 0

    def test_uses_canonical_name_fallback(self):
        """Should use canonical_name if name is not present."""
        entities = [
            {"canonical_name": "Canonical Person", "type": "person", "confidence": 0.3},
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 1
        assert prompts[0].entity_name == "Canonical Person"

    def test_uses_entity_type_fallback(self):
        """Should use entity_type field if type is not present."""
        entities = [
            {"name": "Typed Person", "entity_type": "person", "confidence": 0.3},
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 1

    def test_uses_relevance_score_fallback(self):
        """Should use relevance_score if confidence is not present."""
        entities = [
            {"name": "Scored Person", "type": "person", "relevance_score": 0.3},
        ]
        prompts = generate_inline_prompts(entities=entities, evidence=[])

        assert len(prompts) == 1


class TestCreateRelationshipPrompt:
    """Tests for _create_relationship_prompt function."""

    def test_creates_valid_prompt(self):
        """Should create a valid SuggestedPrompt."""
        prompt = _create_relationship_prompt("John Doe")

        assert prompt is not None
        assert prompt.prompt_type == "relationship"
        assert prompt.entity_name == "John Doe"
        assert "John Doe" in prompt.question
        assert len(prompt.options) > 0

    def test_includes_relationship_options(self):
        """Should include standard relationship options."""
        prompt = _create_relationship_prompt("John Doe")

        option_values = [opt.value for opt in prompt.options]
        assert "colleague" in option_values
        assert "friend" in option_values
        assert "family" in option_values

    def test_returns_none_for_empty_name(self):
        """Should return None for empty or whitespace-only names."""
        assert _create_relationship_prompt("") is None
        assert _create_relationship_prompt("   ") is None
        assert _create_relationship_prompt(None) is None

    def test_strips_whitespace_from_name(self):
        """Should strip whitespace from entity names."""
        prompt = _create_relationship_prompt("  John Doe  ")

        assert prompt.entity_name == "John Doe"

    def test_parses_uuid_entity_id(self):
        """Should parse valid UUID entity IDs."""
        entity_id = str(uuid4())
        prompt = _create_relationship_prompt("John Doe", entity_id)

        assert prompt.entity_id is not None
        assert str(prompt.entity_id) == entity_id

    def test_parses_urn_format_entity_id(self):
        """Should parse URN format entity IDs (5-part URN)."""
        entity_uuid = str(uuid4())
        urn = f"urn:continuum:person:user123:{entity_uuid}"
        prompt = _create_relationship_prompt("John Doe", urn)

        assert prompt.entity_id is not None
        assert str(prompt.entity_id) == entity_uuid

    def test_parses_short_urn_format_entity_id(self):
        """Should parse short URN format entity IDs (4-part URN)."""
        entity_uuid = str(uuid4())
        urn = f"urn:continuum:person:{entity_uuid}"
        prompt = _create_relationship_prompt("John Doe", urn)

        assert prompt.entity_id is not None
        assert str(prompt.entity_id) == entity_uuid

    def test_handles_invalid_uuid(self):
        """Should handle invalid UUID gracefully."""
        prompt = _create_relationship_prompt("John Doe", "not-a-uuid")

        assert prompt is not None
        assert prompt.entity_id is None

    def test_handles_none_entity_id(self):
        """Should handle None entity_id."""
        prompt = _create_relationship_prompt("John Doe", None)

        assert prompt is not None
        assert prompt.entity_id is None


class TestGeneratePromptsFromResult:
    """Tests for generate_prompts_from_result function."""

    def test_filters_by_confidence_threshold(self):
        """Should only include items below the threshold."""
        entities = [
            {"name": "Low Conf", "confidence": 0.3},
            {"name": "High Conf", "confidence": 0.9},
        ]
        evidence = [
            {"name": "Low Ev", "type": "person", "confidence": 0.4},
            {"name": "High Ev", "type": "person", "confidence": 0.8},
        ]
        prompts = generate_prompts_from_result(entities, evidence)

        # Only low-confidence items should be included
        entity_names = [p.entity_name for p in prompts]
        assert "Low Conf" in entity_names or "Low Ev" in entity_names

    def test_respects_custom_threshold(self):
        """Should use custom confidence threshold."""
        entities = [
            {"name": "Medium Conf", "type": "person", "confidence": 0.5},
        ]

        # With default threshold (0.7), should generate prompt
        prompts_default = generate_prompts_from_result(entities, [], confidence_threshold=0.7)
        assert len(prompts_default) == 1

        # With lower threshold (0.4), should not generate prompt
        prompts_low = generate_prompts_from_result(entities, [], confidence_threshold=0.4)
        assert len(prompts_low) == 0

    def test_respects_max_prompts(self):
        """Should respect max_prompts parameter."""
        entities = [
            {"name": f"Person {i}", "type": "person", "confidence": 0.3}
            for i in range(5)
        ]
        prompts = generate_prompts_from_result(entities, [], max_prompts=1)

        assert len(prompts) == 1


class TestConstants:
    """Tests for module constants."""

    def test_confidence_threshold_is_reasonable(self):
        """Confidence threshold should be between 0 and 1."""
        assert 0 < INLINE_PROMPT_CONFIDENCE_THRESHOLD < 1

    def test_max_prompts_is_positive(self):
        """Max prompts should be a positive integer."""
        assert MAX_SUGGESTED_PROMPTS > 0
        assert isinstance(MAX_SUGGESTED_PROMPTS, int)
