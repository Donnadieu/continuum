"""Decision memory layer schemas.

Records of user decisions with context and reasoning.
Serializes to JSON in Storage following the Continuum Technical Spec v3.
"""

from pydantic import Field
from typing import Optional, List, Dict, Any
from datetime import datetime

from backend.memory.schemas.base import CanonicalRecord, RefLink


class DecisionRecord(CanonicalRecord):
    """Records of user decisions with context and reasoning."""
    type_name: str = Field(alias='@type', default='Decision')
    decision_date: datetime
    domain: str                 # career, financial, personal, health, relationships
    summary: str                # brief description
    context: str                # situation that led to decision
    decision_made: str          # what was decided
    alternatives_considered: Dict[str, Any] = {}
    reasoning: str              # why this was chosen
    outcome: Optional[str] = None      # what happened
    outcome_evaluation: Optional[str] = None  # positive, negative, neutral, mixed
    lessons_learned: Optional[str] = None
    significance: str           # major, moderate, minor
    confidence: float
    source_type: str
    is_verified: bool
    claims: List[RefLink] = []
    evidence: List[RefLink] = []
    embedding: Optional[List[float]] = None


class DecisionPatternRecord(CanonicalRecord):
    """Patterns identified across multiple decisions."""
    type_name: str = Field(alias='@type', default='DecisionPattern')
    domain: str
    pattern_name: str
    pattern_description: str
    supporting_decisions: List[RefLink] = []  # Decision URN references
    confidence: float
    first_observed: datetime
    last_observed: datetime
    occurrence_count: int
    claims: List[RefLink] = []
    evidence: List[RefLink] = []
