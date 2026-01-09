"""Memory module for canonical data structures and JSON-LD serialization."""

from backend.memory.schemas import (
    SCHEMA_CONTEXT,
    create_urn,
    extract_id_from_urn,
    RefLink,
    EvidenceRefLink,
    CanonicalRecord,
    EvidenceRecord,
    ClaimRecord,
    VerificationStatus,
)
from backend.memory.coordinator import MemoryCoordinator, get_memory_coordinator

__all__ = [
    "SCHEMA_CONTEXT",
    "create_urn",
    "extract_id_from_urn",
    "RefLink",
    "EvidenceRefLink",
    "CanonicalRecord",
    "EvidenceRecord",
    "ClaimRecord",
    "VerificationStatus",
    "MemoryCoordinator",
    "get_memory_coordinator",
]
