"""Graph database integration for cognitive memory.

This module provides Neo4j graph database services for:
- Indexing canonical records as nodes with relationships
- Vector similarity search for semantic queries
- Cypher query execution for graph traversal
- Rebuilding indexes from canonical storage
"""

from backend.graph.service import Neo4jService
from backend.graph.queries import (
    WHO_IS_QUERY,
    HOW_DO_I_KNOW_QUERY,
    FIND_CONNECTIONS_QUERY,
    ENTITY_HISTORY_QUERY,
)

__all__ = [
    "Neo4jService",
    "WHO_IS_QUERY",
    "HOW_DO_I_KNOW_QUERY",
    "FIND_CONNECTIONS_QUERY",
    "ENTITY_HISTORY_QUERY",
]
