"""Graph query functions for evidence retrieval.

Provides specialized graph query functions:
- Entity lookups by name
- Relationship queries
- Episode/event queries
- Semantic knowledge queries
"""

import structlog
from typing import Any, Dict, List, Optional

from backend.graph.service import Neo4jService

logger = structlog.get_logger(__name__)


async def lookup_entity_by_name(
    graph: Neo4jService,
    user_id: str,
    entity_name: str,
) -> List[Dict[str, Any]]:
    """Look up an entity by name.

    Args:
        graph: Neo4j service for graph queries
        user_id: User ID for data isolation
        entity_name: Name to search for

    Returns:
        List of matching entity evidence
    """
    if not graph or not graph.is_connected:
        return []

    # Case-insensitive name search across PersonRecord nodes
    # Also include relationship info if available
    cypher = """
    MATCH (person:PersonRecord {user_id: $user_id})
    WHERE toLower(person.canonical_name) CONTAINS toLower($name)
       OR toLower(person.name) CONTAINS toLower($name)
    OPTIONAL MATCH (rel:RelationshipRecord {user_id: $user_id})-[:RELATES_TO]->(person)
    WITH person, rel
    RETURN person {
        .*,
        relationship_type: rel.relationship_type,
        relationship_verified: rel.is_verified,
        relationship_user_provided: rel.user_provided
    } as entity
    LIMIT 10
    """

    results = await graph.query(
        cypher,
        {"user_id": user_id, "name": entity_name},
    )

    evidence = []
    for result in results:
        entity = result.get("entity", {})
        if entity:
            evidence.append({
                "type": "entity",
                "source_type": "entity",
                "source_id": entity.get("id", ""),
                "name": entity.get("canonical_name") or entity.get("name", ""),
                "entity_type": entity.get("entity_type", "unknown"),
                "entity_id": entity.get("id", ""),
                "data": entity,
                "confidence": entity.get("confidence", 0.9),
            })

    return evidence


async def query_relationships(
    graph: Neo4jService,
    user_id: str,
    entities: List[str],
    relationship_types: List[str],
) -> List[Dict[str, Any]]:
    """Query relationships between entities.

    Args:
        graph: Neo4j service for graph queries
        user_id: User ID for data isolation
        entities: List of entity names to search
        relationship_types: Types of relationships to find

    Returns:
        List of relationship evidence
    """
    if not entities or not graph or not graph.is_connected:
        return []

    # Query for relationships involving any of the named entities
    # Architecture: (RelationshipRecord)-[:RELATES_TO]->(PersonRecord)
    cypher = """
    MATCH (rel:RelationshipRecord {user_id: $user_id})-[:RELATES_TO]->(person:PersonRecord {user_id: $user_id})
    WHERE toLower(person.canonical_name) IN $names
       OR toLower(person.name) IN $names
    RETURN 'User' as from_name,
           rel.relationship_type as relationship_type,
           rel as relationship,
           person.canonical_name as to_name,
           rel.id as from_id,
           person.id as to_id,
           rel.is_verified as is_verified,
           rel.user_provided as user_provided
    LIMIT 20
    """

    names_lower = [name.lower() for name in entities]
    results = await graph.query(
        cypher,
        {"user_id": user_id, "names": names_lower},
    )

    evidence = []
    for result in results:
        from_name = result.get("from_name", "?")
        to_name = result.get("to_name", "?")
        rel_type = result.get("relationship_type", "RELATES_TO")
        is_verified = result.get("is_verified", False)
        user_provided = result.get("user_provided", False)
        # User-provided relationships have highest confidence
        confidence = 1.0 if user_provided else (0.95 if is_verified else 0.8)
        evidence.append({
            "type": "relationship",
            "source_type": "relationship",
            "source_id": f"{result.get('from_id', '')}-{rel_type}-{result.get('to_id', '')}",
            "from_name": from_name,
            "to_name": to_name,
            "relationship_type": rel_type,
            "data": result.get("relationship", {}),
            "confidence": confidence,
            "is_verified": is_verified,
            "user_provided": user_provided,
        })

    return evidence


def _parse_time_context(time_context: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """Parse time context string into date range.

    Args:
        time_context: Natural language time context (e.g., "today", "this week", "yesterday")

    Returns:
        Tuple of (start_date, end_date) in ISO format, or (None, None) if not parseable
    """
    if not time_context:
        return None, None

    from datetime import datetime, timedelta, timezone

    time_context_lower = time_context.lower().strip()
    today = datetime.now(timezone.utc).date()

    if time_context_lower in ("today", "now", "current"):
        start = today.isoformat()
        end = (today + timedelta(days=1)).isoformat()
        return start, end
    elif time_context_lower == "yesterday":
        start = (today - timedelta(days=1)).isoformat()
        end = today.isoformat()
        return start, end
    elif time_context_lower == "tomorrow":
        start = (today + timedelta(days=1)).isoformat()
        end = (today + timedelta(days=2)).isoformat()
        return start, end
    elif time_context_lower in ("this week", "week"):
        # Start of week (Monday)
        start_of_week = today - timedelta(days=today.weekday())
        end_of_week = start_of_week + timedelta(days=7)
        return start_of_week.isoformat(), end_of_week.isoformat()
    elif time_context_lower in ("next week",):
        start_of_week = today - timedelta(days=today.weekday())
        next_week_start = start_of_week + timedelta(days=7)
        next_week_end = next_week_start + timedelta(days=7)
        return next_week_start.isoformat(), next_week_end.isoformat()
    elif time_context_lower in ("last week", "past week"):
        start_of_week = today - timedelta(days=today.weekday())
        last_week_start = start_of_week - timedelta(days=7)
        return last_week_start.isoformat(), start_of_week.isoformat()
    elif time_context_lower in ("this month", "month"):
        start = today.replace(day=1).isoformat()
        # First day of next month
        if today.month == 12:
            end = today.replace(year=today.year + 1, month=1, day=1).isoformat()
        else:
            end = today.replace(month=today.month + 1, day=1).isoformat()
        return start, end

    return None, None


async def query_episodes(
    graph: Neo4jService,
    user_id: str,
    entities: List[str],
    time_context: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Query episodes/events related to entities.

    Args:
        graph: Neo4j service for graph queries
        user_id: User ID for data isolation
        entities: List of entity names to search
        time_context: Optional time filter context (e.g., "today", "this week")

    Returns:
        List of episode evidence
    """
    if not graph or not graph.is_connected:
        return []

    # Parse time context into date range
    start_date, end_date = _parse_time_context(time_context)

    # Build time filter clause
    time_filter = ""
    params: dict = {"user_id": user_id}

    if start_date and end_date:
        time_filter = "AND ep.occurred_at >= $start_date AND ep.occurred_at < $end_date"
        params["start_date"] = start_date
        params["end_date"] = end_date

    # Query for episodes involving named entities
    if entities:
        cypher = f"""
        MATCH (e {{user_id: $user_id}})-[:PARTICIPATED_IN]->(ep:EpisodeRecord)
        WHERE (e:Entity OR e:PersonRecord)
          AND (toLower(e.canonical_name) IN $names
               OR toLower(e.name) IN $names)
          {time_filter}
        RETURN ep {{.*}} as episode
        ORDER BY ep.occurred_at DESC
        LIMIT 20
        """
        params["names"] = [name.lower() for name in entities]
        results = await graph.query(cypher, params)
    else:
        # Get episodes without entity filter (use time filter if present)
        cypher = f"""
        MATCH (ep:EpisodeRecord {{user_id: $user_id}})
        WHERE true {time_filter}
        RETURN ep {{.*}} as episode
        ORDER BY ep.occurred_at DESC
        LIMIT 20
        """
        results = await graph.query(cypher, params)

    evidence = []
    for result in results:
        episode = result.get("episode", {})
        if episode:
            evidence.append({
                "type": "episode",
                "source_type": "episode",
                "source_id": episode.get("id", ""),
                "summary": episode.get("summary", ""),
                "timestamp": episode.get("occurred_at") or episode.get("timestamp"),
                "episode_type": episode.get("event_type") or episode.get("episode_type", "unknown"),
                "data": episode,
                "confidence": 0.85,
            })

    return evidence


async def query_semantic_knowledge(
    graph: Neo4jService,
    user_id: str,
    entities: List[str],
) -> List[Dict[str, Any]]:
    """Query semantic knowledge records (claims).

    Args:
        graph: Neo4j service for graph queries
        user_id: User ID for data isolation
        entities: List of entity names to search

    Returns:
        List of semantic knowledge evidence
    """
    if not graph or not graph.is_connected:
        return []

    # Query for claims related to entities
    if entities:
        cypher = """
        MATCH (c:ClaimRecord {user_id: $user_id})
        WHERE ANY(name IN $names WHERE toLower(c.claim_text) CONTAINS toLower(name))
        RETURN c {.*} as claim
        ORDER BY c.confidence DESC
        LIMIT 10
        """
        results = await graph.query(
            cypher,
            {"user_id": user_id, "names": entities},
        )
    else:
        # Get high-confidence claims without entity filter
        cypher = """
        MATCH (c:ClaimRecord {user_id: $user_id})
        WHERE c.confidence > 0.7
        RETURN c {.*} as claim
        ORDER BY c.confidence DESC
        LIMIT 10
        """
        results = await graph.query(cypher, {"user_id": user_id})

    evidence = []
    for result in results:
        claim = result.get("claim", {})
        if claim:
            evidence.append({
                "type": "claim",
                "source_type": "claim",
                "source_id": claim.get("id", ""),
                "claim_text": claim.get("claim_text", ""),
                "claim_type": claim.get("claim_type", "unknown"),
                "confidence": claim.get("confidence", 0.5),
                "data": claim,
            })

    return evidence
