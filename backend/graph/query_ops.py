"""Neo4j query operations.

Handles query operations for Neo4j:
- Semantic search
- Entity queries with episodes
- Path finding between entities
- Index rebuilding
"""

import json
import structlog
from typing import Any, Dict, List, Optional
from uuid import UUID

from backend.graph.setup import Neo4jConnection

logger = structlog.get_logger(__name__)


class Neo4jQueryOperations:
    """Neo4j query operations.

    Handles querying, searching, and data retrieval from Neo4j.
    """

    def __init__(self, connection: Neo4jConnection):
        """Initialize query operations.

        Args:
            connection: Neo4j connection manager.
        """
        self._connection = connection

    async def query(
        self,
        cypher: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Execute arbitrary Cypher query.

        Args:
            cypher: Cypher query string
            parameters: Query parameters

        Returns:
            List of result records as dictionaries
        """
        if not self._connection.is_connected:
            logger.warning("Neo4j not connected, returning empty results")
            return []

        async with await self._connection.get_session() as session:
            result = await session.run(cypher, parameters or {})
            records = await result.data()
            return records

    async def semantic_search(
        self,
        embedding: List[float],
        user_id: str,
        node_type: str = "Entity",
        limit: int = 10,
        score_threshold: float = 0.7,
        index_name: str = "entity_embeddings",
    ) -> List[Dict[str, Any]]:
        """Vector similarity search for semantically related nodes.

        Args:
            embedding: Query embedding vector
            user_id: Filter to user's nodes only
            node_type: Node label to search (default: Entity)
            limit: Maximum results to return
            score_threshold: Minimum similarity score (0-1)
            index_name: Name of vector index to use

        Returns:
            List of matching nodes with similarity scores
        """
        if not self._connection.is_connected:
            logger.warning("Neo4j not connected, returning empty results")
            return []

        query = f"""
        CALL db.index.vector.queryNodes($index_name, $limit, $embedding)
        YIELD node, score
        WHERE node.user_id = $user_id AND score >= $threshold
        RETURN node {{.*, score: score}} as result
        ORDER BY score DESC
        """

        async with await self._connection.get_session() as session:
            result = await session.run(
                query,
                index_name=index_name,
                limit=limit,
                embedding=embedding,
                user_id=str(user_id),
                threshold=score_threshold,
            )
            records = await result.data()
            return [r["result"] for r in records]

    async def get_entity_with_episodes(
        self,
        entity_id: str,
        user_id: str,
        episode_limit: int = 10,
    ) -> Optional[Dict[str, Any]]:
        """Get entity with its associated episodes.

        Args:
            entity_id: Entity ID to retrieve
            user_id: Owner user ID
            episode_limit: Max episodes to return

        Returns:
            Entity data with episodes, or None if not found
        """
        query = """
        MATCH (e:Entity {id: $entity_id, user_id: $user_id})
        OPTIONAL MATCH (e)-[:PARTICIPATED_IN]->(ep:Episode)
        WITH e, ep
        ORDER BY ep.timestamp DESC
        LIMIT $limit
        WITH e, collect(ep) as episodes
        RETURN e {.*, episodes: [ep in episodes | ep {.*}]} as entity
        """

        results = await self.query(
            query,
            {
                "entity_id": entity_id,
                "user_id": str(user_id),
                "limit": episode_limit,
            },
        )

        if results:
            return results[0].get("entity")
        return None

    async def find_path_between_entities(
        self,
        from_entity_id: str,
        to_entity_id: str,
        user_id: str,
        max_depth: int = 4,
    ) -> List[Dict[str, Any]]:
        """Find relationship path between two entities.

        Args:
            from_entity_id: Starting entity ID
            to_entity_id: Target entity ID
            user_id: Owner user ID
            max_depth: Maximum path depth to search

        Returns:
            List of paths with nodes and relationships
        """
        query = f"""
        MATCH path = shortestPath(
            (from:Entity {{id: $from_id, user_id: $user_id}})-[*1..{max_depth}]-
            (to:Entity {{id: $to_id, user_id: $user_id}})
        )
        RETURN [n in nodes(path) | n {{.*}}] as nodes,
               [r in relationships(path) | type(r)] as relationship_types
        """

        return await self.query(
            query,
            {
                "from_id": from_entity_id,
                "to_id": to_entity_id,
                "user_id": str(user_id),
            },
        )

    async def rebuild_from_storage(
        self,
        canonical_records: List[Dict[str, Any]],
        user_id: str,
        index_func,
        create_relationship_func,
    ) -> int:
        """Rebuild graph index from canonical storage files.

        Clears existing user data and reindexes from source of truth.

        Args:
            canonical_records: List of canonical records to index
            user_id: User whose data to rebuild
            index_func: Function to index a record
            create_relationship_func: Function to create a relationship

        Returns:
            Number of records indexed
        """
        if not self._connection.is_connected:
            logger.warning("Neo4j not connected, skipping rebuild")
            return 0

        # Clear existing user data
        clear_query = """
        MATCH (n)
        WHERE n.user_id = $user_id
        DETACH DELETE n
        """

        async with await self._connection.get_session() as session:
            await session.run(clear_query, user_id=str(user_id))

        logger.info("Cleared existing graph data for user", user_id=str(user_id))

        # Index all records
        count = 0
        for record in canonical_records:
            record_type = record.get("type", "Entity")
            record_id = record.get("id", "")
            properties = record.get("properties", {})
            embedding = record.get("embedding")

            await index_func(
                record_id=record_id,
                record_type=record_type,
                user_id=user_id,
                properties=properties,
                embedding=embedding,
            )
            count += 1

            # Index relationships if present
            for rel in record.get("relationships", []):
                await create_relationship_func(
                    from_id=record_id,
                    from_type=record_type,
                    to_id=rel["to_id"],
                    to_type=rel.get("to_type", "Entity"),
                    relationship_type=rel["type"],
                    properties=rel.get("properties"),
                )

        logger.info("Rebuilt graph index", count=count, user_id=str(user_id))
        return count


class Neo4jIndexOperations:
    """Neo4j indexing operations.

    Handles record indexing and relationship creation.
    """

    def __init__(self, connection: Neo4jConnection):
        """Initialize index operations.

        Args:
            connection: Neo4j connection manager.
        """
        self._connection = connection

    async def index_record(
        self,
        record_id: str,
        record_type: str,
        user_id: str,
        properties: Dict[str, Any],
        embedding: Optional[List[float]] = None,
    ) -> None:
        """Index a canonical record as a graph node.

        Args:
            record_id: Unique identifier for the record
            record_type: Type of record (Entity, Episode, Event, etc.)
            user_id: Owner user ID
            properties: Node properties to store
            embedding: Optional vector embedding for semantic search
        """
        if not self._connection.is_connected:
            logger.warning("Neo4j not connected, skipping record indexing")
            return

        # Sanitize properties for Neo4j (remove None values, convert UUIDs)
        clean_props = {}
        for key, value in properties.items():
            if value is not None:
                if isinstance(value, UUID):
                    clean_props[key] = str(value)
                elif isinstance(value, dict):
                    # Store dicts as JSON strings
                    clean_props[key] = json.dumps(value)
                elif isinstance(value, list):
                    # Store lists of primitives natively in Neo4j
                    # Neo4j supports lists of strings/numbers natively
                    if all(isinstance(item, (str, int, float, bool)) for item in value):
                        clean_props[key] = value
                    else:
                        clean_props[key] = json.dumps(value)
                else:
                    clean_props[key] = value

        # Add required fields
        clean_props["id"] = record_id
        clean_props["user_id"] = str(user_id)

        # Add embedding if provided
        if embedding:
            clean_props["embedding"] = embedding

        query = f"""
        MERGE (n:{record_type} {{id: $id, user_id: $user_id}})
        SET n += $properties
        RETURN n
        """

        async with await self._connection.get_session() as session:
            await session.run(
                query,
                id=record_id,
                user_id=str(user_id),
                properties=clean_props,
            )

        logger.debug("Indexed record", record_type=record_type, record_id=record_id)

    async def create_relationship(
        self,
        from_id: str,
        from_type: str,
        to_id: str,
        to_type: str,
        relationship_type: str,
        properties: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Create an edge between two nodes.

        Args:
            from_id: Source node ID
            from_type: Source node label (Entity, Episode, etc.)
            to_id: Target node ID
            to_type: Target node label
            relationship_type: Type of relationship (RELATES_TO, PARTICIPATED_IN, etc.)
            properties: Optional relationship properties
        """
        if not self._connection.is_connected:
            logger.warning("Neo4j not connected, skipping relationship creation")
            return

        # Sanitize relationship properties
        rel_props = {}
        if properties:
            for key, value in properties.items():
                if value is not None:
                    if isinstance(value, UUID):
                        rel_props[key] = str(value)
                    else:
                        rel_props[key] = value

        query = f"""
        MATCH (from:{from_type} {{id: $from_id}})
        MATCH (to:{to_type} {{id: $to_id}})
        MERGE (from)-[r:{relationship_type}]->(to)
        SET r += $properties
        RETURN r
        """

        async with await self._connection.get_session() as session:
            await session.run(
                query,
                from_id=from_id,
                to_id=to_id,
                properties=rel_props,
            )

        logger.debug("Created relationship", from_id=from_id, relationship_type=relationship_type, to_id=to_id)
