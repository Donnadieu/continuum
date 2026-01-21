"""LLM extraction logic for semantic knowledge facts.

Contains the LLM prompts, parsing, and content serialization
used by FactExtractor. Split from fact.py to separate concerns.
"""

import json
import structlog
import re
from typing import Any, Dict, List

logger = structlog.get_logger(__name__)


FACT_EXTRACTION_PROMPT = """
Analyze the following content and extract factual knowledge about the user.

Focus on:
- Skills and expertise demonstrated
- Projects being worked on
- Topics discussed frequently
- Preferences mentioned
- Professional or personal facts

Content:
{content}

For each fact, provide:
- domain: technology, business, personal, health, finance, etc.
- topic: Specific topic within domain
- fact: The knowledge statement (about the user)
- fact_type: skill, preference, project, relationship, experience
- confidence: 0.0-1.0

Return JSON array:
[
  {{
    "domain": "technology",
    "topic": "Python",
    "fact": "User is proficient in Python and uses it for data analysis",
    "fact_type": "skill",
    "confidence": 0.85
  }}
]

Only extract facts about the USER, not about other people.
If no relevant facts, return empty array: []
"""


class FactLLMExtractor:
    """LLM-based extraction logic for semantic knowledge facts.

    Handles:
    - Content serialization from raw data
    - LLM prompt construction
    - Response parsing
    - Excerpt finding
    """

    def serialize_content(self, raw_data: Dict[str, Any]) -> str:
        """Serialize raw data to text content for LLM analysis.

        Args:
            raw_data: Raw data dictionary to serialize.

        Returns:
            Text representation of the data.
        """
        # Try common text fields first
        text_fields = ["content", "body", "text", "message", "description", "summary", "subject"]
        parts = []

        for field in text_fields:
            if field in raw_data and raw_data[field]:
                value = raw_data[field]
                if isinstance(value, str) and value.strip():
                    parts.append(f"{field}: {value}")
                elif isinstance(value, dict):
                    parts.append(f"{field}: {json.dumps(value)}")

        if parts:
            return "\n\n".join(parts)

        # Fall back to JSON serialization, but filter out empty values
        filtered_data = {
            k: v for k, v in raw_data.items()
            if v and (not isinstance(v, str) or v.strip())
        }
        if not filtered_data:
            return ""

        try:
            return json.dumps(filtered_data, indent=2, default=str)
        except (TypeError, ValueError) as e:
            logger.debug("JSON serialization failed for filtered_data", error=str(e))
            return str(filtered_data) if filtered_data else ""

    def parse_llm_response(self, response: str) -> List[Dict[str, Any]]:
        """Parse LLM response to extract fact dictionaries.

        Args:
            response: Raw LLM response string.

        Returns:
            List of fact dictionaries.
        """
        if not response:
            return []

        # Try to find JSON array in response
        response = response.strip()

        # Handle markdown code blocks
        if "```json" in response:
            match = re.search(r"```json\s*(.*?)\s*```", response, re.DOTALL)
            if match:
                response = match.group(1)
        elif "```" in response:
            match = re.search(r"```\s*(.*?)\s*```", response, re.DOTALL)
            if match:
                response = match.group(1)

        # Try to find array in response
        array_match = re.search(r"\[.*\]", response, re.DOTALL)
        if array_match:
            response = array_match.group(0)

        try:
            data = json.loads(response)
            if isinstance(data, list):
                return [
                    item for item in data
                    if isinstance(item, dict) and "fact" in item
                ]
            return []
        except json.JSONDecodeError:
            logger.warning("Failed to parse LLM response as JSON", response_preview=response[:200])
            return []

    def find_excerpt(
        self,
        content: str,
        fact: str,
        window_size: int = 200,
    ) -> str:
        """Find relevant excerpt that supports the fact using sliding window approach.

        Searches for keywords from the fact in the content and returns
        a window of text around the best match.

        Args:
            content: Full content to search in.
            fact: The fact statement to find support for.
            window_size: Size of the excerpt window in characters.

        Returns:
            Excerpt string from the content, or truncated content if no match found.
        """
        if not content or not fact:
            return content[:window_size] if content else ""

        # Extract keywords from fact (words longer than 3 chars)
        stopwords = {"user", "the", "and", "for", "with", "from", "that", "this", "have", "has"}
        keywords = [
            word.lower()
            for word in re.findall(r"\b\w+\b", fact)
            if len(word) > 3 and word.lower() not in stopwords
        ]

        if not keywords:
            return content[:window_size]

        content_lower = content.lower()
        best_score = 0
        best_position = 0

        # Sliding window to find best match
        half_window = window_size // 2
        for i in range(0, len(content), 50):  # Step by 50 chars for efficiency
            window_start = max(0, i - half_window)
            window_end = min(len(content), i + half_window)
            window_text = content_lower[window_start:window_end]

            # Score based on keyword matches
            score = sum(1 for keyword in keywords if keyword in window_text)
            if score > best_score:
                best_score = score
                best_position = i

        if best_score == 0:
            # No keyword matches, return beginning of content
            return content[:window_size]

        # Extract window around best position
        start = max(0, best_position - half_window)
        end = min(len(content), best_position + half_window)

        # Adjust to word boundaries
        if start > 0:
            # Find next space after start
            space_pos = content.find(" ", start)
            if space_pos != -1 and space_pos < start + 20:
                start = space_pos + 1

        if end < len(content):
            # Find last space before end
            space_pos = content.rfind(" ", start, end)
            if space_pos != -1 and space_pos > end - 20:
                end = space_pos

        excerpt = content[start:end].strip()

        # Add ellipsis if truncated
        if start > 0:
            excerpt = "..." + excerpt
        if end < len(content):
            excerpt = excerpt + "..."

        return excerpt

    def build_extraction_prompt(
        self,
        content: str,
        max_content_length: int = 8000,
    ) -> str:
        """Build the LLM prompt for fact extraction.

        Args:
            content: Content to analyze.
            max_content_length: Maximum content length to include.

        Returns:
            Formatted prompt string.
        """
        return FACT_EXTRACTION_PROMPT.format(content=content[:max_content_length])
