"""Memory Data Health API endpoint.

Provides endpoint for the dashboard to access data health metrics:
- Low-confidence entity count
- Untyped relationship count
- Potential duplicate count
- Overall health score
"""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends
from neo4j.exceptions import ServiceUnavailable, SessionExpired
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.memory_helpers import get_neo4j_service
from backend.api.v1.schemas.memory import DataHealth
from backend.db.models.user import User
from backend.db.session import get_db_session
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.services.confidence_prompts import PromptGenerator

logger = structlog.get_logger()
router = APIRouter()


@router.get("/health", response_model=DataHealth)
async def get_data_health(
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DataHealth:
    """
    Get data health metrics for the current user.

    Returns counts of low-confidence entities, untyped relationships,
    potential duplicates, and an overall health score.
    """
    user_id = current_user.id

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty health")
            return DataHealth()

        generator = PromptGenerator(session=session, neo4j_service=neo4j)

        low_confidence = await generator.get_low_confidence_entities(user_id, limit=100)
        untyped_rels = await generator.get_untyped_relationships(user_id, limit=100)
        duplicates = await generator.find_potential_duplicates(user_id, limit=50)

        # Get total entity count
        total_query = """
        MATCH (e:Entity {user_id: $user_id})
        RETURN count(e) as total
        """
        total_results = await neo4j.query(total_query, {"user_id": str(user_id)})
        total_entities = total_results[0].get("total", 0) if total_results else 0

        low_count = len(low_confidence)
        untyped_count = len(untyped_rels)
        dupes_count = len(duplicates)

        # Calculate overall score as weighted average of category health
        denominator = max(total_entities, 1)
        entity_health = 1.0 - (low_count / denominator)
        rel_health = 1.0 - (untyped_count / denominator)
        dupe_health = 1.0 - (dupes_count / denominator)
        overall_score = max(0.0, min(1.0,
            entity_health * 0.4 + rel_health * 0.3 + dupe_health * 0.3
        ))

        return DataHealth(
            overall_score=overall_score,
            low_confidence_count=low_count,
            untyped_relationships_count=untyped_count,
            potential_duplicates_count=dupes_count,
            total_entities=total_entities,
        )

    except (ServiceUnavailable, SessionExpired, OSError) as e:
        logger.warning("Neo4j unavailable for health check", error=str(e), user_id=str(user_id))
        return DataHealth()

    except Exception as e:
        logger.error("Failed to get data health", error=str(e), user_id=str(user_id))
        raise

    finally:
        await neo4j.close()
