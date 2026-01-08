"""Entity management endpoints."""

from typing import Annotated, List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.api.v1.schemas.common import PaginationMetadata
from backend.api.v1.schemas.entities import (
    EntityListResponse,
    EntityResponse,
    RelationshipResponse,
)
from backend.api.v1.schemas.evidence import EvidenceLinkResponse
from backend.db.models.user import User
from backend.dependencies import get_current_user

logger = structlog.get_logger()
router = APIRouter()


@router.get("", response_model=EntityListResponse)
async def list_entities(
    current_user: Annotated[User, Depends(get_current_user)],
    entity_type: Optional[str] = Query(None, description="Filter by type: person, organization, place"),
    search: Optional[str] = Query(None, description="Search by name or alias"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> EntityListResponse:
    """
    List all entities for the current user.

    Entities are people, organizations, and places extracted from the user's
    data sources.
    """
    # TODO: Implement with database query
    total = 0
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    has_more = page < total_pages

    return EntityListResponse(
        items=[],
        pagination=PaginationMetadata(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_more=has_more,
        ),
    )


@router.get("/{entity_id}", response_model=EntityResponse)
async def get_entity(
    entity_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> EntityResponse:
    """
    Get detailed information about a specific entity.

    Includes aliases and relationships.
    """
    # TODO: Implement entity retrieval
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Entity not found",
    )


@router.get("/{entity_id}/evidence", response_model=List[EvidenceLinkResponse])
async def get_entity_evidence(
    entity_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    claim_field: Optional[str] = Query(None, description="Filter by specific field"),
) -> List[EvidenceLinkResponse]:
    """
    Get all evidence supporting claims about an entity.

    This shows exactly why we know what we know about this entity.
    """
    # TODO: Implement evidence retrieval
    return []


@router.get("/{entity_id}/relationships", response_model=List[RelationshipResponse])
async def get_entity_relationships(
    entity_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    relationship_type: Optional[str] = Query(None, description="Filter by type"),
    include_inferred: bool = Query(True, description="Include inferred relationships"),
) -> List[RelationshipResponse]:
    """
    Get all relationships for an entity.

    Shows connections to other entities with confidence scores.
    """
    # TODO: Implement relationship retrieval
    return []


@router.post("/{entity_id}/merges")
async def merge_entities(
    entity_id: UUID,
    merge_with: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> EntityResponse:
    """
    Create a merge operation to combine two entities into one.

    Use this when two entities represent the same real-world person/org.
    The entity specified by merge_with will be merged into entity_id.
    """
    # TODO: Implement entity merging
    # 1. Verify user owns both entities
    # 2. Merge aliases
    # 3. Update relationships to point to canonical entity
    # 4. Update evidence links
    # 5. Mark merged entity as merged
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Entity merging not yet implemented",
    )


@router.patch("/{entity_id}", response_model=EntityResponse)
async def update_entity(
    entity_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    canonical_name: Optional[str] = None,
    entity_type: Optional[str] = None,
) -> EntityResponse:
    """
    Manually update an entity.

    Use this to correct automatically extracted information.
    """
    # TODO: Implement entity update
    # Note: Should create an evidence link showing this was a manual correction
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Entity update not yet implemented",
    )
