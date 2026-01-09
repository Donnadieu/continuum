"""Canonical schemas for memory records with JSON-LD support."""

from backend.memory.schemas.base import (
    SCHEMA_CONTEXT,
    create_urn,
    extract_id_from_urn,
    RefLink,
    EvidenceRefLink,
    CanonicalRecord,
)
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.schemas.claim import ClaimRecord, VerificationStatus
from backend.memory.schemas.preference import (
    PreferenceRecord,
    CoreValueRecord,
)
from backend.memory.schemas.semantic import (
    SemanticKnowledgeRecord,
    KnowledgeDomainRecord,
)
from backend.memory.schemas.narrative import (
    AutobiographicalNarrativeRecord,
    NarrativeChapterRecord,
)
from backend.memory.schemas.reasoning import (
    ReasoningPatternRecord,
    CommunicationProfileRecord,
)
from backend.memory.schemas.decision import (
    DecisionRecord,
    DecisionPatternRecord,
)
from backend.memory.schemas.episode import (
    EpisodeRecord,
    EventType,
    LocationType,
    Significance,
    EmotionalValence,
)
from backend.memory.schemas.person import PersonRecord
from backend.memory.schemas.relationship import (
    RelationshipRecord,
    RelationshipType,
    RelationshipSubtype,
    TrustLevel,
    EmotionalValence as RelationshipEmotionalValence,
)

__all__ = [
    # Base schemas and utilities
    "SCHEMA_CONTEXT",
    "create_urn",
    "extract_id_from_urn",
    "RefLink",
    "EvidenceRefLink",
    "CanonicalRecord",
    # Evidence and claims (provenance foundation)
    "EvidenceRecord",
    "ClaimRecord",
    "VerificationStatus",
    # Episode layer (events and experiences)
    "EpisodeRecord",
    "EventType",
    "LocationType",
    "Significance",
    "EmotionalValence",
    # Preference layer
    "PreferenceRecord",
    "CoreValueRecord",
    # Semantic layer
    "SemanticKnowledgeRecord",
    "KnowledgeDomainRecord",
    # Narrative layer
    "AutobiographicalNarrativeRecord",
    "NarrativeChapterRecord",
    # Reasoning layer
    "ReasoningPatternRecord",
    "CommunicationProfileRecord",
    # Decision layer
    "DecisionRecord",
    "DecisionPatternRecord",
    # Person layer
    "PersonRecord",
    # Relationship layer
    "RelationshipRecord",
    "RelationshipType",
    "RelationshipSubtype",
    "TrustLevel",
    "RelationshipEmotionalValence",
]
