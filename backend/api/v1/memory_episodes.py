"""Memory Dashboard Episodes API endpoints.

Provides endpoints for the memory dashboard UI to access:
- Episode listing with pagination and filtering
"""

from typing import Annotated, Optional

import structlog
from fastapi import APIRouter, Depends, Query

from backend.api.v1.memory_helpers import (
    get_neo4j_service,
    parse_datetime,
    parse_json_field,
)
from backend.api.v1.schemas.common import PaginationMetadata
from backend.api.v1.schemas.memory import (
    EpisodeListResponse,
    EpisodeSummary,
)
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService

logger = structlog.get_logger()
router = APIRouter()


@router.get("/episodes", response_model=EpisodeListResponse)
async def list_episodes(
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=50, ge=1, le=200, description="Number of items per page"),
    episode_type: Optional[str] = Query(
        default=None, description="Filter by episode type (meeting, conversation, milestone, etc.)"
    ),
) -> EpisodeListResponse:
    """
    List episodes in the user's memory with pagination.

    Returns episode summaries ordered by occurrence date (most recent first).
    """
    user_id = str(current_user.id)

    # Convert page-based pagination to offset-based for the query
    offset = (page - 1) * page_size

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty list")
            return EpisodeListResponse(
                items=[],
                pagination=PaginationMetadata.from_pagination(total=0, page=page, page_size=page_size),
            )

        # Build the query with optional type filter
        if episode_type:
            query = """
            MATCH (e:Episode {user_id: $user_id, event_type: $episode_type})
            WITH e
            ORDER BY e.occurred_at DESC
            SKIP $offset
            LIMIT $limit
            RETURN e.id as id,
                   e.summary as summary,
                   e.occurred_at as occurred_at,
                   e.event_type as episode_type,
                   e.participant_names as participant_names,
                   e.significance as significance
            """

            count_query = """
            MATCH (e:Episode {user_id: $user_id, event_type: $episode_type})
            RETURN count(e) as total
            """

            params = {
                "user_id": user_id,
                "episode_type": episode_type,
                "offset": offset,
                "limit": page_size,
            }
            count_params = {"user_id": user_id, "episode_type": episode_type}
        else:
            query = """
            MATCH (e:Episode {user_id: $user_id})
            WITH e
            ORDER BY e.occurred_at DESC
            SKIP $offset
            LIMIT $limit
            RETURN e.id as id,
                   e.summary as summary,
                   e.occurred_at as occurred_at,
                   e.event_type as episode_type,
                   e.participant_names as participant_names,
                   e.significance as significance
            """

            count_query = """
            MATCH (e:Episode {user_id: $user_id})
            RETURN count(e) as total
            """

            params = {
                "user_id": user_id,
                "offset": offset,
                "limit": page_size,
            }
            count_params = {"user_id": user_id}

        # Execute queries
        results = await neo4j.query(query, params)
        count_results = await neo4j.query(count_query, count_params)

        total = count_results[0].get("total", 0) if count_results else 0

        items = []
        for row in results:
            occurred_at = parse_datetime(row.get("occurred_at"))
            participant_names = parse_json_field(row.get("participant_names", []))

            items.append(
                EpisodeSummary(
                    id=row.get("id", ""),
                    summary=row.get("summary", ""),
                    occurred_at=occurred_at,
                    episode_type=row.get("episode_type", "other"),
                    participant_count=len(participant_names) if isinstance(participant_names, list) else 0,
                    significance=row.get("significance", "minor"),
                )
            )

        await neo4j.close()

        return EpisodeListResponse(
            items=items,
            pagination=PaginationMetadata.from_pagination(total=total, page=page, page_size=page_size),
        )

    except Exception as e:
        logger.error("Failed to list episodes", error=str(e), user_id=user_id)
        await neo4j.close()
        return EpisodeListResponse(
            items=[],
            pagination=PaginationMetadata.from_pagination(total=0, page=page, page_size=page_size),
        )
