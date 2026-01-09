"""Preference memory layer schemas.

User preferences - likes, dislikes, habits, and core values.
Serializes to JSON in Storage following the Continuum Technical Spec v3.
"""

from pydantic import Field
from typing import Optional, List
from datetime import datetime

from backend.memory.schemas.base import CanonicalRecord, RefLink


class PreferenceRecord(CanonicalRecord):
    """User preferences - likes, dislikes, habits. Serializes to JSON in Storage."""
    type_name: str = Field(alias='@type', default='Preference')
    preference_type: str        # like, dislike, value, habit, aversion
    category: str               # food, communication, work, leisure, relationships
    subject: str                # what the preference is about
    description: str            # detailed description
    strength: str               # strong, moderate, mild
    confidence: float           # 0.0-1.0
    source_type: str            # stated, inferred, observed
    is_verified: bool           # user confirmed
    last_accessed_at: Optional[datetime] = None
    access_count: int = 0
    claims: List[RefLink] = []
    evidence: List[RefLink] = []
    embedding: Optional[List[float]] = None


class CoreValueRecord(CanonicalRecord):
    """User's core values and priorities. Serializes to JSON in Storage."""
    type_name: str = Field(alias='@type', default='CoreValue')
    value_name: str             # honesty, family, achievement, creativity
    description: str
    priority_rank: int          # 1 = highest priority
    confidence: float
    source_type: str
    is_verified: bool
    supporting_evidence: List[RefLink] = []
    claims: List[RefLink] = []
    embedding: Optional[List[float]] = None
