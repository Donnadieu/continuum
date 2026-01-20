"""Facts API endpoints.

Provides endpoints for accessing extracted facts/knowledge from user data.

Note: The Entity model has been removed as part of Technical Spec v3 migration.
Facts will be implemented using MemoryService and ClaimRecords from Storage.
For now, this returns an empty list until the new implementation is complete.
"""

from typing import Annotated, Optional, List
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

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


@router.get("", response_model=List[FactResponse])
async def list_facts(
    current_user: Annotated[User, Depends(get_current_user)],
    search: Optional[str] = Query(default=None, description="Search in fact content"),
    category: Optional[str] = Query(default=None, description="Filter by category"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> List[FactResponse]:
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
    return []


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
