"""LLM-based extraction logic for Episode records.

Contains the prompt templates, LLM interaction, and response parsing
for extracting events from unstructured content like emails and notes.
"""

import json
import structlog
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from backend.agents.llm_provider import LLMProvider
from backend.memory.schemas.episode import (
    EmotionalValence,
    EpisodeRecord,
    EventType,
    LocationType,
    Significance,
)

logger = structlog.get_logger(__name__)

# Maximum content length for LLM extraction to avoid token limits
MAX_CONTENT_LENGTH = 8000


class ExtractionError(Exception):
    """Raised when extraction fails due to an error (not just empty results)."""

    pass


EVENT_EXTRACTION_PROMPT = """
Analyze the following content and extract any significant events or episodes.

Content:
{content}

Source type: {source_type}

For each event, provide:
- event_type: meeting, conversation, milestone, experience
- summary: Brief description of the event
- occurred_at: When it happened (ISO format if available)
- location: Where it happened
- location_type: physical, virtual, unknown
- participants: List of people involved
- significance: major, moderate, minor
- emotional_valence: positive, negative, neutral, mixed
- confidence: 0.0-1.0

Return JSON array:
[
  {{
    "event_type": "meeting",
    "summary": "Project kickoff meeting for Atlas initiative",
    "occurred_at": "2024-12-15T14:00:00Z",
    "location": "Conference Room A",
    "location_type": "physical",
    "participants": ["John Smith", "Jane Doe"],
    "significance": "major",
    "emotional_valence": "positive",
    "confidence": 0.9
  }}
]
"""


class EventLLMExtractor:
    """Handles LLM-based extraction of Episode records from unstructured content.

    Processes emails, notes, and other text sources to extract events
    using LLM analysis and structured prompts.
    """

    def __init__(self, llm_provider: LLMProvider):
        """Initialize the EventLLMExtractor.

        Args:
            llm_provider: LLM provider for extraction
        """
        self._llm = llm_provider

    async def extract_with_llm(
        self,
        raw_data: Dict[str, Any],
        source_type: str,
        user_id: str,
        raise_on_error: bool = False,
    ) -> List[EpisodeRecord]:
        """Extract Episode records using LLM for unstructured content.

        Args:
            raw_data: Raw content data (email, note, etc.)
            source_type: Type of source
            user_id: Owner user ID
            raise_on_error: If True, raise ExtractionError on LLM failure.
                If False (default), return empty list and log error.

        Returns:
            List of extracted EpisodeRecord instances

        Raises:
            ExtractionError: If raise_on_error=True and LLM extraction fails.
        """
        # Build content string from raw data
        content = self._build_content_string(raw_data, source_type)

        if not content:
            return []

        # Limit content length to avoid exceeding LLM token limits
        if len(content) > MAX_CONTENT_LENGTH:
            logger.debug(
                f"Content truncated from {len(content)} to {MAX_CONTENT_LENGTH} chars"
            )
            content = content[:MAX_CONTENT_LENGTH]

        # Format prompt
        prompt = EVENT_EXTRACTION_PROMPT.format(
            content=content,
            source_type=source_type,
        )

        try:
            # Call LLM for extraction
            response = await self._llm.generate(
                prompt=prompt,
                system_prompt="You are an event extraction assistant. Extract events from content and return valid JSON.",
                temperature=0.3,
                max_tokens=2000,
            )

            # Parse JSON response
            events_data = self._parse_llm_response(response)

            # Create episode records
            episodes = []
            for event_data in events_data:
                episode = self._create_episode_from_llm(
                    event_data,
                    user_id,
                    source_type,
                    raw_data.get("id"),
                )
                if episode:
                    episodes.append(episode)

            return episodes

        except Exception as e:
            logger.error("LLM extraction failed", error=str(e))
            if raise_on_error:
                raise ExtractionError(f"LLM extraction failed: {e}") from e
            return []

    def _create_episode_from_llm(
        self,
        llm_output: Dict[str, Any],
        user_id: str,
        source_type: str,
        source_id: Optional[str] = None,
    ) -> Optional[EpisodeRecord]:
        """Create an Episode record from LLM extraction output.

        Args:
            llm_output: Dictionary from LLM JSON response
            user_id: Owner user ID
            source_type: Type of source
            source_id: Optional source record ID

        Returns:
            EpisodeRecord instance or None if invalid
        """
        try:
            # Parse event type
            event_type_str = llm_output.get("event_type", "other").lower()
            event_type = self._parse_event_type(event_type_str)

            # Parse occurred_at
            occurred_at = None
            occurred_at_str = llm_output.get("occurred_at")
            if occurred_at_str:
                try:
                    # Handle various ISO formats
                    occurred_at = datetime.fromisoformat(
                        occurred_at_str.replace("Z", "+00:00")
                    )
                except ValueError:
                    logger.warning("Could not parse occurred_at", value=occurred_at_str)

            # Parse location type
            location_type_str = llm_output.get("location_type", "unknown").lower()
            location_type = self._parse_location_type(location_type_str)

            # Parse significance
            significance_str = llm_output.get("significance", "minor").lower()
            significance = self._parse_significance(significance_str)

            # Parse emotional valence
            valence_str = llm_output.get("emotional_valence", "neutral").lower()
            emotional_valence = self._parse_emotional_valence(valence_str)

            # Get confidence
            confidence = float(llm_output.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))  # Clamp to 0-1

            # Get participants
            participant_names = llm_output.get("participants", [])
            if isinstance(participant_names, str):
                participant_names = [participant_names]

            return EpisodeRecord.create(
                user_id=user_id,
                summary=llm_output.get("summary", "Unknown event"),
                event_type=event_type,
                occurred_at=occurred_at,
                location=llm_output.get("location"),
                location_type=location_type,
                participant_names=participant_names,
                significance=significance,
                emotional_valence=emotional_valence,
                confidence=confidence,
                source_type=source_type,
                source_id=source_id,
            )

        except Exception as e:
            logger.error("Failed to create episode from LLM output", error=str(e))
            return None

    def _build_content_string(
        self,
        raw_data: Dict[str, Any],
        source_type: str,
    ) -> str:
        """Build content string from raw data for LLM extraction.

        Args:
            raw_data: Raw data dictionary
            source_type: Type of source

        Returns:
            Content string for LLM prompt
        """
        if source_type in ("email", "gmail"):
            parts = []
            if raw_data.get("subject"):
                parts.append(f"Subject: {raw_data['subject']}")
            if raw_data.get("from"):
                parts.append(f"From: {raw_data['from']}")
            if raw_data.get("to"):
                parts.append(f"To: {raw_data['to']}")
            if raw_data.get("date"):
                parts.append(f"Date: {raw_data['date']}")
            if raw_data.get("body"):
                parts.append(f"\n{raw_data['body']}")
            elif raw_data.get("snippet"):
                parts.append(f"\n{raw_data['snippet']}")
            return "\n".join(parts)

        # Generic handling
        if isinstance(raw_data, dict):
            return json.dumps(raw_data, indent=2, default=str)
        return str(raw_data)

    def _parse_llm_response(self, response: str) -> List[Dict[str, Any]]:
        """Parse LLM response to extract JSON array.

        Args:
            response: Raw LLM response string

        Returns:
            List of event dictionaries
        """
        # Try to find JSON array in response
        try:
            # First try direct parsing
            data = json.loads(response)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict):
                return [data]
        except json.JSONDecodeError:
            pass

        # Try to extract JSON from markdown code blocks
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", response)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict):
                    return [data]
            except json.JSONDecodeError:
                pass

        # Try to find JSON array in text
        array_match = re.search(r"\[\s*\{[\s\S]*\}\s*\]", response)
        if array_match:
            try:
                return json.loads(array_match.group())
            except json.JSONDecodeError:
                pass

        logger.warning("Could not parse LLM response as JSON", response_preview=response[:200])
        return []

    def _parse_event_type(self, type_str: str) -> EventType:
        """Parse event type string to enum."""
        mapping = {
            "meeting": EventType.MEETING,
            "conversation": EventType.CONVERSATION,
            "milestone": EventType.MILESTONE,
            "experience": EventType.EXPERIENCE,
            "task": EventType.TASK,
            "travel": EventType.TRAVEL,
        }
        return mapping.get(type_str, EventType.OTHER)

    def _parse_location_type(self, type_str: str) -> LocationType:
        """Parse location type string to enum."""
        mapping = {
            "physical": LocationType.PHYSICAL,
            "virtual": LocationType.VIRTUAL,
        }
        return mapping.get(type_str, LocationType.UNKNOWN)

    def _parse_significance(self, sig_str: str) -> Significance:
        """Parse significance string to enum."""
        mapping = {
            "major": Significance.MAJOR,
            "moderate": Significance.MODERATE,
            "minor": Significance.MINOR,
        }
        return mapping.get(sig_str, Significance.MINOR)

    def _parse_emotional_valence(self, valence_str: str) -> EmotionalValence:
        """Parse emotional valence string to enum."""
        mapping = {
            "positive": EmotionalValence.POSITIVE,
            "negative": EmotionalValence.NEGATIVE,
            "neutral": EmotionalValence.NEUTRAL,
            "mixed": EmotionalValence.MIXED,
        }
        return mapping.get(valence_str, EmotionalValence.NEUTRAL)
