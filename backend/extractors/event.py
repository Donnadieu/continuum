"""Event/Episode extractor from raw artifacts.

Extracts Episode records from calendar events, emails, and other
time-based data sources. Uses structured extraction for calendar data
and delegates to EventLLMExtractor for unstructured content like emails.
"""

import structlog
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.extractors.event_llm import (
    EVENT_EXTRACTION_PROMPT,
    EventLLMExtractor,
    ExtractionError,
)
from backend.graph.service import Neo4jService
from backend.memory.schemas.episode import (
    EmotionalValence,
    EpisodeRecord,
    EventType,
    LocationType,
    Significance,
)
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger(__name__)

# Re-export for backward compatibility
__all__ = ["EventExtractor", "ExtractionError", "EVENT_EXTRACTION_PROMPT"]


class EventExtractor:
    """Extract Episode records from raw artifacts.

    Uses structured extraction for calendar data and LLM for emails/notes.
    """

    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        storage_service: Optional[StorageService] = None,
        graph_service: Optional[Neo4jService] = None,
    ):
        self._llm = llm_provider
        self._storage = storage_service
        self._graph = graph_service
        self._llm_extractor: Optional[EventLLMExtractor] = None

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

    @property
    def llm_extractor(self) -> EventLLMExtractor:
        """Get LLM extractor, initializing if needed."""
        if self._llm_extractor is None:
            self._llm_extractor = EventLLMExtractor(self.llm)
        return self._llm_extractor

    async def extract_from_raw(
        self, raw_data: Dict[str, Any], source_type: str, user_id: str
    ) -> List[EpisodeRecord]:
        """Extract Episode records from raw artifact data."""
        if source_type == "calendar":
            return await self._extract_from_calendar(raw_data, user_id)
        return await self._extract_with_llm(raw_data, source_type, user_id)

    async def _extract_from_calendar(
        self, calendar_data: Dict[str, Any], user_id: str
    ) -> List[EpisodeRecord]:
        """Extract Episode records from calendar event data (structured)."""
        episodes: List[EpisodeRecord] = []
        events = calendar_data.get("items", [calendar_data])
        if not isinstance(events, list):
            events = [events]

        for event in events:
            if event.get("status") == "cancelled":
                continue

            participant_names = self._extract_participants(event)
            episode = EpisodeRecord.create(
                user_id=user_id,
                summary=event.get("summary") or "Untitled Event",
                event_type=EventType.MEETING,
                occurred_at=self._parse_calendar_time(event.get("start", {})),
                ended_at=self._parse_calendar_time(event.get("end", {})),
                location=event.get("location"),
                location_type=self._determine_location_type(event),
                participant_names=participant_names,
                significance=self._determine_calendar_significance(event),
                emotional_valence=EmotionalValence.NEUTRAL,
                confidence=0.95,
                source_type="calendar",
                source_id=event.get("id"),
            )
            episodes.append(episode)

        return episodes

    def _extract_participants(self, event: Dict[str, Any]) -> List[str]:
        """Extract participant names from calendar event."""
        participant_names = []
        for attendee in event.get("attendees", []):
            name = attendee.get("displayName") or attendee.get("email", "")
            if name and not attendee.get("self", False):
                participant_names.append(name)

        organizer = event.get("organizer", {})
        if not organizer.get("self", False):
            organizer_name = organizer.get("displayName") or organizer.get("email", "")
            if organizer_name and organizer_name not in participant_names:
                participant_names.append(organizer_name)

        return participant_names

    async def _extract_with_llm(
        self,
        raw_data: Dict[str, Any],
        source_type: str,
        user_id: str,
        raise_on_error: bool = False,
    ) -> List[EpisodeRecord]:
        """Delegate LLM extraction to EventLLMExtractor."""
        return await self.llm_extractor.extract_with_llm(
            raw_data, source_type, user_id, raise_on_error
        )

    def _create_episode_from_llm(
        self,
        llm_output: Dict[str, Any],
        user_id: str,
        source_type: str,
        source_id: Optional[str] = None,
    ) -> Optional[EpisodeRecord]:
        """Create Episode from LLM output (backward compatibility)."""
        return self.llm_extractor._create_episode_from_llm(
            llm_output, user_id, source_type, source_id
        )

    def _parse_calendar_time(self, time_value: Any) -> Optional[datetime]:
        """Parse calendar time - handles both dict format and string format.

        Supports:
        - Dict with dateTime key: {"dateTime": "2024-01-15T10:00:00Z"}
        - Dict with date key: {"date": "2024-01-15"}
        - Direct string: "2024-01-15T10:00:00Z" or "2024-01-15"
        """
        if not time_value:
            return None

        # Handle string format directly (from our sync)
        if isinstance(time_value, str):
            try:
                return datetime.fromisoformat(time_value.replace("Z", "+00:00"))
            except ValueError:
                logger.warning("Could not parse time string", value=time_value)
                return None

        # Handle dict format (from Google API directly)
        if isinstance(time_value, dict):
            date_time_str = time_value.get("dateTime")
            if date_time_str:
                try:
                    return datetime.fromisoformat(date_time_str.replace("Z", "+00:00"))
                except ValueError:
                    logger.warning("Could not parse dateTime", value=date_time_str)

            date_str = time_value.get("date")
            if date_str:
                try:
                    return datetime.fromisoformat(date_str)
                except ValueError:
                    logger.warning("Could not parse date", value=date_str)

        return None

    def _significance_to_score(self, significance: str) -> float:
        """Convert significance string to numeric score."""
        return {"major": 0.9, "moderate": 0.5, "minor": 0.2}.get(
            significance.lower(), 0.2
        )

    async def process_calendar_files(
        self, user_id: UUID, file_ids: Optional[List[str]] = None
    ) -> List[EpisodeRecord]:
        """Batch process calendar raw files from storage."""
        all_episodes: List[EpisodeRecord] = []
        if file_ids:
            for file_id in file_ids:
                try:
                    path = f"users/{user_id}/raw/calendar/{file_id}.json"
                    logger.info("Processing calendar file", path=path)
                except Exception as e:
                    logger.error("Failed to process calendar file", file_id=file_id, error=str(e))
        return all_episodes

    async def create_participant_edges(
        self, episode: EpisodeRecord, person_ids: Dict[str, str]
    ) -> None:
        """Create PARTICIPATED_IN edges in Neo4j."""
        if not self.graph or not self.graph.is_connected:
            logger.warning("Neo4j not connected, skipping edge creation")
            return

        episode_properties = {
            "summary": episode.summary,
            "event_type": episode.event_type.value,
            "occurred_at": (
                episode.occurred_at.isoformat() if episode.occurred_at else None
            ),
            "location": episode.location,
            "significance": episode.significance.value,
            "significance_score": episode.significance_score,
        }

        await self.graph.index_record(
            record_id=episode.id,
            record_type="EpisodeRecord",
            user_id=episode.user_id,
            properties=episode_properties,
        )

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
                logger.debug("Created PARTICIPATED_IN edge", from_id=person_id, to_id=episode.id)
            except Exception as e:
                logger.error("Failed to create edge", participant_name=name, error=str(e))

    def _determine_location_type(self, event: Dict[str, Any]) -> LocationType:
        """Determine if event location is physical or virtual."""
        location = (event.get("location") or "").lower()
        if event.get("conferenceData"):
            return LocationType.VIRTUAL

        virtual_indicators = [
            "zoom", "meet.google", "teams", "webex",
            "hangout", "video call", "virtual", "online",
        ]
        if any(ind in location for ind in virtual_indicators):
            return LocationType.VIRTUAL

        return LocationType.PHYSICAL if location else LocationType.UNKNOWN

    def _determine_calendar_significance(self, event: Dict[str, Any]) -> Significance:
        """Determine significance of a calendar event."""
        summary = (event.get("summary") or "").lower()
        description = (event.get("description") or "").lower()
        text = summary + " " + description

        major_indicators = [
            "kickoff", "launch", "review", "all-hands", "interview",
            "presentation", "demo", "board", "executive",
            "important", "critical", "urgent",
        ]
        if any(ind in text for ind in major_indicators):
            return Significance.MAJOR

        attendees = event.get("attendees", [])
        if len(attendees) > 10:
            return Significance.MAJOR
        if len(attendees) > 3:
            return Significance.MODERATE

        start = self._parse_calendar_time(event.get("start", {}))
        end = self._parse_calendar_time(event.get("end", {}))
        if start and end:
            duration_hours = (end - start).total_seconds() / 3600
            if duration_hours >= 2:
                return Significance.MODERATE

        return Significance.MINOR
