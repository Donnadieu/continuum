"""Neo4j graph database service for cognitive memory.

Provides async Neo4j driver connection and methods for:
- Setting up node and vector indexes
- Indexing canonical records as graph nodes
- Creating relationships between nodes
- Executing Cypher queries
- Vector similarity search
- Rebuilding indexes from canonical storage
"""

import structlog
from typing import Any, Dict, List, Optional

from backend.graph.setup import Neo4jConnection, Neo4jIndexSetup
from backend.graph.query_ops import Neo4jQueryOperations, Neo4jIndexOperations

logger = structlog.get_logger(__name__)


class Neo4jService:
    """Async Neo4j graph database service.

    Manages connection to Neo4j and provides methods for indexing
    canonical records, creating relationships, and executing queries.

    This is the main facade that combines:
    - Neo4jConnection: Connection management
    - Neo4jIndexSetup: Index creation
    - Neo4jQueryOperations: Search and query operations
    - Neo4jIndexOperations: Record indexing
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
        self._connection = Neo4jConnection(uri, username, password)
        self._index_setup = Neo4jIndexSetup(self._connection)
        self._query_ops = Neo4jQueryOperations(self._connection)
        self._index_ops = Neo4jIndexOperations(self._connection)

    async def connect(self) -> None:
        """Establish connection to Neo4j database."""
        await self._connection.connect()

    async def close(self) -> None:
        """Close Neo4j driver connection."""
        await self._connection.close()

    @property
    def is_connected(self) -> bool:
        """Check if connected to Neo4j."""
        return self._connection.is_connected

    @property
    def connection_error(self) -> Optional[str]:
        """Get the connection error if any."""
        return self._connection.connection_error

    async def _get_session(self):
        """Get a Neo4j session."""
        return await self._connection.get_session()

    # =========================================================================
    # Index Setup Operations (delegated to Neo4jIndexSetup)
    # =========================================================================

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
        await self._index_setup.setup_indexes()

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
        await self._index_setup.setup_vector_index(index_name, dimensions, similarity_function)

    # =========================================================================
    # Indexing Operations (delegated to Neo4jIndexOperations)
    # =========================================================================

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
        await self._index_ops.index_record(record_id, record_type, user_id, properties, embedding)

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
        await self._index_ops.create_relationship(
            from_id, from_type, to_id, to_type, relationship_type, properties
        )

    # =========================================================================
    # Query Operations (delegated to Neo4jQueryOperations)
    # =========================================================================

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
        return await self._query_ops.query(cypher, parameters)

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
        return await self._query_ops.semantic_search(
            embedding, user_id, node_type, limit, score_threshold, index_name
        )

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
        return await self._query_ops.rebuild_from_storage(
            canonical_records,
            user_id,
            self._index_ops.index_record,
            self._index_ops.create_relationship,
        )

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
        return await self._query_ops.get_entity_with_episodes(entity_id, user_id, episode_limit)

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
        return await self._query_ops.find_path_between_entities(
            from_entity_id, to_entity_id, user_id, max_depth
        )
