"""Semantic memory layer schemas.

Facts and knowledge the user possesses, organized by domain and topic.
Serializes to JSON in Storage following the Continuum Technical Spec v3.
"""

from pydantic import Field
from typing import Optional, List
from datetime import datetime

from backend.memory.schemas.base import CanonicalRecord, RefLink


class SemanticKnowledgeRecord(CanonicalRecord):
    """Facts and knowledge the user possesses."""
    type_name: str = Field(alias='@type', default='SemanticKnowledge')
    domain: str                     # technology, finance, cooking, music, etc.
    topic: str                      # specific topic within domain
    fact: str                       # the knowledge statement
    fact_type: str                  # definition, relationship, procedure, rule
    confidence: float               # 0.0-1.0
    source_type: str                # learned, inferred, stated, extracted
    is_verified: bool               # user confirmed
    related_knowledge: List[RefLink] = []  # URN references to related knowledge
    last_accessed_at: Optional[datetime] = None
    access_count: int = 0
    claims: List[RefLink] = []
    evidence: List[RefLink] = []
    embedding: Optional[List[float]] = None


class KnowledgeDomainRecord(CanonicalRecord):
    """Aggregated view of user expertise in a domain."""
    type_name: str = Field(alias='@type', default='KnowledgeDomain')
    domain_name: str
    description: str
    expertise_level: str            # novice, familiar, proficient, expert
    knowledge_count: int
    first_learned: datetime
    last_updated: datetime
    confidence: float               # 0.0-1.0
    knowledge_items: List[RefLink] = []  # URN references to SemanticKnowledge
