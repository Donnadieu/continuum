"""Memory Dashboard Statistics API endpoint.

Provides endpoint for the memory dashboard UI to access:
- Dashboard statistics (people, episodes, relationships counts)
"""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends
from neo4j.exceptions import ServiceUnavailable, SessionExpired

from backend.api.v1.memory_helpers import get_neo4j_service
from backend.api.v1.schemas.memory import MemoryStats
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService

logger = structlog.get_logger()
router = APIRouter()


@router.get("/stats", response_model=MemoryStats)
async def get_memory_stats(
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
) -> MemoryStats:
    """
    Get dashboard statistics for the current user's memory.

    Returns counts for people, episodes, relationships, knowledge items,
    and preferences, along with the last sync timestamp.
    """
    user_id = str(current_user.id)

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty stats")
            return MemoryStats()

        # Query counts from Neo4j with user_id filtering
        stats_query = """
        MATCH (n)
        WHERE n.user_id = $user_id
        WITH labels(n) as node_labels, n
        RETURN
            sum(CASE WHEN 'Entity' IN node_labels AND n.entity_type = 'person' THEN 1 ELSE 0 END) as people_count,
            sum(CASE WHEN 'Episode' IN node_labels THEN 1 ELSE 0 END) as episode_count,
            sum(CASE WHEN 'SemanticKnowledge' IN node_labels THEN 1 ELSE 0 END) as knowledge_count,
            sum(CASE WHEN 'Preference' IN node_labels THEN 1 ELSE 0 END) as preference_count
        """

        results = await neo4j.query(stats_query, {"user_id": user_id})

        # Query relationship count separately
        rel_query = """
        MATCH (a)-[r]->(b)
        WHERE a.user_id = $user_id AND b.user_id = $user_id
        RETURN count(r) as relationship_count
        """
        rel_results = await neo4j.query(rel_query, {"user_id": user_id})

        people_count = 0
        episode_count = 0
        knowledge_count = 0
        preference_count = 0
        relationship_count = 0

        if results:
            row = results[0]
            people_count = row.get("people_count", 0) or 0
            episode_count = row.get("episode_count", 0) or 0
            knowledge_count = row.get("knowledge_count", 0) or 0
            preference_count = row.get("preference_count", 0) or 0

        if rel_results:
            relationship_count = rel_results[0].get("relationship_count", 0) or 0

        return MemoryStats(
            people_count=people_count,
            episode_count=episode_count,
            relationship_count=relationship_count,
            knowledge_count=knowledge_count,
            preference_count=preference_count,
            last_sync=None,  # TODO: Query from sync status table
        )

    except (ServiceUnavailable, SessionExpired, OSError) as e:
        logger.warning("Neo4j unavailable for stats", error=str(e), user_id=user_id)
        return MemoryStats()

    except Exception as e:
        logger.error("Failed to get memory stats", error=str(e), user_id=user_id)
        raise

    finally:
        await neo4j.close()
