"""Entity model for people, organizations, places."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import ForeignKey, String, Float, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from backend.db.models.user import User
    from backend.db.models.raw_artifact import RawArtifact
    from backend.db.models.relationship import Relationship
    from backend.db.models.evidence import EvidenceLink


class Entity(Base, UUIDMixin, TimestampMixin):
    """
    An entity: person, organization, or place.

    Entities are extracted from raw artifacts and represent the core
    knowledge about people and things in the user's world.
    """

    __tablename__ = "entities"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Entity type
    entity_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'person', 'organization', 'place'

    # Canonical name (the "main" name for this entity)
    canonical_name: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # For entity resolution: IDs of entities merged into this one
    merged_from: Mapped[Optional[List[UUID]]] = mapped_column(
        ARRAY(PGUUID(as_uuid=True)),
        nullable=True,
    )

    # Flexible attributes (email, phone, title, etc.)
    attributes: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # How confident are we in this entity's existence and attributes?
    confidence_score: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="entities")
    aliases: Mapped[List["EntityAlias"]] = relationship(
        "EntityAlias",
        back_populates="entity",
        cascade="all, delete-orphan",
    )
    relationships_from: Mapped[List["Relationship"]] = relationship(
        "Relationship",
        foreign_keys="Relationship.from_entity_id",
        back_populates="from_entity",
        cascade="all, delete-orphan",
    )
    relationships_to: Mapped[List["Relationship"]] = relationship(
        "Relationship",
        foreign_keys="Relationship.to_entity_id",
        back_populates="to_entity",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Entity {self.entity_type}: {self.canonical_name}>"


class EntityAlias(Base, UUIDMixin):
    """
    Alternative names/identifiers for an entity.

    A person might be known as "Sarah Chen", "Sarah", "sarah@company.com", etc.
    """

    __tablename__ = "entity_aliases"
    __table_args__ = (
        UniqueConstraint("entity_id", "alias_type", "alias_value", name="uq_entity_alias"),
    )

    entity_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("entities.id", ondelete="CASCADE"),
        nullable=False,
    )
    alias_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # 'name', 'email', 'phone', 'nickname'
    alias_value: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # Link to source artifact for evidence
    source_artifact_id: Mapped[Optional[UUID]] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("raw_artifacts.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    entity: Mapped["Entity"] = relationship("Entity", back_populates="aliases")
    source_artifact: Mapped[Optional["RawArtifact"]] = relationship("RawArtifact")

    def __repr__(self) -> str:
        return f"<EntityAlias {self.alias_type}: {self.alias_value}>"
