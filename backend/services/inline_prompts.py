"""Inline prompt generation for progressive capture in chat responses.

Generates suggested prompts for low-confidence entities mentioned in chat responses,
enabling users to provide quick clarifications inline.
"""

import structlog
from typing import Any, Dict, List, Optional, Set
from uuid import UUID

from backend.api.v1.schemas.chat import SuggestedPrompt, SuggestedPromptOption

logger = structlog.get_logger(__name__)

# Confidence threshold for generating inline prompts
INLINE_PROMPT_CONFIDENCE_THRESHOLD = 0.7

# Maximum number of suggested prompts per response
MAX_SUGGESTED_PROMPTS = 2

# Simplified options for inline prompts (subset of full options for quick selection)
INLINE_RELATIONSHIP_OPTIONS = [
    {"value": "colleague", "label": "Colleague"},
    {"value": "friend", "label": "Friend"},
    {"value": "family", "label": "Family"},
    {"value": "acquaintance", "label": "Acquaintance"},
    {"value": "client", "label": "Client"},
]


def generate_inline_prompts(
    entities: List[Dict[str, Any]],
    evidence: List[Dict[str, Any]],
    max_prompts: int = MAX_SUGGESTED_PROMPTS,
    answered_entity_names: Optional[List[str]] = None,
) -> List[SuggestedPrompt]:
    """Generate inline suggested prompts for low-confidence entities.

    Analyzes entities and evidence from a chat response to identify
    low-confidence persons that would benefit from user clarification.

    Args:
        entities: List of entity dicts with name, type, and confidence fields
        evidence: List of evidence dicts with entity and confidence information
        max_prompts: Maximum number of prompts to generate (default 2)
        answered_entity_names: Optional list of entity names that already have answered prompts

    Returns:
        List of SuggestedPrompt objects for display in chat UI
    """
    suggested_prompts: List[SuggestedPrompt] = []
    seen_names: set[str] = set()

    # Pre-populate seen_names with already answered entities (case-insensitive)
    if answered_entity_names:
        for name in answered_entity_names:
            seen_names.add(name.lower())

    # Process entities first - these are directly mentioned
    for entity in entities:
        if len(suggested_prompts) >= max_prompts:
            break

        entity_name = entity.get("name") or entity.get("canonical_name", "")
        entity_type = entity.get("type") or entity.get("entity_type", "unknown")
        confidence = entity.get("confidence", entity.get("relevance_score", 1.0))

        # Skip if: no name, already seen/answered, wrong type, or confidence too high
        if (
            not entity_name
            or entity_name.lower() in seen_names
            or entity_type not in ("person", "unknown")
            or confidence is None
            or confidence >= INLINE_PROMPT_CONFIDENCE_THRESHOLD
        ):
            continue

        prompt = _create_relationship_prompt(entity_name, entity.get("id"))
        if prompt:
            suggested_prompts.append(prompt)
            seen_names.add(entity_name.lower())

    # Also check evidence for entities with low confidence
    for item in evidence:
        if len(suggested_prompts) >= max_prompts:
            break

        item_type = item.get("type", "")
        entity_name = item.get("name") or item.get("canonical_name", "")
        confidence = item.get("confidence", 1.0)

        # Skip if: wrong type, no name, already seen, or confidence too high
        if (
            item_type not in ("person", "entity")
            or not entity_name
            or entity_name.lower() in seen_names
            or confidence is None
            or confidence >= INLINE_PROMPT_CONFIDENCE_THRESHOLD
        ):
            continue

        prompt = _create_relationship_prompt(entity_name, item.get("id"))
        if prompt:
            suggested_prompts.append(prompt)
            seen_names.add(entity_name.lower())

    logger.debug(
        "Generated inline prompts",
        count=len(suggested_prompts),
        entity_count=len(entities),
        evidence_count=len(evidence),
    )

    return suggested_prompts


def _create_relationship_prompt(
    entity_name: str,
    entity_id: Optional[str] = None,
) -> Optional[SuggestedPrompt]:
    """Create a relationship prompt for a person entity.

    Args:
        entity_name: Name of the person
        entity_id: Optional entity ID/URN

    Returns:
        SuggestedPrompt for relationship clarification, or None if invalid
    """
    if not entity_name or not entity_name.strip():
        return None

    # Clean up the name for display
    display_name = entity_name.strip()

    # Build options from simplified list
    options = [
        SuggestedPromptOption(value=opt["value"], label=opt["label"])
        for opt in INLINE_RELATIONSHIP_OPTIONS
    ]

    # Parse entity_id to UUID if possible, otherwise use None
    parsed_entity_id = None
    if entity_id:
        try:
            # Handle URN format: urn:continuum:person:user_id:entity_id (5 parts)
            # Or shorter: urn:continuum:type:entity_id (4 parts)
            if ":" in str(entity_id):
                parts = str(entity_id).split(":")
                # For URN formats, the UUID is always the last segment
                if len(parts) >= 4 and parts[0] == "urn":
                    parsed_entity_id = UUID(parts[-1])
                else:
                    # Not a URN format, try parsing the whole thing
                    parsed_entity_id = UUID(str(entity_id))
            else:
                parsed_entity_id = UUID(str(entity_id))
        except (ValueError, TypeError):
            # Invalid UUID format, skip
            pass

    return SuggestedPrompt(
        prompt_type="relationship",
        question=f"How do you know {display_name}?",
        entity_id=parsed_entity_id,
        entity_name=display_name,
        options=options,
    )


def generate_prompts_from_result(
    entities_mentioned: List[Dict[str, Any]],
    evidence: List[Dict[str, Any]],
    confidence_threshold: float = INLINE_PROMPT_CONFIDENCE_THRESHOLD,
    max_prompts: int = MAX_SUGGESTED_PROMPTS,
) -> List[SuggestedPrompt]:
    """Generate inline prompts from a QueryResult's data.

    Convenience function that filters entities and evidence by confidence
    and generates appropriate prompts.

    Args:
        entities_mentioned: Entities from QueryResult
        evidence: Evidence items from the response
        confidence_threshold: Confidence level below which to prompt (default 0.7)
        max_prompts: Maximum prompts to return (default 2)

    Returns:
        List of SuggestedPrompt objects
    """
    # Filter to only low-confidence items before generating prompts
    low_conf_entities = [
        e for e in entities_mentioned
        if (e.get("confidence") or e.get("relevance_score", 1.0)) < confidence_threshold
    ]

    low_conf_evidence = [
        e for e in evidence
        if e.get("confidence", 1.0) < confidence_threshold
    ]

    return generate_inline_prompts(
        entities=low_conf_entities,
        evidence=low_conf_evidence,
        max_prompts=max_prompts,
    )
