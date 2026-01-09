"""Base memory schema classes following the Continuum Technical Spec v3.

Defines the canonical record format and reference link structures used
across all memory layers. All memory schemas inherit from these base types.
"""

from pydantic import BaseModel, ConfigDict, Field, field_serializer
from typing import Optional, Tuple
from datetime import datetime, timezone
from uuid import UUID, uuid4


# JSON-LD context URL for all canonical records
SCHEMA_CONTEXT = "https://continuum.dev/schema/v1"


def create_urn(record_type: str, user_id: UUID | str, record_id: UUID | str | None = None) -> str:
    """Create a URN identifier for a canonical record.

    Args:
        record_type: Type of record (e.g., 'evidence', 'claim', 'entity')
        user_id: The user's UUID for data isolation
        record_id: Optional specific record ID, generates UUID if not provided

    Returns:
        URN string in format urn:continuum:{type}:{user_id}:{record_id}

    Example:
        >>> create_urn("evidence", "abc123...", "def456...")
        'urn:continuum:evidence:abc123...:def456...'
    """
    if record_id is None:
        record_id = uuid4().hex
    return f"urn:continuum:{record_type.lower()}:{user_id}:{record_id}"


def extract_id_from_urn(urn: str) -> Tuple[str, str, str] | None:
    """Extract components from a URN identifier.

    Args:
        urn: URN string in format urn:continuum:{type}:{user_id}:{record_id}

    Returns:
        Tuple of (record_type, user_id, record_id) or None if invalid format

    Example:
        >>> extract_id_from_urn('urn:continuum:evidence:abc123...:def456...')
        ('evidence', 'abc123...', 'def456...')
    """
    if not urn or not urn.startswith("urn:continuum:"):
        return None
    parts = urn.split(":")
    if len(parts) >= 5:
        return (parts[2], parts[3], parts[4])
    # Backwards compatibility: handle old format without user_id
    if len(parts) >= 4:
        return (parts[2], "", parts[3])
    return None


class RefLink(BaseModel):
    """Reference link to another canonical record.

    Used for claims, evidence, and cross-record references.
    Follows JSON-LD @id pattern for linked data.
    """
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias='@id', description="URN reference to another record")
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Confidence in this reference")
    role: Optional[str] = Field(default=None, description="Role or relationship context")

    def __hash__(self) -> int:
        return hash(self.id)


class EvidenceRefLink(RefLink):
    """Reference link with type information for evidence linking.

    Extends RefLink to include a type discriminator, used when linking
    claims to their supporting evidence with contextual type information.
    """
    type: str = Field(
        alias='@type',
        description="The type of the linked record (e.g., 'EvidenceRecord')"
    )

    def __hash__(self) -> int:
        return hash((self.id, self.type))


class CanonicalRecord(BaseModel):
    """Base class for all canonical memory records.

    Implements the JSON-LD compatible format defined in the Technical Spec.
    All memory records (Person, Episode, Relationship, etc.) inherit from this.

    Provides:
    - JSON-LD structure with @context, @type, and @id fields
    - User isolation via user_id field (for RLS)
    - Timestamp tracking (created_at, updated_at)
    - Version tracking for optimistic concurrency control
    """
    model_config = ConfigDict(populate_by_name=True)

    context: str = Field(
        alias='@context',
        default=SCHEMA_CONTEXT,
        description="JSON-LD context URL"
    )
    type_name: str = Field(
        alias='@type',
        default='CanonicalRecord',
        description="Record type for JSON-LD"
    )
    id: str = Field(
        alias='@id',
        default_factory=lambda: f"urn:continuum:record:{uuid4().hex}",
        description="Unique URN identifier for this record"
    )

    user_id: str = Field(description="Owner user ID for data isolation (RLS)")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Record creation timestamp"
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Last update timestamp"
    )
    version: int = Field(default=1, ge=1, description="Record version for optimistic locking")

    @field_serializer('created_at', 'updated_at')
    @classmethod
    def serialize_datetime(cls, v: datetime) -> str | None:
        """Serialize datetime to ISO format with Z suffix for UTC."""
        if v is None:
            return None
        return v.isoformat().replace('+00:00', 'Z')

    def generate_id(self, record_type: str) -> str:
        """Generate a new URN identifier for a specific record type."""
        return create_urn(record_type, self.user_id)

    def to_storage_path(self) -> str:
        """Generate a storage path for this record.

        Returns a path suitable for file-based or object storage,
        organized by user and record type.

        Returns:
            A path string in the format: {user_id}/{type}/{record_id}.json

        Example:
            >>> record.to_storage_path()
            'abc123.../EvidenceRecord/def456....json'
        """
        result = extract_id_from_urn(self.id)
        if result is None:
            # Fallback for records without proper URN
            return f"{self.user_id}/{self.type_name}/{uuid4().hex}.json"
        _, user_id, record_id = result
        return f"{user_id}/{self.type_name}/{record_id}.json"
