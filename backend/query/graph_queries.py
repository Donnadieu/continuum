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
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Query relationships between entities.

    Args:
        graph: Neo4j service for graph queries
        user_id: User ID for data isolation
        entities: List of entity names to search (if empty, returns recent relationships)
        relationship_types: Types of relationships to find
        limit: Maximum number of relationships to return

    Returns:
        List of relationship evidence
    """
    if not graph or not graph.is_connected:
        return []

    if entities:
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
               rel.user_provided as user_provided,
               CASE WHEN rel.user_provided = true THEN 1.0
                    WHEN rel.is_verified = true THEN 0.95
                    ELSE 0.8 END as confidence_score
        ORDER BY confidence_score DESC
        LIMIT $limit
        """
        names_lower = [name.lower() for name in entities]
        results = await graph.query(
            cypher,
            {"user_id": user_id, "names": names_lower, "limit": limit},
        )
    else:
        # Get recent relationships sorted by confidence when no entities specified
        cypher = """
        MATCH (rel:RelationshipRecord {user_id: $user_id})-[:RELATES_TO]->(person:PersonRecord {user_id: $user_id})
        RETURN 'User' as from_name,
               rel.relationship_type as relationship_type,
               rel as relationship,
               person.canonical_name as to_name,
               rel.id as from_id,
               person.id as to_id,
               rel.is_verified as is_verified,
               rel.user_provided as user_provided,
               CASE WHEN rel.user_provided = true THEN 1.0
                    WHEN rel.is_verified = true THEN 0.95
                    ELSE 0.8 END as confidence_score
        ORDER BY confidence_score DESC
        LIMIT $limit
        """
        results = await graph.query(cypher, {"user_id": user_id, "limit": limit})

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


async def query_episodes(
    graph: Neo4jService,
    user_id: str,
    entities: List[str],
    time_context: Optional[str] = None,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """Query episodes/events related to entities.

    Args:
        graph: Neo4j service for graph queries
        user_id: User ID for data isolation
        entities: List of entity names to search (if empty, returns recent episodes)
        time_context: Optional time filter context
        limit: Maximum number of episodes to return

    Returns:
        List of episode evidence
    """
    if not graph or not graph.is_connected:
        return []

    # Query for episodes involving named entities
    if entities:
        cypher = """
        MATCH (e {user_id: $user_id})-[:PARTICIPATED_IN]->(ep:Episode)
        WHERE (e:Entity OR e:PersonRecord)
          AND (toLower(e.canonical_name) IN $names
               OR toLower(e.name) IN $names)
        RETURN ep {.*} as episode,
               COALESCE(ep.confidence, 0.85) as confidence_score
        ORDER BY confidence_score DESC, ep.occurred_at DESC
        LIMIT $limit
        """
        names_lower = [name.lower() for name in entities]
        results = await graph.query(
            cypher,
            {"user_id": user_id, "names": names_lower, "limit": limit},
        )
    else:
        # Get recent episodes sorted by confidence when no entities specified
        cypher = """
        MATCH (ep:Episode {user_id: $user_id})
        RETURN ep {.*} as episode,
               COALESCE(ep.confidence, 0.85) as confidence_score
        ORDER BY confidence_score DESC, ep.occurred_at DESC
        LIMIT $limit
        """
        results = await graph.query(cypher, {"user_id": user_id, "limit": limit})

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
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """Query semantic knowledge records (claims).

    Args:
        graph: Neo4j service for graph queries
        user_id: User ID for data isolation
        entities: List of entity names to search (if empty, returns recent claims)
        limit: Maximum number of claims to return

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
        RETURN c {.*} as claim,
               COALESCE(c.confidence, 0.5) as confidence_score
        ORDER BY confidence_score DESC
        LIMIT $limit
        """
        results = await graph.query(
            cypher,
            {"user_id": user_id, "names": entities, "limit": limit},
        )
    else:
        # Get claims sorted by confidence when no entities specified
        cypher = """
        MATCH (c:ClaimRecord {user_id: $user_id})
        RETURN c {.*} as claim,
               COALESCE(c.confidence, 0.5) as confidence_score
        ORDER BY confidence_score DESC
        LIMIT $limit
        """
        results = await graph.query(cypher, {"user_id": user_id, "limit": limit})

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
