"""User fact extraction for relationship and self statements.

Detects when users provide information in chat:
- Relationship facts (e.g., "She is my wife")
- Self facts (e.g., "I work at Anthropic", "I live in San Francisco")
"""

import re
import structlog
from typing import Any, Dict, List, Optional, Tuple

logger = structlog.get_logger(__name__)

# Common relationship patterns with their canonical types
RELATIONSHIP_PATTERNS = [
    # Family relationships
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(wife|husband|spouse|partner)\b", "family"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(mother|mom|father|dad|parent)\b", "family"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(sister|brother|sibling)\b", "family"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(daughter|son|child|kid)\b", "family"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(grandmother|grandma|grandfather|grandpa|grandparent)\b", "family"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(aunt|uncle|cousin|niece|nephew)\b", "family"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(in-law|mother-in-law|father-in-law)\b", "family"),
    (r"\b(\w+)\s+is\s+my\s+(wife|husband|spouse|partner|mother|mom|father|dad|sister|brother|daughter|son)\b", "family"),

    # Professional relationships
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(boss|manager|supervisor)\b", "manager"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(colleague|coworker|co-worker)\b", "colleague"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(employee|direct report|report)\b", "direct_report"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(mentor)\b", "mentor"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(mentee|protégé)\b", "mentee"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(client|customer)\b", "client"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(vendor|contractor|supplier)\b", "vendor"),
    (r"\bwe\s+work\s+together\b", "colleague"),
    (r"\b(\w+)\s+is\s+my\s+(boss|manager|colleague|coworker)\b", "colleague"),

    # Social relationships
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(friend|best friend|close friend)\b", "friend"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+(?:a|an)\s+(friend|acquaintance)\b", "friend"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(neighbor|neighbour)\b", "acquaintance"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(roommate|housemate|flatmate)\b", "friend"),
    (r"\b(\w+)\s+is\s+my\s+(friend|best friend)\b", "friend"),

    # Educational relationships
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(teacher|professor|instructor)\b", "mentor"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(student|pupil)\b", "mentee"),
    (r"\b(?:she|he|they)\s+(?:is|are)\s+my\s+(classmate)\b", "colleague"),
]

# Self-fact patterns with their field mappings
SELF_FACT_PATTERNS = [
    # Profession/work patterns
    (r"\bi\s+work\s+(?:at|for)\s+(.+?)(?:\.|,|$)", "profession"),
    (r"\bi\s+am\s+(?:a|an)\s+(.+?)(?:\.|,|$|\s+at\s)", "profession"),
    (r"\bi(?:'m|\s+am)\s+(?:a|an)\s+(.+?)(?:\.|,|$|\s+at\s)", "profession"),
    (r"\bmy\s+job\s+is\s+(.+?)(?:\.|,|$)", "profession"),
    (r"\bi\s+(?:work|am\s+working)\s+as\s+(?:a|an)?\s*(.+?)(?:\.|,|$)", "profession"),
    (r"\bactually,?\s+i\s+work\s+(?:at|for)\s+(.+?)(?:\.|,|$)", "profession"),
    (r"\bactually,?\s+i(?:'m|\s+am)\s+(?:a|an)\s+(.+?)(?:\.|,|$)", "profession"),

    # Location patterns
    (r"\bi\s+live\s+in\s+(.+?)(?:\.|,|$)", "location"),
    (r"\bi(?:'m|\s+am)\s+(?:from|based\s+in|located\s+in)\s+(.+?)(?:\.|,|$)", "location"),
    (r"\bi(?:'m|\s+am)\s+living\s+in\s+(.+?)(?:\.|,|$)", "location"),
    (r"\bmy\s+home\s+is\s+in\s+(.+?)(?:\.|,|$)", "location"),
    (r"\bactually,?\s+i\s+live\s+in\s+(.+?)(?:\.|,|$)", "location"),
    (r"\bactually,?\s+i(?:'m|\s+am)\s+(?:from|based\s+in)\s+(.+?)(?:\.|,|$)", "location"),
]


def extract_user_relationship_fact(
    message: str,
    conversation_history: List[Dict[str, str]],
) -> Optional[Dict[str, Any]]:
    """Extract relationship facts from user messages.

    Detects statements like "She is my wife" or "He is my colleague" and
    extracts the relationship type and (if inferable) the person's name.

    Args:
        message: The user's message
        conversation_history: Recent conversation messages for context

    Returns:
        Dict with extracted fact info, or None if no fact detected:
        {
            "person_name": str or None,  # Name if mentioned or inferable
            "relationship_type": str,     # Canonical relationship type
            "raw_relationship": str,      # Original relationship word
            "confidence": float,          # Extraction confidence
        }
    """
    message_lower = message.lower().strip()

    for pattern, rel_type in RELATIONSHIP_PATTERNS:
        match = re.search(pattern, message_lower, re.IGNORECASE)
        if match:
            groups = match.groups()
            raw_relationship = groups[-1] if groups else rel_type

            # Try to find person name from match or conversation context
            person_name = _find_person_name(match, message, conversation_history)

            logger.info(
                "Extracted user relationship fact",
                person_name=person_name,
                relationship_type=rel_type,
                raw_relationship=raw_relationship,
            )

            return {
                "person_name": person_name,
                "relationship_type": rel_type,
                "raw_relationship": raw_relationship,
                "confidence": 1.0 if person_name else 0.8,
            }

    return None


def _find_person_name(
    match: re.Match,
    message: str,
    conversation_history: List[Dict[str, str]],
) -> Optional[str]:
    """Try to find the person's name from match or conversation context.

    Args:
        match: The regex match object
        message: The original message
        conversation_history: Recent conversation for context

    Returns:
        Person's name if found, None otherwise
    """
    groups = match.groups()

    # Check if first group is a name (not a pronoun or common word)
    if len(groups) >= 2:
        potential_name = groups[0]
        if potential_name and not _is_pronoun(potential_name):
            return potential_name.title()

    # Look in recent conversation for "Who is X" queries
    if conversation_history:
        for msg in reversed(conversation_history):
            if msg.get("role") == "user":
                content = msg.get("content", "").lower()
                # Check for "who is X" pattern
                who_match = re.search(r"who\s+is\s+(\w+(?:\s+\w+)?)", content)
                if who_match:
                    return who_match.group(1).title()
                # Check for "how do i know X" pattern
                how_match = re.search(r"how\s+do\s+i\s+know\s+(\w+(?:\s+\w+)?)", content)
                if how_match:
                    return how_match.group(1).title()

    return None


def _is_pronoun(word: str) -> bool:
    """Check if a word is a pronoun."""
    pronouns = {
        "she", "he", "they", "her", "him", "them",
        "i", "me", "my", "we", "us", "our",
        "you", "your", "it", "this", "that",
    }
    return word.lower() in pronouns


def get_relationship_type_from_answer(answer: str) -> str:
    """Map prompt answer values to relationship types.

    Args:
        answer: The answer value from a prompt (e.g., "family", "colleague")

    Returns:
        The canonical relationship type
    """
    # Mapping of answer values to canonical relationship types
    answer_mapping = {
        "family": "family",
        "friend": "friend",
        "colleague": "colleague",
        "client": "client",
        "acquaintance": "acquaintance",
        "manager": "manager",
        "direct_report": "direct_report",
        "mentor": "mentor",
        "mentee": "mentee",
        "vendor": "vendor",
    }
    return answer_mapping.get(answer.lower(), answer)


def extract_self_fact(message: str) -> Optional[Dict[str, Any]]:
    """Extract facts about the user themselves.

    Detects statements like "I work at Anthropic" or "I live in San Francisco"
    and extracts the field and value for updating the user's profile.

    Args:
        message: The user's message

    Returns:
        Dict with extracted self fact info, or None if no fact detected:
        {
            "field": str,     # User profile field to update (profession, location)
            "value": str,     # Extracted value
            "raw_text": str,  # Original matched text
        }
    """
    message_stripped = message.strip()

    for pattern, field in SELF_FACT_PATTERNS:
        match = re.search(pattern, message_stripped, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            # Clean up the extracted value
            value = value.rstrip(".,!?")
            # Skip very short or empty values
            if len(value) < 2:
                continue

            logger.info(
                "Extracted self fact",
                field=field,
                value=value,
            )

            return {
                "field": field,
                "value": value,
                "raw_text": match.group(0),
            }

    return None
