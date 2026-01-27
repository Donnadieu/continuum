"""Anonymization service for protecting PII in LLM calls.

Provides privacy protection by:
- Anonymizing names (known entities from Neo4j + LLM-based NER for new names)
- Anonymizing emails using regex pattern matching
- Anonymizing phone numbers using regex pattern matching
- Replacing PII with consistent tokens: [PERSON_1], [EMAIL_1], [PHONE_1]
- Storing token mapping per request for de-anonymization
- De-anonymizing LLM responses before returning to user

Usage:
    anonymizer = AnonymizationService(graph_service=neo4j, llm=llm_provider)

    # Anonymize before sending to LLM
    anon_text, mapping = await anonymizer.anonymize(user_id, text)

    # Send anon_text to LLM...
    llm_response = await llm.generate(prompt=anon_text)

    # De-anonymize before returning to user
    real_response = anonymizer.deanonymize(llm_response, mapping)
"""

import re
import structlog
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.agents.llm_provider import LLMProvider
from backend.graph.service import Neo4jService

logger = structlog.get_logger(__name__)


# ==============================================================================
# Regex Patterns for PII Detection
# ==============================================================================

# Email pattern - RFC 5322 simplified
EMAIL_PATTERN = re.compile(
    r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
    re.IGNORECASE
)

# Phone patterns - US formats primarily
# Use word boundaries and careful patterns to avoid capturing leading spaces
PHONE_PATTERNS = [
    # +1-123-456-7890 or +1 123 456 7890 (international format)
    re.compile(r'\+1[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'),
    # (123) 456-7890
    re.compile(r'\(\d{3}\)\s*\d{3}[-.\s]?\d{4}'),
    # 123-456-7890 or 123.456.7890 or 123 456 7890 (standard US format)
    re.compile(r'\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b'),
    # 1234567890 (no separators)
    re.compile(r'\b\d{10}\b'),
]


# ==============================================================================
# Data Classes
# ==============================================================================


@dataclass
class TokenMapping:
    """Stores the mapping between tokens and real PII values.

    Attributes:
        person_tokens: Maps [PERSON_N] -> real name
        email_tokens: Maps [EMAIL_N] -> real email
        phone_tokens: Maps [PHONE_N] -> real phone number
    """

    person_tokens: Dict[str, str] = field(default_factory=dict)
    email_tokens: Dict[str, str] = field(default_factory=dict)
    phone_tokens: Dict[str, str] = field(default_factory=dict)

    # Reverse mappings for efficient anonymization
    _person_to_token: Dict[str, str] = field(default_factory=dict)
    _email_to_token: Dict[str, str] = field(default_factory=dict)
    _phone_to_token: Dict[str, str] = field(default_factory=dict)

    def add_person(self, real_name: str) -> str:
        """Add a person name and return its token.

        If the name already has a token, returns the existing token.
        """
        # Check if already mapped (case-insensitive)
        name_lower = real_name.lower()
        if name_lower in self._person_to_token:
            return self._person_to_token[name_lower]

        token = f"[PERSON_{len(self.person_tokens) + 1}]"
        self.person_tokens[token] = real_name
        self._person_to_token[name_lower] = token
        return token

    def add_email(self, real_email: str) -> str:
        """Add an email and return its token."""
        email_lower = real_email.lower()
        if email_lower in self._email_to_token:
            return self._email_to_token[email_lower]

        token = f"[EMAIL_{len(self.email_tokens) + 1}]"
        self.email_tokens[token] = real_email
        self._email_to_token[email_lower] = token
        return token

    def add_phone(self, real_phone: str) -> str:
        """Add a phone number and return its token."""
        # Normalize phone for comparison (remove all non-digits)
        phone_normalized = re.sub(r'\D', '', real_phone)
        if phone_normalized in self._phone_to_token:
            return self._phone_to_token[phone_normalized]

        token = f"[PHONE_{len(self.phone_tokens) + 1}]"
        self.phone_tokens[token] = real_phone
        self._phone_to_token[phone_normalized] = token
        return token

    def get_token_for_person(self, name: str) -> Optional[str]:
        """Get existing token for a person name if it exists."""
        return self._person_to_token.get(name.lower())

    def get_all_tokens(self) -> Dict[str, str]:
        """Get all token -> real value mappings combined."""
        all_tokens = {}
        all_tokens.update(self.person_tokens)
        all_tokens.update(self.email_tokens)
        all_tokens.update(self.phone_tokens)
        return all_tokens


# ==============================================================================
# NER Prompt for Name Extraction
# ==============================================================================

NER_EXTRACTION_PROMPT = """Extract all person names from the following text.
Return ONLY a JSON array of names, nothing else.

If no names are found, return: []
If names are found, return them like: ["John Smith", "Sarah"]

Text to analyze:
{text}

JSON array of names:"""


# ==============================================================================
# Anonymization Service
# ==============================================================================


class AnonymizationService:
    """Service for anonymizing PII before sending to LLMs.

    Provides privacy protection by replacing:
    - Person names with [PERSON_N] tokens
    - Emails with [EMAIL_N] tokens
    - Phone numbers with [PHONE_N] tokens

    Name detection uses two strategies:
    1. Known entities from Neo4j knowledge graph
    2. LLM-based NER for names not in the knowledge graph
    """

    def __init__(
        self,
        graph: Optional[Neo4jService] = None,
        llm: Optional[LLMProvider] = None,
    ):
        """Initialize the anonymization service.

        Args:
            graph: Neo4j service for looking up known entities
            llm: LLM provider for NER-based name extraction
        """
        self._graph = graph
        self._llm = llm

    async def anonymize(
        self,
        user_id: str,
        text: str,
        skip_llm_ner: bool = False,
    ) -> Tuple[str, TokenMapping]:
        """Anonymize PII in text before sending to LLM.

        Args:
            user_id: User ID for looking up known entities
            text: Text to anonymize
            skip_llm_ner: If True, skip LLM-based NER (for testing/performance)

        Returns:
            Tuple of (anonymized_text, token_mapping)
        """
        mapping = TokenMapping()
        anonymized = text

        # Step 1: Anonymize emails (do first to avoid partial matches)
        anonymized = self._anonymize_emails(anonymized, mapping)

        # Step 2: Anonymize phone numbers
        anonymized = self._anonymize_phones(anonymized, mapping)

        # Step 3: Get known entity names from Neo4j
        known_names: Set[str] = set()
        if self._graph and self._graph.is_connected:
            known_names = await self._get_known_entity_names(user_id)
            logger.debug(
                "known_entities_loaded",
                user_id=user_id,
                count=len(known_names),
            )

        # Step 4: Anonymize known names
        anonymized = self._anonymize_known_names(anonymized, known_names, mapping)

        # Step 5: Use LLM-based NER to find additional names
        if not skip_llm_ner and self._llm:
            new_names = await self._extract_names_with_llm(anonymized)
            for name in new_names:
                # Only add if not already a token
                if not name.startswith("[") and not name.endswith("]"):
                    token = mapping.add_person(name)
                    # Case-insensitive replacement
                    pattern = re.compile(re.escape(name), re.IGNORECASE)
                    anonymized = pattern.sub(token, anonymized)

        # Log anonymization summary
        total_tokens = (
            len(mapping.person_tokens) +
            len(mapping.email_tokens) +
            len(mapping.phone_tokens)
        )
        if total_tokens > 0:
            logger.info(
                "text_anonymized",
                user_id=user_id,
                persons=len(mapping.person_tokens),
                emails=len(mapping.email_tokens),
                phones=len(mapping.phone_tokens),
            )

        return anonymized, mapping

    def deanonymize(self, text: str, mapping: TokenMapping) -> str:
        """De-anonymize text by replacing tokens with real values.

        Args:
            text: Text with anonymization tokens
            mapping: Token mapping from the anonymize() call

        Returns:
            Text with real PII values restored
        """
        result = text

        # Get all tokens and replace longest first (to avoid partial replacements)
        all_tokens = mapping.get_all_tokens()
        # Sort by token length descending to handle cases like [PERSON_10] before [PERSON_1]
        sorted_tokens = sorted(all_tokens.keys(), key=len, reverse=True)

        for token in sorted_tokens:
            real_value = all_tokens[token]
            result = result.replace(token, real_value)

        return result

    def _anonymize_emails(self, text: str, mapping: TokenMapping) -> str:
        """Anonymize all email addresses in text."""
        def replace_email(match: re.Match[str]) -> str:
            email = match.group(0)
            return mapping.add_email(email)

        return EMAIL_PATTERN.sub(replace_email, text)

    def _anonymize_phones(self, text: str, mapping: TokenMapping) -> str:
        """Anonymize all phone numbers in text."""
        result = text

        for pattern in PHONE_PATTERNS:
            def replace_phone(match: re.Match[str]) -> str:
                phone = match.group(0)
                return mapping.add_phone(phone)

            result = pattern.sub(replace_phone, result)

        return result

    def _anonymize_known_names(
        self,
        text: str,
        known_names: Set[str],
        mapping: TokenMapping,
    ) -> str:
        """Anonymize names that are known entities."""
        result = text

        # Sort by length descending to handle longer names first
        # e.g., "Sarah Johnson" before "Sarah"
        sorted_names = sorted(known_names, key=len, reverse=True)

        for name in sorted_names:
            if not name:
                continue

            # Check if this name appears in the text (case-insensitive)
            pattern = re.compile(r'\b' + re.escape(name) + r'\b', re.IGNORECASE)
            if pattern.search(result):
                token = mapping.add_person(name)
                result = pattern.sub(token, result)

        return result

    async def _get_known_entity_names(self, user_id: str) -> Set[str]:
        """Get all known entity names from Neo4j for this user."""
        if not self._graph or not self._graph.is_connected:
            return set()

        try:
            cypher = """
            MATCH (e:Entity {user_id: $user_id})
            WHERE e.canonical_name IS NOT NULL
            RETURN DISTINCT e.canonical_name AS name
            """
            results = await self._graph.query(cypher, {"user_id": user_id})

            names = set()
            for record in results:
                name = record.get("name")
                if name:
                    names.add(name)
                    # Also add individual parts of multi-word names
                    parts = name.split()
                    if len(parts) > 1:
                        for part in parts:
                            if len(part) > 2:  # Skip initials
                                names.add(part)

            return names
        except Exception as e:
            logger.warning("failed_to_get_entity_names", error=str(e))
            return set()

    async def _extract_names_with_llm(self, text: str) -> List[str]:
        """Use LLM to extract person names not already tokenized."""
        if not self._llm:
            return []

        try:
            prompt = NER_EXTRACTION_PROMPT.format(text=text)
            response = await self._llm.generate(
                prompt=prompt,
                temperature=0.0,  # Deterministic for NER
                max_tokens=500,
            )

            # Parse JSON array from response
            import json

            # Clean up response - find the JSON array
            response = response.strip()
            # Handle case where LLM adds extra text
            if "[" in response:
                start = response.index("[")
                end = response.rindex("]") + 1
                json_str = response[start:end]
                names = json.loads(json_str)

                # Filter out any tokens that were already added
                filtered_names = [
                    name for name in names
                    if isinstance(name, str) and not name.startswith("[")
                ]

                logger.debug(
                    "llm_ner_extracted_names",
                    count=len(filtered_names),
                    names=filtered_names,
                )
                return filtered_names
            else:
                logger.debug("llm_ner_no_names_found")
                return []

        except Exception as e:
            logger.warning("llm_ner_extraction_failed", error=str(e))
            return []


# ==============================================================================
# Factory Function
# ==============================================================================


def get_anonymization_service(
    graph: Optional[Neo4jService] = None,
    llm: Optional[LLMProvider] = None,
) -> AnonymizationService:
    """Get an anonymization service instance.

    Args:
        graph: Optional Neo4j service for entity lookup
        llm: Optional LLM provider for NER

    Returns:
        Configured AnonymizationService instance
    """
    return AnonymizationService(graph=graph, llm=llm)
