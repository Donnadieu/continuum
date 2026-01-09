"""Memory Dashboard API endpoints.

Provides endpoints for the memory dashboard UI to access:
- Dashboard statistics (people, episodes, relationships counts)
- People listing with search and pagination
- Person details with graph context
- Episode listing with pagination and filtering
- Person verification/correction
"""

from datetime import datetime
from typing import Annotated, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.api.v1.schemas.memory import (
    EpisodeListResponse,
    EpisodeSummary,
    MemoryStats,
    PersonDetail,
    PersonListResponse,
    PersonSummary,
    PersonVerifyRequest,
    PersonVerifyResponse,
)
from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.graph.service import Neo4jService
from backend.storage.interface import get_storage_service

logger = structlog.get_logger()
router = APIRouter()


def get_neo4j_service() -> Neo4jService:
    """Get Neo4j service instance."""
    return Neo4jService()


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

        await neo4j.close()

        return MemoryStats(
            people_count=people_count,
            episode_count=episode_count,
            relationship_count=relationship_count,
            knowledge_count=knowledge_count,
            preference_count=preference_count,
            last_sync=None,  # TODO: Query from sync status table
        )

    except Exception as e:
        logger.error("Failed to get memory stats", error=str(e), user_id=user_id)
        await neo4j.close()
        return MemoryStats()


@router.get("/people", response_model=PersonListResponse)
async def list_people(
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
    limit: int = Query(default=50, ge=1, le=200, description="Maximum number of results"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    search: Optional[str] = Query(default=None, description="Search by name or email"),
) -> PersonListResponse:
    """
    List people in the user's memory with pagination and search.

    Returns a summary of each person including their relationship to the user
    and last interaction date.
    """
    user_id = str(current_user.id)

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty list")
            return PersonListResponse(items=[], total=0, limit=limit, offset=offset)

        # Build the search query
        if search:
            # Case-insensitive search on name and email
            search_pattern = f"(?i).*{search}.*"
            query = """
            MATCH (p:Entity {user_id: $user_id})
            WHERE p.entity_type = 'person'
              AND (p.canonical_name =~ $search_pattern OR p.email =~ $search_pattern)
            WITH p
            ORDER BY p.canonical_name
            SKIP $offset
            LIMIT $limit
            OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
            WITH p, max(e.occurred_at) as last_interaction
            OPTIONAL MATCH (p)-[r:RELATES_TO]-()
            RETURN p.id as id,
                   p.canonical_name as name,
                   p.email as email,
                   p.company as company,
                   p.title as title,
                   r.relationship_type as relationship_type,
                   last_interaction,
                   p.confidence as confidence
            """

            count_query = """
            MATCH (p:Entity {user_id: $user_id})
            WHERE p.entity_type = 'person'
              AND (p.canonical_name =~ $search_pattern OR p.email =~ $search_pattern)
            RETURN count(p) as total
            """

            params = {
                "user_id": user_id,
                "search_pattern": search_pattern,
                "offset": offset,
                "limit": limit,
            }
        else:
            query = """
            MATCH (p:Entity {user_id: $user_id})
            WHERE p.entity_type = 'person'
            WITH p
            ORDER BY p.canonical_name
            SKIP $offset
            LIMIT $limit
            OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
            WITH p, max(e.occurred_at) as last_interaction
            OPTIONAL MATCH (p)-[r:RELATES_TO]-()
            RETURN p.id as id,
                   p.canonical_name as name,
                   p.email as email,
                   p.company as company,
                   p.title as title,
                   r.relationship_type as relationship_type,
                   last_interaction,
                   p.confidence as confidence
            """

            count_query = """
            MATCH (p:Entity {user_id: $user_id})
            WHERE p.entity_type = 'person'
            RETURN count(p) as total
            """

            params = {
                "user_id": user_id,
                "offset": offset,
                "limit": limit,
            }

        # Execute both queries
        results = await neo4j.query(query, params)
        count_params = {"user_id": user_id}
        if search:
            count_params["search_pattern"] = f"(?i).*{search}.*"
        count_results = await neo4j.query(count_query, count_params)

        total = count_results[0].get("total", 0) if count_results else 0

        items = []
        for row in results:
            # Parse last_interaction if it's a string
            last_interaction = row.get("last_interaction")
            if isinstance(last_interaction, str):
                try:
                    last_interaction = datetime.fromisoformat(last_interaction.replace("Z", "+00:00"))
                except (ValueError, AttributeError):
                    last_interaction = None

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
            total=total,
            limit=limit,
            offset=offset,
        )

    except Exception as e:
        logger.error("Failed to list people", error=str(e), user_id=user_id)
        await neo4j.close()
        return PersonListResponse(items=[], total=0, limit=limit, offset=offset)


@router.get("/people/{person_id}", response_model=PersonDetail)
async def get_person_details(
    person_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
) -> PersonDetail:
    """
    Get full details for a specific person.

    Fetches the canonical record from storage and enriches it with
    graph context (relationships, recent episodes).
    """
    user_id = str(current_user.id)

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Graph database not available",
            )

        # Query person details with recent episodes
        query = """
        MATCH (p:Entity {id: $person_id, user_id: $user_id})
        WHERE p.entity_type = 'person'
        OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
        WITH p, e
        ORDER BY e.occurred_at DESC
        WITH p, collect(e)[0..5] as recent_episodes
        OPTIONAL MATCH (p)-[r:RELATES_TO]-()
        RETURN p {.*} as person,
               r.relationship_type as relationship_type,
               [ep in recent_episodes | ep {.*}] as episodes,
               size([(p)-[:PARTICIPATED_IN]->() | 1]) as episode_count
        """

        results = await neo4j.query(
            query,
            {"person_id": person_id, "user_id": user_id},
        )

        if not results or not results[0].get("person"):
            await neo4j.close()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Person not found",
            )

        row = results[0]
        person_data = row.get("person", {})

        # Parse aliases if stored as JSON string
        aliases = person_data.get("aliases", [])
        if isinstance(aliases, str):
            import json

            try:
                aliases = json.loads(aliases)
            except (json.JSONDecodeError, TypeError):
                aliases = []

        # Parse tags if stored as JSON string
        tags = person_data.get("tags", [])
        if isinstance(tags, str):
            import json

            try:
                tags = json.loads(tags)
            except (json.JSONDecodeError, TypeError):
                tags = []

        # Parse timestamps
        created_at = person_data.get("created_at")
        if isinstance(created_at, str):
            try:
                created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                created_at = None

        updated_at = person_data.get("updated_at")
        if isinstance(updated_at, str):
            try:
                updated_at = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                updated_at = None

        # Build recent episodes
        recent_episodes = []
        episodes_data = row.get("episodes", [])
        for ep in episodes_data:
            if not ep:
                continue
            occurred_at = ep.get("occurred_at")
            if isinstance(occurred_at, str):
                try:
                    occurred_at = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
                except (ValueError, AttributeError):
                    occurred_at = None

            # Count participants
            participant_names = ep.get("participant_names", [])
            if isinstance(participant_names, str):
                import json

                try:
                    participant_names = json.loads(participant_names)
                except (json.JSONDecodeError, TypeError):
                    participant_names = []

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
            id=person_id,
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
        logger.error("Failed to get person details", error=str(e), person_id=person_id, user_id=user_id)
        await neo4j.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve person details",
        )


@router.get("/episodes", response_model=EpisodeListResponse)
async def list_episodes(
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
    limit: int = Query(default=50, ge=1, le=200, description="Maximum number of results"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    episode_type: Optional[str] = Query(
        default=None, description="Filter by episode type (meeting, conversation, milestone, etc.)"
    ),
) -> EpisodeListResponse:
    """
    List episodes in the user's memory with pagination.

    Returns episode summaries ordered by occurrence date (most recent first).
    """
    user_id = str(current_user.id)

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty list")
            return EpisodeListResponse(items=[], total=0, limit=limit, offset=offset)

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
                "limit": limit,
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
                "limit": limit,
            }
            count_params = {"user_id": user_id}

        # Execute queries
        results = await neo4j.query(query, params)
        count_results = await neo4j.query(count_query, count_params)

        total = count_results[0].get("total", 0) if count_results else 0

        items = []
        for row in results:
            # Parse occurred_at if it's a string
            occurred_at = row.get("occurred_at")
            if isinstance(occurred_at, str):
                try:
                    occurred_at = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
                except (ValueError, AttributeError):
                    occurred_at = None

            # Parse participant_names if stored as JSON string
            participant_names = row.get("participant_names", [])
            if isinstance(participant_names, str):
                import json

                try:
                    participant_names = json.loads(participant_names)
                except (json.JSONDecodeError, TypeError):
                    participant_names = []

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
            total=total,
            limit=limit,
            offset=offset,
        )

    except Exception as e:
        logger.error("Failed to list episodes", error=str(e), user_id=user_id)
        await neo4j.close()
        return EpisodeListResponse(items=[], total=0, limit=limit, offset=offset)


@router.put("/people/{person_id}/verify", response_model=PersonVerifyResponse)
async def verify_person(
    person_id: str,
    request: PersonVerifyRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    neo4j: Annotated[Neo4jService, Depends(get_neo4j_service)],
) -> PersonVerifyResponse:
    """
    Verify and optionally correct person information.

    Updates the person's canonical record with corrected information,
    sets is_verified=True, and increments the version number.
    """
    user_id = str(current_user.id)

    try:
        await neo4j.connect()

        if not neo4j.is_connected:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Graph database not available",
            )

        # First check the person exists and belongs to this user
        check_query = """
        MATCH (p:Entity {id: $person_id, user_id: $user_id})
        WHERE p.entity_type = 'person'
        RETURN p {.*} as person
        """

        check_results = await neo4j.query(
            check_query,
            {"person_id": person_id, "user_id": user_id},
        )

        if not check_results or not check_results[0].get("person"):
            await neo4j.close()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Person not found",
            )

        existing_person = check_results[0].get("person", {})
        current_version = existing_person.get("version", 1) or 1

        # Build update properties
        update_props = {
            "is_verified": True,
            "version": current_version + 1,
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }

        # Only update fields that are provided in the request
        if request.name is not None:
            update_props["canonical_name"] = request.name
        if request.email is not None:
            update_props["email"] = request.email
        if request.company is not None:
            update_props["company"] = request.company
        if request.title is not None:
            update_props["title"] = request.title
        if request.phone is not None:
            update_props["phone"] = request.phone
        if request.location is not None:
            update_props["location"] = request.location
        if request.notes is not None:
            update_props["notes"] = request.notes
        if request.relationship_type is not None:
            # Store relationship type on a relationship edge instead of node
            # For now, we'll store it on the node too for easy retrieval
            update_props["relationship_type"] = request.relationship_type

        # Update the person node
        update_query = """
        MATCH (p:Entity {id: $person_id, user_id: $user_id})
        WHERE p.entity_type = 'person'
        SET p += $update_props
        RETURN p {.*} as person
        """

        update_results = await neo4j.query(
            update_query,
            {
                "person_id": person_id,
                "user_id": user_id,
                "update_props": update_props,
            },
        )

        if not update_results or not update_results[0].get("person"):
            await neo4j.close()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update person",
            )

        updated_person = update_results[0].get("person", {})

        # Build the response
        # Parse aliases if stored as JSON string
        aliases = updated_person.get("aliases", [])
        if isinstance(aliases, str):
            import json

            try:
                aliases = json.loads(aliases)
            except (json.JSONDecodeError, TypeError):
                aliases = []

        # Parse tags if stored as JSON string
        tags = updated_person.get("tags", [])
        if isinstance(tags, str):
            import json

            try:
                tags = json.loads(tags)
            except (json.JSONDecodeError, TypeError):
                tags = []

        # Parse timestamps
        created_at = updated_person.get("created_at")
        if isinstance(created_at, str):
            try:
                created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                created_at = None

        updated_at_str = updated_person.get("updated_at")
        if isinstance(updated_at_str, str):
            try:
                updated_at = datetime.fromisoformat(updated_at_str.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                updated_at = datetime.utcnow()
        else:
            updated_at = datetime.utcnow()

        await neo4j.close()

        person_detail = PersonDetail(
            id=person_id,
            name=updated_person.get("canonical_name", "Unknown"),
            email=updated_person.get("email"),
            company=updated_person.get("company"),
            title=updated_person.get("title"),
            phone=updated_person.get("phone"),
            location=updated_person.get("location"),
            notes=updated_person.get("notes"),
            aliases=aliases if isinstance(aliases, list) else [],
            tags=tags if isinstance(tags, list) else [],
            relationship_type=updated_person.get("relationship_type"),
            last_interaction=None,  # Would need another query
            confidence=updated_person.get("confidence", 0.5) or 0.5,
            is_verified=True,
            episode_count=0,  # Would need another query
            recent_episodes=[],
            created_at=created_at,
            updated_at=updated_at,
            version=updated_person.get("version", current_version + 1),
        )

        return PersonVerifyResponse(
            success=True,
            person=person_detail,
            message="Person verified successfully",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to verify person", error=str(e), person_id=person_id, user_id=user_id)
        await neo4j.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify person",
        )
