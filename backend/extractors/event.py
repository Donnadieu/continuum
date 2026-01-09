"""Event/Episode extractor from raw artifacts.

Extracts Episode records from calendar events, emails, and other
time-based data sources. Uses structured extraction for calendar data
and LLM-based extraction for unstructured content like emails.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
import json
import re
import logging

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.storage.interface import StorageService, get_storage_service
from backend.graph.service import Neo4jService
from backend.memory.schemas.episode import (
    EpisodeRecord,
    EventType,
    LocationType,
    Significance,
    EmotionalValence,
)
from backend.memory.schemas.base import create_urn

logger = logging.getLogger(__name__)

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


class EventExtractor:
    """Extract Episode records from raw artifacts.

    Processes calendar events, emails, and other sources to create
    structured Episode records. Uses structured extraction for
    well-formed data (calendar) and LLM extraction for unstructured
    content (emails, notes).
    """

    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        storage_service: Optional[StorageService] = None,
        graph_service: Optional[Neo4jService] = None,
    ):
        """Initialize the EventExtractor.

        Args:
            llm_provider: LLM provider for unstructured extraction
            storage_service: Storage service for reading/writing records
            graph_service: Neo4j service for creating graph relationships
        """
        self._llm = llm_provider
        self._storage = storage_service
        self._graph = graph_service

    @property
    def llm(self) -> LLMProvider:
        """Get LLM provider, initializing if needed."""
        if self._llm is None:
            self._llm = get_llm_provider()
        return self._llm

    @property
    def storage(self) -> StorageService:
        """Get storage service, initializing if needed."""
        if self._storage is None:
            self._storage = get_storage_service()
        return self._storage

    @property
    def graph(self) -> Optional[Neo4jService]:
        """Get graph service (may be None if not configured)."""
        return self._graph

    async def extract_from_raw(
        self,
        raw_data: Dict[str, Any],
        source_type: str,
        user_id: str,
    ) -> List[EpisodeRecord]:
        """Extract Episode records from raw artifact data.

        Routes to appropriate extraction method based on source type.

        Args:
            raw_data: The raw data from the source
            source_type: Type of source (calendar, email, etc.)
            user_id: Owner user ID

        Returns:
            List of extracted EpisodeRecord instances
        """
        if source_type == "calendar":
            return await self._extract_from_calendar(raw_data, user_id)
        elif source_type in ("email", "gmail"):
            return await self._extract_with_llm(raw_data, source_type, user_id)
        else:
            # Default to LLM extraction for unknown types
            return await self._extract_with_llm(raw_data, source_type, user_id)

    async def _extract_from_calendar(
        self,
        calendar_data: Dict[str, Any],
        user_id: str,
    ) -> List[EpisodeRecord]:
        """Extract Episode records from calendar event data.

        Structured extraction - no LLM needed for well-formed calendar data.

        Args:
            calendar_data: Calendar event data (Google Calendar format)
            user_id: Owner user ID

        Returns:
            List of extracted EpisodeRecord instances
        """
        episodes: List[EpisodeRecord] = []

        # Handle both single event and list of events
        events = calendar_data.get("items", [calendar_data])
        if not isinstance(events, list):
            events = [events]

        for event in events:
            # Skip cancelled events
            if event.get("status") == "cancelled":
                continue

            # Extract summary
            summary = event.get("summary", "Untitled Event")

            # Parse start/end times
            start_time = self._parse_calendar_time(event.get("start", {}))
            end_time = self._parse_calendar_time(event.get("end", {}))

            # Extract location
            location = event.get("location")
            location_type = self._determine_location_type(event)

            # Extract participants from attendees
            participant_names = []
            attendees = event.get("attendees", [])
            for attendee in attendees:
                name = attendee.get("displayName") or attendee.get("email", "")
                if name and not attendee.get("self", False):
                    participant_names.append(name)

            # Add organizer if not self
            organizer = event.get("organizer", {})
            if not organizer.get("self", False):
                organizer_name = organizer.get("displayName") or organizer.get("email", "")
                if organizer_name and organizer_name not in participant_names:
                    participant_names.append(organizer_name)

            # Determine significance from event properties
            significance = self._determine_calendar_significance(event)

            # Create episode record
            episode = EpisodeRecord.create(
                user_id=user_id,
                summary=summary,
                event_type=EventType.MEETING,
                occurred_at=start_time,
                ended_at=end_time,
                location=location,
                location_type=location_type,
                participant_names=participant_names,
                significance=significance,
                emotional_valence=EmotionalValence.NEUTRAL,
                confidence=0.95,  # High confidence for structured data
                source_type="calendar",
                source_id=event.get("id"),
            )
            episodes.append(episode)

        return episodes

    async def _extract_with_llm(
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
            response = await self.llm.generate(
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
            logger.error(f"LLM extraction failed: {e}")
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
                    logger.warning(f"Could not parse occurred_at: {occurred_at_str}")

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
            logger.error(f"Failed to create episode from LLM output: {e}")
            return None

    def _parse_calendar_time(
        self,
        time_obj: Dict[str, Any],
    ) -> Optional[datetime]:
        """Parse calendar time objects.

        Calendar events may have dateTime (for timed events) or date
        (for all-day events).

        Args:
            time_obj: Calendar time object with dateTime or date key

        Returns:
            Parsed datetime or None
        """
        if not time_obj:
            return None

        # Try dateTime first (timed events)
        date_time_str = time_obj.get("dateTime")
        if date_time_str:
            try:
                return datetime.fromisoformat(date_time_str.replace("Z", "+00:00"))
            except ValueError:
                logger.warning(f"Could not parse dateTime: {date_time_str}")

        # Fall back to date (all-day events)
        date_str = time_obj.get("date")
        if date_str:
            try:
                return datetime.fromisoformat(date_str)
            except ValueError:
                logger.warning(f"Could not parse date: {date_str}")

        return None

    def _significance_to_score(self, significance: str) -> float:
        """Convert significance string to numeric score.

        Args:
            significance: String value (major, moderate, minor)

        Returns:
            Numeric score (0.9, 0.5, 0.2)
        """
        mapping = {
            "major": 0.9,
            "moderate": 0.5,
            "minor": 0.2,
        }
        return mapping.get(significance.lower(), 0.2)

    async def process_calendar_files(
        self,
        user_id: UUID,
        file_ids: Optional[List[str]] = None,
    ) -> List[EpisodeRecord]:
        """Batch process calendar raw files from storage.

        Args:
            user_id: User ID to process files for
            file_ids: Optional list of specific file IDs to process

        Returns:
            List of all extracted EpisodeRecord instances
        """
        all_episodes: List[EpisodeRecord] = []

        # If specific files provided, process those
        # Otherwise would need to list files from storage
        if file_ids:
            for file_id in file_ids:
                try:
                    # Build path for raw calendar data
                    path = f"users/{user_id}/raw/calendar/{file_id}.json"
                    # Note: storage.read_raw would need to be implemented
                    # For now, this is a placeholder for the pattern
                    logger.info(f"Processing calendar file: {path}")
                except Exception as e:
                    logger.error(f"Failed to process calendar file {file_id}: {e}")
                    continue

        return all_episodes

    async def create_participant_edges(
        self,
        episode: EpisodeRecord,
        person_ids: Dict[str, str],
    ) -> None:
        """Create PARTICIPATED_IN edges in Neo4j.

        Links Person nodes to Episode nodes in the graph.

        Args:
            episode: The Episode record
            person_ids: Mapping of participant names to Person URNs
        """
        if not self.graph or not self.graph.is_connected:
            logger.warning("Neo4j not connected, skipping edge creation")
            return

        # First, index the episode as a node
        episode_properties = {
            "summary": episode.summary,
            "event_type": episode.event_type.value,
            "occurred_at": episode.occurred_at.isoformat() if episode.occurred_at else None,
            "location": episode.location,
            "significance": episode.significance.value,
            "significance_score": episode.significance_score,
        }

        await self.graph.index_record(
            record_id=episode.id,
            record_type="Episode",
            user_id=episode.user_id,
            properties=episode_properties,
        )

        # Create PARTICIPATED_IN edges from Person to Episode
        for name, person_id in person_ids.items():
            try:
                await self.graph.create_relationship(
                    from_id=person_id,
                    from_type="Entity",
                    to_id=episode.id,
                    to_type="Episode",
                    relationship_type="PARTICIPATED_IN",
                    properties={
                        "participant_name": name,
                        "created_at": datetime.utcnow().isoformat(),
                    },
                )
                logger.debug(f"Created PARTICIPATED_IN edge: {person_id} -> {episode.id}")
            except Exception as e:
                logger.error(f"Failed to create edge for {name}: {e}")

    # Helper methods

    def _determine_location_type(
        self,
        event: Dict[str, Any],
    ) -> LocationType:
        """Determine if event location is physical or virtual.

        Args:
            event: Calendar event data

        Returns:
            LocationType enum value
        """
        location = event.get("location", "").lower()
        conference_data = event.get("conferenceData")

        # Check for video conferencing
        if conference_data:
            return LocationType.VIRTUAL

        # Check location string for virtual indicators
        virtual_indicators = [
            "zoom", "meet.google", "teams", "webex",
            "hangout", "video call", "virtual", "online",
        ]
        for indicator in virtual_indicators:
            if indicator in location:
                return LocationType.VIRTUAL

        # If there's a location string, assume physical
        if location:
            return LocationType.PHYSICAL

        return LocationType.UNKNOWN

    def _determine_calendar_significance(
        self,
        event: Dict[str, Any],
    ) -> Significance:
        """Determine significance of a calendar event.

        Args:
            event: Calendar event data

        Returns:
            Significance enum value
        """
        # High importance events
        summary = event.get("summary", "").lower()
        description = event.get("description", "").lower()

        major_indicators = [
            "kickoff", "launch", "review", "all-hands",
            "interview", "presentation", "demo", "board",
            "executive", "important", "critical", "urgent",
        ]

        for indicator in major_indicators:
            if indicator in summary or indicator in description:
                return Significance.MAJOR

        # Check number of attendees (many attendees = more significant)
        attendees = event.get("attendees", [])
        if len(attendees) > 10:
            return Significance.MAJOR
        elif len(attendees) > 3:
            return Significance.MODERATE

        # Check duration (longer events tend to be more significant)
        start = self._parse_calendar_time(event.get("start", {}))
        end = self._parse_calendar_time(event.get("end", {}))
        if start and end:
            duration = (end - start).total_seconds() / 3600  # hours
            if duration >= 2:
                return Significance.MODERATE

        return Significance.MINOR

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
        json_match = re.search(r'```(?:json)?\s*([\s\S]*?)```', response)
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
        array_match = re.search(r'\[\s*\{[\s\S]*\}\s*\]', response)
        if array_match:
            try:
                return json.loads(array_match.group())
            except json.JSONDecodeError:
                pass

        logger.warning(f"Could not parse LLM response as JSON: {response[:200]}")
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
