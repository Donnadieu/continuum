"""Base memory schema classes following the Continuum Technical Spec v3.

Defines the canonical record format and reference link structures used
across all memory layers.
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from uuid import uuid4


# JSON-LD context URL for all canonical records
SCHEMA_CONTEXT = "https://continuum.dev/schema/v1"


def create_urn(record_type: str, id_value: Optional[str] = None) -> str:
    """Create a URN identifier for a canonical record.

    Args:
        record_type: Type of record (e.g., 'person', 'episode', 'claim')
        id_value: Optional specific ID value, generates UUID if not provided

    Returns:
        URN string in format urn:continuum:{type}:{id}
    """
    if id_value is None:
        id_value = uuid4().hex
    return f"urn:continuum:{record_type.lower()}:{id_value}"


def extract_id_from_urn(urn: str) -> Optional[str]:
    """Extract the ID portion from a URN.

    Args:
        urn: URN string in format urn:continuum:{type}:{id}

    Returns:
        The ID portion of the URN, or None if invalid format
    """
    if not urn or not urn.startswith("urn:continuum:"):
        return None
    parts = urn.split(":")
    if len(parts) >= 4:
        return parts[3]
    return None


class RefLink(BaseModel):
    """Reference link to another canonical record.

    Used for claims, evidence, and cross-record references.
    Follows JSON-LD @ref pattern.
    """
    ref: str = Field(alias='@ref', description="URN reference to another record")
    type: Optional[str] = Field(default=None, description="Type hint for the referenced record")
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Confidence in this reference")
    role: Optional[str] = Field(default=None, description="Role or relationship context")

    class Config:
        populate_by_name = True


class EvidenceRefLink(RefLink):
    """Reference link specifically for evidence records.

    Extends RefLink with evidence-specific fields like source type.
    """
    source_type: Optional[str] = Field(default=None, description="Type of source (email, calendar, etc.)")


class CanonicalRecord(BaseModel):
    """Base class for all canonical memory records.

    Implements the JSON-LD compatible format defined in the Technical Spec.
    All memory records (Person, Episode, Relationship, etc.) inherit from this.
    """
    context: str = Field(
        alias='@context',
        default='https://continuum.dev/schema/v1',
        description="JSON-LD context URL"
    )
    id: str = Field(
        alias='@id',
        default_factory=lambda: f"urn:continuum:record:{uuid4().hex}",
        description="Unique URN identifier for this record"
    )

    user_id: str = Field(description="Owner user ID for data isolation")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Record creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    version: int = Field(default=1, ge=1, description="Record version for optimistic locking")

    class Config:
        populate_by_name = True
        json_encoders = {
            datetime: lambda v: v.isoformat() + 'Z' if v else None
        }

    def generate_id(self, record_type: str) -> str:
        """Generate a new URN identifier for a specific record type."""
        return f"urn:continuum:{record_type.lower()}:{uuid4().hex}"
