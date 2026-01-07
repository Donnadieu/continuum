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
]
