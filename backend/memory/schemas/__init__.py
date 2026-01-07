"""Canonical schemas for memory records with JSON-LD support."""

from backend.memory.schemas.base import (
    RefLink,
    CanonicalRecord,
)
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

__all__ = [
    # Base schemas
    "RefLink",
    "CanonicalRecord",
    # Preference layer
    "PreferenceRecord",
    "CoreValueRecord",
    # Semantic layer
    "SemanticKnowledgeRecord",
    "KnowledgeDomainRecord",
    # Narrative layer
    "AutobiographicalNarrativeRecord",
    "NarrativeChapterRecord",
]
