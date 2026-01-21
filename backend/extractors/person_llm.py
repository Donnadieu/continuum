"""LLM extraction logic for person entities.

Contains the LLM prompts, parsing, and content extraction functions
used by PersonExtractor. Split from person.py to separate concerns.
"""

import json
import structlog
import re
from typing import Any

logger = structlog.get_logger(__name__)


# LLM prompt for person extraction
PERSON_EXTRACTION_PROMPT = """
Analyze the following content and extract information about people mentioned.

For each person, provide:
- name: Full name as mentioned
- email: Email address if available
- role: Their role/title if mentioned
- organization: Company/organization if mentioned
- context: How they relate to the content (sender, attendee, mentioned, etc.)
- confidence: How confident you are (0.0-1.0)

Content:
{content}

Source type: {source_type}

Return JSON array of people:
[
  {{
    "name": "John Smith",
    "email": "john@example.com",
    "role": "Product Manager",
    "organization": "Acme Corp",
    "context": "email sender",
    "confidence": 0.95
  }}
]

If no people found, return empty array: []
"""


class PersonLLMExtractor:
    """LLM-based extraction logic for person entities.

    Handles:
    - Content extraction from raw data
    - LLM prompt construction
    - Response parsing
    - Excerpt extraction
    - Claim text building
    """

    def extract_content(self, raw_data: dict[str, Any]) -> str:
        """Extract text content from raw data structure.

        Handles various data formats by looking for common content fields.

        Args:
            raw_data: Dictionary containing raw artifact data.

        Returns:
            Extracted text content as a string.
        """
        # Try common content field names
        content_fields = ["content", "body", "text", "message", "description", "snippet"]

        for field in content_fields:
            if field in raw_data and raw_data[field]:
                return str(raw_data[field])

        # If structured data, try to build content from multiple fields
        parts = []

        # Email-specific fields
        if raw_data.get("subject"):
            parts.append(f"Subject: {raw_data['subject']}")
        if raw_data.get("from"):
            parts.append(f"From: {raw_data['from']}")
        if raw_data.get("to"):
            parts.append(f"To: {raw_data['to']}")

        # Calendar-specific fields
        if raw_data.get("title"):
            parts.append(f"Title: {raw_data['title']}")
        if raw_data.get("attendees"):
            attendees = raw_data["attendees"]
            if isinstance(attendees, list) and attendees:
                parts.append(f"Attendees: {', '.join(str(a) for a in attendees)}")

        # Contact-specific fields
        if raw_data.get("name"):
            parts.append(f"Name: {raw_data['name']}")
        if raw_data.get("email"):
            parts.append(f"Email: {raw_data['email']}")
        if raw_data.get("organization"):
            parts.append(f"Organization: {raw_data['organization']}")

        return "\n".join(parts)

    def parse_llm_response(self, response: str) -> list[dict[str, Any]]:
        """Parse JSON array from LLM response.

        Handles various response formats including markdown code blocks.

        Args:
            response: Raw LLM response string.

        Returns:
            List of extracted person dictionaries.
        """
        # Strip markdown code blocks if present
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.startswith("```"):
            response = response[3:]
        if response.endswith("```"):
            response = response[:-3]
        response = response.strip()

        try:
            result = json.loads(response)
            if isinstance(result, list):
                return result
            return []
        except json.JSONDecodeError as e:
            logger.warning("Failed to parse LLM response as JSON", error=str(e))
            return []

    def get_excerpt(
        self,
        content: str,
        name: str,
        context_chars: int = 150,
    ) -> str:
        """Extract relevant text excerpt around a name mention.

        Finds the name in the content and returns surrounding context.

        Args:
            content: Full text content to search.
            name: Person name to find.
            context_chars: Number of characters to include before/after.

        Returns:
            Excerpt string with surrounding context.
        """
        if not content or not name:
            return content[:context_chars * 2] if content else ""

        # Find the name in content (case-insensitive)
        pattern = re.escape(name)
        match = re.search(pattern, content, re.IGNORECASE)

        if match:
            start = max(0, match.start() - context_chars)
            end = min(len(content), match.end() + context_chars)

            excerpt = content[start:end]

            # Add ellipsis if truncated
            if start > 0:
                excerpt = "..." + excerpt
            if end < len(content):
                excerpt = excerpt + "..."

            return excerpt

        # Name not found - return beginning of content
        if len(content) > context_chars * 2:
            return content[: context_chars * 2] + "..."
        return content

    def build_claim_text(self, person_data: dict[str, Any]) -> str:
        """Build a natural language claim text from person data.

        Args:
            person_data: Extracted person information.

        Returns:
            Natural language claim string.
        """
        name = person_data.get("name", "Unknown person")
        parts = [f"{name} is a person"]

        if person_data.get("role"):
            parts.append(f"who works as {person_data['role']}")

        if person_data.get("organization"):
            parts.append(f"at {person_data['organization']}")

        if person_data.get("email"):
            parts.append(f"with email {person_data['email']}")

        return " ".join(parts) + "."

    def build_extraction_prompt(
        self,
        content: str,
        source_type: str,
        max_content_length: int = 10000,
    ) -> str:
        """Build the LLM prompt for person extraction.

        Args:
            content: Content to analyze.
            source_type: Type of source (email, calendar, etc.).
            max_content_length: Maximum content length to include.

        Returns:
            Formatted prompt string.
        """
        return PERSON_EXTRACTION_PROMPT.format(
            content=content[:max_content_length],
            source_type=source_type,
        )
