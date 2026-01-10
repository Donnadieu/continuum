"""Facts API endpoints.

Provides endpoints for accessing extracted facts/knowledge from user data.
Currently returns entity information as facts until a dedicated facts table is implemented.
"""

from typing import Annotated, Optional, List

import structlog
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.entity import Entity
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user

logger = structlog.get_logger()
router = APIRouter()


class FactResponse(BaseModel):
    """Response model for a fact."""
    id: int
    content: str
    category: Optional[str] = None
    confidence: float
    createdAt: str

    class Config:
        from_attributes = True


@router.get("", response_model=List[FactResponse])
async def list_facts(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    search: Optional[str] = Query(default=None, description="Search in fact content"),
    category: Optional[str] = Query(default=None, description="Filter by category"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> List[FactResponse]:
    """
    List facts extracted from user's data sources.

    Currently returns entities as facts. Each entity becomes a fact with
    its canonical name and attributes as the content.
    """
    user_id = current_user.id

    try:
        # Build query for entities
        query = select(Entity).where(Entity.user_id == user_id)

        # Apply search filter
        if search:
            search_pattern = f"%{search}%"
            query = query.where(Entity.canonical_name.ilike(search_pattern))

        # Apply category filter (map to entity_type)
        if category:
            query = query.where(Entity.entity_type == category)

        # Order by created_at desc and apply pagination
        query = query.order_by(Entity.created_at.desc()).offset(offset).limit(limit)

        result = await db.execute(query)
        entities = result.scalars().all()

        facts = []
        for i, entity in enumerate(entities):
            # Build fact content from entity
            content_parts = [entity.canonical_name]

            # Add relevant attributes to content
            attrs = entity.attributes or {}
            if attrs.get("email"):
                content_parts.append(f"Email: {attrs['email']}")
            if attrs.get("company"):
                content_parts.append(f"Company: {attrs['company']}")
            if attrs.get("title"):
                content_parts.append(f"Title: {attrs['title']}")
            if attrs.get("phone"):
                content_parts.append(f"Phone: {attrs['phone']}")

            content = " | ".join(content_parts)

            # Map entity_type to category
            category_map = {
                "person": "person",
                "organization": "company",
                "place": "place",
            }

            facts.append(FactResponse(
                id=i + 1 + offset,  # Generate sequential IDs
                content=content,
                category=category_map.get(entity.entity_type, entity.entity_type),
                confidence=entity.confidence_score,
                createdAt=entity.created_at.isoformat() if entity.created_at else "",
            ))

        logger.info("Listed facts", user_id=str(user_id), count=len(facts))
        return facts

    except Exception as e:
        logger.error("Failed to list facts", error=str(e), user_id=str(user_id))
        return []


@router.delete("/{fact_id}")
async def delete_fact(
    fact_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict:
    """
    Delete a fact by ID.

    Note: Currently facts are derived from entities, so this is a no-op.
    In the future, this will delete actual fact records.
    """
    logger.info("Delete fact requested", fact_id=fact_id, user_id=str(current_user.id))
    return {"success": True, "message": "Fact deletion not yet implemented"}
