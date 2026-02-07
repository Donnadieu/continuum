"""Neo4j connection and index setup.

Handles connection management and index creation for Neo4j:
- Driver connection establishment
- Node and vector index setup
- Connection lifecycle management
"""

import structlog
from typing import Optional

from neo4j import AsyncGraphDatabase, AsyncDriver, AsyncSession
from neo4j.exceptions import ServiceUnavailable, AuthError

from backend.config import get_settings

logger = structlog.get_logger(__name__)


class Neo4jConnection:
    """Neo4j connection manager.

    Handles driver connection establishment and lifecycle management.
    """

    def __init__(
        self,
        uri: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ):
        """Initialize connection manager.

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
        self._connection_error: Optional[str] = None

    @property
    def uri(self) -> Optional[str]:
        """Get the connection URI."""
        return self._uri

    @property
    def is_connected(self) -> bool:
        """Check if connected to Neo4j."""
        return self._driver is not None

    @property
    def connection_error(self) -> Optional[str]:
        """Get the connection error if any."""
        return self._connection_error

    async def connect(self) -> None:
        """Establish connection to Neo4j database."""
        if not self._uri:
            self._connection_error = "Neo4j URI not configured"
            logger.warning("Neo4j URI not configured, graph features disabled")
            return

        if not self._password:
            self._connection_error = "Neo4j password not configured"
            logger.warning("Neo4j password not configured, graph features disabled")
            return

        try:
            self._driver = AsyncGraphDatabase.driver(
                self._uri,
                auth=(self._username, self._password),
            )
            # Verify connectivity
            await self._driver.verify_connectivity()
            logger.info("Connected to Neo4j", uri=self._uri)
        except (ServiceUnavailable, AuthError) as e:
            logger.error("Failed to connect to Neo4j", error=str(e))
            self._driver = None
            raise

    async def close(self) -> None:
        """Close Neo4j driver connection."""
        if self._driver:
            await self._driver.close()
            self._driver = None
            logger.info("Neo4j connection closed")

    async def get_session(self) -> AsyncSession:
        """Get a Neo4j session."""
        if not self._driver:
            raise RuntimeError("Neo4j driver not connected. Call connect() first.")
        return self._driver.session()


class Neo4jIndexSetup:
    """Neo4j index setup operations.

    Handles creation of node constraints, indexes, and vector indexes.
    """

    def __init__(self, connection: Neo4jConnection):
        """Initialize index setup.

        Args:
            connection: Neo4j connection manager.
        """
        self._connection = connection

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
        if not self._connection.is_connected:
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
            FOR (ep:EpisodeRecord) REQUIRE ep.id IS UNIQUE
            """,
            """
            CREATE INDEX episode_timestamp_index IF NOT EXISTS
            FOR (ep:EpisodeRecord) ON (ep.timestamp)
            """,
            """
            CREATE INDEX episode_user_index IF NOT EXISTS
            FOR (ep:EpisodeRecord) ON (ep.user_id)
            """,
            # Relationship type index
            """
            CREATE INDEX relationship_type_index IF NOT EXISTS
            FOR ()-[r:RELATES_TO]-() ON (r.relationship_type)
            """,
        ]

        async with await self._connection.get_session() as session:
            for query in index_queries:
                try:
                    await session.run(query)
                except Exception as e:
                    # Index might already exist, log and continue
                    logger.debug("Index creation note", error=str(e))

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
        if not self._connection.is_connected:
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

        async with await self._connection.get_session() as session:
            try:
                await session.run(query)
                logger.info("Vector index created/verified", index_name=index_name)
            except Exception as e:
                logger.error("Failed to create vector index", error=str(e))
                raise
