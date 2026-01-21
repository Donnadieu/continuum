"""Memory Dashboard API helper functions.

Shared utilities for memory API endpoints.
"""

import json
from datetime import datetime
from typing import Any, Optional

from backend.graph.service import Neo4jService


def get_neo4j_service() -> Neo4jService:
    """Get Neo4j service instance."""
    return Neo4jService()


def parse_json_field(value: Any, default: Optional[list] = None) -> list:
    """Parse a field that may be a JSON string or already a list."""
    if default is None:
        default = []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return default
    return default


def parse_datetime(value: Any) -> Optional[datetime]:
    """Parse a datetime value that may be a string or datetime."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            return None
    return None


# Cypher query templates for people endpoints
PEOPLE_LIST_QUERY = """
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

PEOPLE_LIST_SEARCH_QUERY = """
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

PEOPLE_COUNT_QUERY = """
MATCH (p:Entity {user_id: $user_id})
WHERE p.entity_type = 'person'
RETURN count(p) as total
"""

PEOPLE_COUNT_SEARCH_QUERY = """
MATCH (p:Entity {user_id: $user_id})
WHERE p.entity_type = 'person'
  AND (p.canonical_name =~ $search_pattern OR p.email =~ $search_pattern)
RETURN count(p) as total
"""

PERSON_DETAILS_QUERY = """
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

PERSON_CHECK_QUERY = """
MATCH (p:Entity {id: $person_id, user_id: $user_id})
WHERE p.entity_type = 'person'
RETURN p {.*} as person
"""

PERSON_UPDATE_QUERY = """
MATCH (p:Entity {id: $person_id, user_id: $user_id})
WHERE p.entity_type = 'person'
SET p += $update_props
RETURN p {.*} as person
"""
