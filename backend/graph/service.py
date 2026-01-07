"""Neo4j graph database service for cognitive memory.

Provides async Neo4j driver connection and methods for:
- Setting up node and vector indexes
- Indexing canonical records as graph nodes
- Creating relationships between nodes
- Executing Cypher queries
- Vector similarity search
- Rebuilding indexes from canonical storage
"""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from neo4j import AsyncGraphDatabase, AsyncDriver, AsyncSession
from neo4j.exceptions import ServiceUnavailable, AuthError

from backend.config import get_settings

logger = logging.getLogger(__name__)


class Neo4jService:
    """Async Neo4j graph database service.

    Manages connection to Neo4j and provides methods for indexing
    canonical records, creating relationships, and executing queries.
    """

    def __init__(
        self,
        uri: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ):
        """Initialize Neo4j service.

        Args:
            uri: Neo4j connection URI (bolt:// or neo4j://)
            username: Neo4j username
            password: Neo4j password

        If not provided, values are loaded from settings.
        """
        settings = get_settings()
        self._uri = uri or settings.neo4j_uri
        self._username = username or settings.neo4j_username
        self._password = password or settings.neo4j_password
        self._driver: Optional[AsyncDriver] = None

    async def connect(self) -> None:
        """Establish connection to Neo4j database."""
        if not self._uri:
            logger.warning("Neo4j URI not configured, graph features disabled")
            return

        if not self._password:
            logger.warning("Neo4j password not configured, graph features disabled")
            return

        try:
            self._driver = AsyncGraphDatabase.driver(
                self._uri,
                auth=(self._username, self._password),
            )
            # Verify connectivity
            await self._driver.verify_connectivity()
            logger.info(f"Connected to Neo4j at {self._uri}")
        except (ServiceUnavailable, AuthError) as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            self._driver = None
            raise

    async def close(self) -> None:
        """Close Neo4j driver connection."""
        if self._driver:
            await self._driver.close()
            self._driver = None
            logger.info("Neo4j connection closed")

    @property
    def is_connected(self) -> bool:
        """Check if connected to Neo4j."""
        return self._driver is not None

    async def _get_session(self) -> AsyncSession:
        """Get a Neo4j session."""
        if not self._driver:
            raise RuntimeError("Neo4j driver not connected. Call connect() first.")
        return self._driver.session()

    async def setup_indexes(self) -> None:
        """Create node and vector indexes for efficient querying.

        Creates:
        - Unique constraint on Entity.id
        - Index on Entity.canonical_name
        - Index on Entity.entity_type
        - Vector index on Entity.embedding (if vector search enabled)
        - Index on Episode.id
        - Index on Episode.timestamp
        """
        if not self._driver:
            logger.warning("Neo4j not connected, skipping index setup")
            return

        index_queries = [
            # Entity constraints and indexes
            """
            CREATE CONSTRAINT entity_id_unique IF NOT EXISTS
            FOR (e:Entity) REQUIRE e.id IS UNIQUE
            """,
            """
            CREATE INDEX entity_name_index IF NOT EXISTS
            FOR (e:Entity) ON (e.canonical_name)
            """,
            """
            CREATE INDEX entity_type_index IF NOT EXISTS
            FOR (e:Entity) ON (e.entity_type)
            """,
            """
            CREATE INDEX entity_user_index IF NOT EXISTS
            FOR (e:Entity) ON (e.user_id)
            """,
            # Episode constraints and indexes
            """
            CREATE CONSTRAINT episode_id_unique IF NOT EXISTS
            FOR (ep:Episode) REQUIRE ep.id IS UNIQUE
            """,
            """
            CREATE INDEX episode_timestamp_index IF NOT EXISTS
            FOR (ep:Episode) ON (ep.timestamp)
            """,
            """
            CREATE INDEX episode_user_index IF NOT EXISTS
            FOR (ep:Episode) ON (ep.user_id)
            """,
            # Relationship type index
            """
            CREATE INDEX relationship_type_index IF NOT EXISTS
            FOR ()-[r:RELATES_TO]-() ON (r.relationship_type)
            """,
        ]

        async with await self._get_session() as session:
            for query in index_queries:
                try:
                    await session.run(query)
                except Exception as e:
                    # Index might already exist, log and continue
                    logger.debug(f"Index creation note: {e}")

        logger.info("Neo4j indexes setup complete")

    async def setup_vector_index(
        self,
        index_name: str = "entity_embeddings",
        dimensions: int = 1536,
        similarity_function: str = "cosine",
    ) -> None:
        """Create vector index for semantic similarity search.

        Args:
            index_name: Name of the vector index
            dimensions: Embedding vector dimensions (1536 for OpenAI text-embedding-3-small)
            similarity_function: Similarity function (cosine, euclidean, or dotproduct)
        """
        if not self._driver:
            logger.warning("Neo4j not connected, skipping vector index setup")
            return

        query = f"""
        CREATE VECTOR INDEX {index_name} IF NOT EXISTS
        FOR (e:Entity) ON (e.embedding)
        OPTIONS {{
            indexConfig: {{
                `vector.dimensions`: {dimensions},
                `vector.similarity_function`: '{similarity_function}'
            }}
        }}
        """

        async with await self._get_session() as session:
            try:
                await session.run(query)
                logger.info(f"Vector index '{index_name}' created/verified")
            except Exception as e:
                logger.error(f"Failed to create vector index: {e}")
                raise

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
        if not self._driver:
            logger.warning("Neo4j not connected, skipping record indexing")
            return

        # Sanitize properties for Neo4j (remove None values, convert UUIDs)
        clean_props = {}
        for key, value in properties.items():
            if value is not None:
                if isinstance(value, UUID):
                    clean_props[key] = str(value)
                elif isinstance(value, (dict, list)):
                    # Store complex types as JSON strings
                    import json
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

        async with await self._get_session() as session:
            await session.run(
                query,
                id=record_id,
                user_id=str(user_id),
                properties=clean_props,
            )

        logger.debug(f"Indexed {record_type} record: {record_id}")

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
        if not self._driver:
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

        async with await self._get_session() as session:
            await session.run(
                query,
                from_id=from_id,
                to_id=to_id,
                properties=rel_props,
            )

        logger.debug(f"Created relationship: {from_id} -[{relationship_type}]-> {to_id}")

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
        if not self._driver:
            logger.warning("Neo4j not connected, returning empty results")
            return []

        async with await self._get_session() as session:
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
        if not self._driver:
            logger.warning("Neo4j not connected, returning empty results")
            return []

        query = f"""
        CALL db.index.vector.queryNodes($index_name, $limit, $embedding)
        YIELD node, score
        WHERE node.user_id = $user_id AND score >= $threshold
        RETURN node {{.*, score: score}} as result
        ORDER BY score DESC
        """

        async with await self._get_session() as session:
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

    async def rebuild_from_storage(
        self,
        canonical_records: List[Dict[str, Any]],
        user_id: str,
    ) -> int:
        """Rebuild graph index from canonical storage files.

        Clears existing user data and reindexes from source of truth.

        Args:
            canonical_records: List of canonical records to index
            user_id: User whose data to rebuild

        Returns:
            Number of records indexed
        """
        if not self._driver:
            logger.warning("Neo4j not connected, skipping rebuild")
            return 0

        # Clear existing user data
        clear_query = """
        MATCH (n)
        WHERE n.user_id = $user_id
        DETACH DELETE n
        """

        async with await self._get_session() as session:
            await session.run(clear_query, user_id=str(user_id))

        logger.info(f"Cleared existing graph data for user {user_id}")

        # Index all records
        count = 0
        for record in canonical_records:
            record_type = record.get("type", "Entity")
            record_id = record.get("id", "")
            properties = record.get("properties", {})
            embedding = record.get("embedding")

            await self.index_record(
                record_id=record_id,
                record_type=record_type,
                user_id=user_id,
                properties=properties,
                embedding=embedding,
            )
            count += 1

            # Index relationships if present
            for rel in record.get("relationships", []):
                await self.create_relationship(
                    from_id=record_id,
                    from_type=record_type,
                    to_id=rel["to_id"],
                    to_type=rel.get("to_type", "Entity"),
                    relationship_type=rel["type"],
                    properties=rel.get("properties"),
                )

        logger.info(f"Rebuilt graph index: {count} records for user {user_id}")
        return count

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
