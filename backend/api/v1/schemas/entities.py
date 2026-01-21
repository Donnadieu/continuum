"""Entity-related Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.api.v1.schemas.common import PaginationMetadata


class EntityBrief(BaseModel):
    """Condensed entity info for embedding in responses."""

    id: UUID
    name: str
    entity_type: str
    relevance_score: float = Field(default=1.0, ge=0, le=1)


class EntityAliasResponse(BaseModel):
    """An alias for an entity (alternative name, email, etc.)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    alias_type: str = Field(..., description="Type: name, email, phone, nickname")
    alias_value: str
    source_artifact_id: Optional[UUID] = None


class RelationshipResponse(BaseModel):
    """A relationship between two entities."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_entity_id: UUID
    to_entity_id: UUID
    from_entity_name: Optional[str] = None
    to_entity_name: Optional[str] = None
    relationship_type: str = Field(..., description="Type: works_with, family, friend, reports_to")
    strength: float = Field(..., ge=0, le=1, description="Relationship strength")
    confidence_score: float = Field(..., ge=0, le=1)
    is_inferred: bool = False
    inference_reason: Optional[str] = None
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class EntityResponse(BaseModel):
    """Full entity details."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_type: str = Field(..., description="Type: person, organization, place")
    canonical_name: str
    attributes: Dict[str, Any] = Field(default_factory=dict)
    confidence_score: float = Field(..., ge=0, le=1)
    aliases: List[EntityAliasResponse] = Field(default_factory=list)
    relationships: List[RelationshipResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class EntityListResponse(BaseModel):
    """Paginated list of entities."""

    items: List[EntityResponse]
    pagination: PaginationMetadata


class RelationshipListResponse(BaseModel):
    """Paginated list of relationships."""

    items: List[RelationshipResponse]
    pagination: PaginationMetadata
