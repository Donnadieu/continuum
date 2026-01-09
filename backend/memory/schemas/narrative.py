"""Autobiographical Narrative memory layer schemas.

Synthesized identity narratives from all memory layers.
Serializes to JSON in Storage following the Continuum Technical Spec v3.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

from backend.memory.schemas.base import CanonicalRecord, RefLink


class AutobiographicalNarrativeRecord(CanonicalRecord):
    """Synthesized identity narrative from all memory layers."""
    type_name: str = Field(alias='@type', default='AutobiographicalNarrative')
    version: int                # increments with each update
    identity_summary: str       # "Who am I?" synthesis
    life_chapters: Dict[str, Any] = {}      # major life periods
    key_relationships: Dict[str, Any] = {}  # important people
    core_values: Dict[str, Any] = {}        # derived from CoreValue
    defining_experiences: Dict[str, Any] = {}  # formative events
    current_focus: str          # what user is focused on now
    aspirations: str            # future goals
    challenges: str             # current struggles
    is_current: bool            # most recent version
    generated_at: datetime
    source_data_cutoff: datetime  # data up to this point
    confidence: float
    chapter_refs: List[RefLink] = []  # URN references to NarrativeChapter


class NarrativeChapterRecord(CanonicalRecord):
    """Individual life chapter within narrative."""
    type_name: str = Field(alias='@type', default='NarrativeChapter')
    narrative_ref: RefLink      # URN reference to parent narrative
    chapter_name: str
    time_period: str            # e.g., "2020-2023"
    start_date: datetime
    end_date: Optional[datetime] = None  # nullable for current
    summary: str
    key_events: List[RefLink] = []   # URN references to Episodes
    key_people: List[RefLink] = []   # URN references to Persons
    themes: List[str] = []
    lessons: str
    order_index: int
