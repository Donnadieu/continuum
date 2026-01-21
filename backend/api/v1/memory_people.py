"""Memory Dashboard People API endpoints.

Provides endpoints for the memory dashboard UI to access:
- People listing with search and pagination
- Person details with graph context
"""

from datetime import datetime
from typing import Annotated, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.api.v1.memory_helpers import (
    PEOPLE_COUNT_QUERY,
    PEOPLE_COUNT_SEARCH_QUERY,
    PEOPLE_LIST_QUERY,
    PEOPLE_LIST_SEARCH_QUERY,
    PERSON_DETAILS_QUERY,
    get_neo4j_service,
    parse_datetime,
    parse_json_field,
)
from backend.api.v1.schemas.common import PaginationMetadata
from backend.api.v1.schemas.memory import (
    EpisodeSummary,
    PersonDetail,
    PersonListResponse,
    PersonSummary,
)
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import create_urn

logger = structlog.get_logger()
router = APIRouter()


@router.get("/people", response_model=PersonListResponse)
async def list_people(
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=50, ge=1, le=200, description="Number of items per page"),
    search: Optional[str] = Query(default=None, description="Search by name or email"),
) -> PersonListResponse:
    """
    List people in the user's memory with pagination and search.

    Returns a summary of each person including their relationship to the user
    and last interaction date.
    """
    user_id = str(current_user.id)

    # Convert page-based pagination to offset-based for the query
    offset = (page - 1) * page_size

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty list")
            return PersonListResponse(
                items=[],
                pagination=PaginationMetadata.from_pagination(total=0, page=page, page_size=page_size),
            )

        # Build query parameters
        params = {"user_id": user_id, "offset": offset, "limit": page_size}
        count_params = {"user_id": user_id}

        if search:
            search_pattern = f"(?i).*{search}.*"
            params["search_pattern"] = search_pattern
            count_params["search_pattern"] = search_pattern
            query = PEOPLE_LIST_SEARCH_QUERY
            count_query = PEOPLE_COUNT_SEARCH_QUERY
        else:
            query = PEOPLE_LIST_QUERY
            count_query = PEOPLE_COUNT_QUERY

        # Execute queries
        results = await neo4j.query(query, params)
        count_results = await neo4j.query(count_query, count_params)
        total = count_results[0].get("total", 0) if count_results else 0

        # Build response items
        items = []
        for row in results:
            last_interaction = parse_datetime(row.get("last_interaction"))
            items.append(
                PersonSummary(
                    id=row.get("id", ""),
                    name=row.get("name", "Unknown"),
                    email=row.get("email"),
                    company=row.get("company"),
                    title=row.get("title"),
                    relationship_type=row.get("relationship_type"),
                    last_interaction=last_interaction,
                    confidence=row.get("confidence", 0.5) or 0.5,
                )
            )

        await neo4j.close()
        return PersonListResponse(
            items=items,
            pagination=PaginationMetadata.from_pagination(total=total, page=page, page_size=page_size),
        )

    except Exception as e:
        logger.error("Failed to list people", error=str(e), user_id=user_id)
        await neo4j.close()
        return PersonListResponse(
            items=[],
            pagination=PaginationMetadata.from_pagination(total=0, page=page, page_size=page_size),
        )


@router.get("/people/{person_id}", response_model=PersonDetail)
async def get_person_details(
    person_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
) -> PersonDetail:
    """
    Get full details for a specific person.

    Fetches the canonical record from storage and enriches it with
    graph context (relationships, recent episodes).

    Args:
        person_id: UUID of the person (will be converted to URN internally)
    """
    user_id = str(current_user.id)
    # Convert UUID to URN for internal storage lookup
    person_urn = create_urn("person", user_id, str(person_id))

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Graph database not available",
            )

        results = await neo4j.query(
            PERSON_DETAILS_QUERY,
            {"person_id": person_urn, "user_id": user_id},
        )

        if not results or not results[0].get("person"):
            await neo4j.close()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Person not found",
            )

        row = results[0]
        person_data = row.get("person", {})

        # Parse fields
        aliases = parse_json_field(person_data.get("aliases", []))
        tags = parse_json_field(person_data.get("tags", []))
        created_at = parse_datetime(person_data.get("created_at"))
        updated_at = parse_datetime(person_data.get("updated_at"))

        # Build recent episodes
        recent_episodes = []
        for ep in row.get("episodes", []):
            if not ep:
                continue
            occurred_at = parse_datetime(ep.get("occurred_at"))
            participant_names = parse_json_field(ep.get("participant_names", []))
            recent_episodes.append(
                EpisodeSummary(
                    id=ep.get("id", ""),
                    summary=ep.get("summary", ""),
                    occurred_at=occurred_at,
                    episode_type=ep.get("event_type", "other"),
                    participant_count=len(participant_names),
                    significance=ep.get("significance", "minor"),
                )
            )

        await neo4j.close()

        return PersonDetail(
            id=str(person_id),
            name=person_data.get("canonical_name", "Unknown"),
            email=person_data.get("email"),
            company=person_data.get("company"),
            title=person_data.get("title"),
            phone=person_data.get("phone"),
            location=person_data.get("location"),
            notes=person_data.get("notes"),
            aliases=aliases if isinstance(aliases, list) else [],
            tags=tags if isinstance(tags, list) else [],
            relationship_type=row.get("relationship_type"),
            last_interaction=recent_episodes[0].occurred_at if recent_episodes else None,
            confidence=person_data.get("confidence", 0.5) or 0.5,
            is_verified=person_data.get("is_verified", False) or False,
            episode_count=row.get("episode_count", 0) or 0,
            recent_episodes=recent_episodes,
            created_at=created_at,
            updated_at=updated_at,
            version=person_data.get("version", 1) or 1,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get person details", error=str(e), person_id=str(person_id), user_id=user_id)
        await neo4j.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve person details",
        )
