"""Evidence record schema for source data links.

Evidence records represent the raw source data that supports claims and facts.
They link to external data sources (emails, calendar events, notes, etc.)
and provide the provenance chain for all derived knowledge.
"""

from pydantic import Field
from typing import Optional, Dict, Any
from datetime import datetime

from backend.memory.schemas.base import CanonicalRecord, create_urn


class EvidenceRecord(CanonicalRecord):
    """Evidence record for source data links.

    Represents a link to raw source data that supports claims and facts.
    This is the foundation of the provenance chain - all derived knowledge
    should ultimately trace back to evidence records.

    Attributes:
        source_type: Category of the source (e.g., 'email', 'calendar', 'note', 'chat')
        source_integration: The integration that provided this data (e.g., 'gmail', 'google_calendar')
        source_id: The unique identifier within the source system
        raw_data_ref: Reference to the stored raw data (e.g., S3 path, artifact ID)
        extracted_text: The text content extracted from the source for search/embedding
        occurred_at: When the source event/data was created or occurred
        metadata: Additional source-specific metadata (headers, participants, etc.)
    """

    type_name: str = Field(
        alias='@type',
        default='EvidenceRecord',
        description="Record type for JSON-LD"
    )

    # Source identification
    source_type: str = Field(
        description="Category of the source (email, calendar, note, chat, document)"
    )
    source_integration: str = Field(
        description="The integration that provided this data (gmail, google_calendar, notion)"
    )
    source_id: str = Field(
        description="Unique identifier within the source system (message ID, event ID)"
    )

    # Data references
    raw_data_ref: Optional[str] = Field(
        default=None,
        description="Reference to stored raw data (S3 path, artifact ID)"
    )
    extracted_text: Optional[str] = Field(
        default=None,
        description="Text content extracted from the source for search/embedding"
    )

    # Temporal context
    occurred_at: Optional[datetime] = Field(
        default=None,
        description="When the source event/data was created or occurred"
    )

    # Extensibility
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional source-specific metadata (headers, participants, location)"
    )

    @classmethod
    def create(
        cls,
        user_id: str,
        source_type: str,
        source_integration: str,
        source_id: str,
        extracted_text: Optional[str] = None,
        occurred_at: Optional[datetime] = None,
        raw_data_ref: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> "EvidenceRecord":
        """Factory method to create an EvidenceRecord with auto-generated URN.

        Args:
            user_id: Owner user ID for data isolation
            source_type: Category of the source (email, calendar, note)
            source_integration: Integration that provided the data
            source_id: Unique identifier within the source system
            extracted_text: Optional text content for search
            occurred_at: Optional timestamp of when the source event occurred
            raw_data_ref: Optional reference to stored raw data
            metadata: Optional additional metadata

        Returns:
            A new EvidenceRecord instance with generated URN
        """
        urn = create_urn("evidence", user_id)
        return cls(
            id=urn,
            user_id=user_id,
            source_type=source_type,
            source_integration=source_integration,
            source_id=source_id,
            extracted_text=extracted_text,
            occurred_at=occurred_at,
            raw_data_ref=raw_data_ref,
            metadata=metadata or {},
        )
