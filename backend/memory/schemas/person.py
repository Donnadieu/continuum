"""Person record schema for people in the user's life.

PersonRecord represents a person extracted from emails, calendar events,
and other sources. Each person has canonical information (name, email, phone)
and can be linked to episodes, relationships, and claims.
"""

from pydantic import Field
from typing import Optional, List
from datetime import datetime

from backend.memory.schemas.base import CanonicalRecord, RefLink, create_urn


class PersonRecord(CanonicalRecord):
    """Person record for individuals in the user's network.

    Represents a person extracted from emails, calendar events, and other
    sources. Persons are linked to episodes as participants and form the
    basis of relationship records.

    Attributes:
        canonical_name: Primary name for this person
        aliases: Alternative names, nicknames, or spellings
        emails: Known email addresses
        phones: Known phone numbers
        current_company: Current employer/organization
        current_title: Current job title/role
        first_seen_at: When this person was first encountered
        last_seen_at: Most recent interaction
        interaction_count: Number of interactions with this person
        confidence: Confidence in the person's identity (0.0-1.0)
        source_type: Type of source this was extracted from
        is_verified: Whether user has confirmed this person's identity
        merged_from: URNs of person records merged into this one
        episode_refs: References to episodes involving this person
        evidence_refs: References to supporting evidence
    """

    type_name: str = Field(
        alias='@type',
        default='PersonRecord',
        description="Record type for JSON-LD"
    )

    # Identity
    canonical_name: str = Field(
        description="Primary canonical name for this person"
    )
    aliases: List[str] = Field(
        default_factory=list,
        description="Alternative names, nicknames, or spellings"
    )

    # Contact information
    emails: List[str] = Field(
        default_factory=list,
        description="Known email addresses for this person"
    )
    phones: List[str] = Field(
        default_factory=list,
        description="Known phone numbers for this person"
    )

    # Professional context
    current_company: Optional[str] = Field(
        default=None,
        description="Current employer or organization"
    )
    current_title: Optional[str] = Field(
        default=None,
        description="Current job title or role"
    )

    # Temporal tracking
    first_seen_at: Optional[datetime] = Field(
        default=None,
        description="When this person was first encountered"
    )
    last_seen_at: Optional[datetime] = Field(
        default=None,
        description="Most recent interaction with this person"
    )
    interaction_count: int = Field(
        default=1,
        ge=1,
        description="Number of interactions with this person"
    )

    # Confidence and provenance
    confidence: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Confidence in the person's identity"
    )
    source_type: str = Field(
        default="unknown",
        description="Type of source this was extracted from (email, calendar)"
    )
    is_verified: bool = Field(
        default=False,
        description="Whether user has confirmed this person's identity"
    )

    # Merge tracking
    merged_from: List[str] = Field(
        default_factory=list,
        description="URNs of person records merged into this one"
    )

    # References
    episode_refs: List[RefLink] = Field(
        default_factory=list,
        description="References to episodes involving this person"
    )
    evidence_refs: List[RefLink] = Field(
        default_factory=list,
        description="References to supporting evidence"
    )

    @classmethod
    def create(
        cls,
        user_id: str,
        canonical_name: str,
        emails: Optional[List[str]] = None,
        phones: Optional[List[str]] = None,
        aliases: Optional[List[str]] = None,
        current_company: Optional[str] = None,
        current_title: Optional[str] = None,
        confidence: float = 0.5,
        source_type: str = "unknown",
    ) -> "PersonRecord":
        """Factory method to create a PersonRecord with auto-generated URN.

        Args:
            user_id: Owner user ID for data isolation
            canonical_name: Primary name for this person
            emails: Known email addresses
            phones: Known phone numbers
            aliases: Alternative names or nicknames
            current_company: Current employer
            current_title: Current job title
            confidence: Confidence in identity (0.0-1.0)
            source_type: Type of source (email, calendar)

        Returns:
            A new PersonRecord instance with generated URN
        """
        urn = create_urn("person", user_id)
        now = datetime.utcnow()

        return cls(
            id=urn,
            user_id=user_id,
            canonical_name=canonical_name,
            emails=emails or [],
            phones=phones or [],
            aliases=aliases or [],
            current_company=current_company,
            current_title=current_title,
            confidence=confidence,
            source_type=source_type,
            first_seen_at=now,
            last_seen_at=now,
        )

    def add_alias(self, alias: str) -> None:
        """Add an alternative name or nickname.

        Args:
            alias: Alternative name to add
        """
        if alias and alias not in self.aliases and alias != self.canonical_name:
            self.aliases.append(alias)
            self.updated_at = datetime.utcnow()

    def add_email(self, email: str) -> None:
        """Add an email address.

        Args:
            email: Email address to add
        """
        if email and email.lower() not in [e.lower() for e in self.emails]:
            self.emails.append(email.lower())
            self.updated_at = datetime.utcnow()

    def add_phone(self, phone: str) -> None:
        """Add a phone number.

        Args:
            phone: Phone number to add
        """
        if phone and phone not in self.phones:
            self.phones.append(phone)
            self.updated_at = datetime.utcnow()

    def add_evidence(self, evidence_id: str) -> None:
        """Add an evidence reference.

        Args:
            evidence_id: URN of the evidence record
        """
        ref = RefLink(id=evidence_id)
        if ref not in self.evidence_refs:
            self.evidence_refs.append(ref)
            self.updated_at = datetime.utcnow()

    def add_episode(self, episode_id: str, role: Optional[str] = None) -> None:
        """Add an episode reference.

        Args:
            episode_id: URN of the episode record
            role: Optional role in the episode
        """
        ref = RefLink(id=episode_id, role=role)
        if ref not in self.episode_refs:
            self.episode_refs.append(ref)
            self.updated_at = datetime.utcnow()

    def record_interaction(self) -> None:
        """Record an interaction with this person."""
        self.interaction_count += 1
        self.last_seen_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()

    def merge_from(self, other_urn: str) -> None:
        """Record that another person record was merged into this one.

        Args:
            other_urn: URN of the merged person record
        """
        if other_urn not in self.merged_from:
            self.merged_from.append(other_urn)
            self.updated_at = datetime.utcnow()
