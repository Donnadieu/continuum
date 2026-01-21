"""Facts API endpoints.

Provides endpoints for accessing extracted facts/knowledge from user data.

Note: The Entity model has been removed as part of Technical Spec v3 migration.
Facts will be implemented using MemoryService and ClaimRecords from Storage.
For now, this returns an empty list until the new implementation is complete.
"""

from typing import Annotated, List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from backend.api.v1.schemas.common import PaginationMetadata
from backend.db.models.user import User
from backend.dependencies import get_current_user

logger = structlog.get_logger()
router = APIRouter()


class FactResponse(BaseModel):
    """Response model for a fact."""

    model_config = ConfigDict(from_attributes=True)

    id: str  # UUID as string for JSON serialization
    content: str
    category: Optional[str] = None
    confidence: float
    createdAt: str


class FactListResponse(BaseModel):
    """Paginated list of facts."""

    items: List[FactResponse] = Field(..., description="List of facts")
    pagination: PaginationMetadata = Field(..., description="Pagination metadata")


@router.get("", response_model=FactListResponse)
async def list_facts(
    current_user: Annotated[User, Depends(get_current_user)],
    search: Optional[str] = Query(default=None, description="Search in fact content"),
    category: Optional[str] = Query(default=None, description="Filter by category"),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=100, ge=1, le=500, description="Number of items per page"),
) -> FactListResponse:
    """
    List facts extracted from user's data sources.

    Note: This endpoint is a stub. The Entity model has been removed as part of
    Technical Spec v3 migration. Facts will be retrieved from ClaimRecords
    in Storage via MemoryService in a future update.
    """
    logger.info(
        "Listed facts (stub)",
        user_id=str(current_user.id),
        search=search,
        category=category,
    )
    return FactListResponse(
        items=[],
        pagination=PaginationMetadata.from_pagination(total=0, page=page, page_size=page_size),
    )


@router.delete("/{fact_id}")
async def delete_fact(
    fact_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    """
    Delete a fact by ID.

    Note: This endpoint is a stub. Facts will be implemented using
    MemoryService and ClaimRecords in a future update.
    """
    logger.info("Delete fact requested (stub)", fact_id=fact_id, user_id=str(current_user.id))
    return {"success": True, "message": "Fact deletion not yet implemented"}
