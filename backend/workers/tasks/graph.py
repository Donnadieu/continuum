"""Graph maintenance tasks.

Handles:
- Graph index rebuilding
- Graph optimization
- Relationship inference
"""

import structlog
from typing import List, Optional
from uuid import UUID

from backend.workers.base import task_registry

logger = structlog.get_logger(__name__)


def register_graph_tasks() -> None:
    """Register graph task handlers."""

    @task_registry.register("graph.rebuild_user")
    async def rebuild_user_graph(user_id: str) -> dict:
        """Rebuild graph index for a specific user.

        Args:
            user_id: User UUID

        Returns:
            Result with record count
        """
        from backend.graph.service import Neo4jService
        from backend.memory.service import get_memory_service

        neo4j = Neo4jService()
        try:
            await neo4j.connect()

            memory_service = get_memory_service(graph=neo4j)
            count = await memory_service.rebuild_graph(UUID(user_id))

            return {"user_id": user_id, "records_indexed": count}

        except Exception as e:
            logger.error("Failed to rebuild graph for user", user_id=user_id, error=str(e))
            raise
        finally:
            await neo4j.close()

    @task_registry.register("graph.index_record")
    async def index_single_record(
        user_id: str,
        record_id: str,
        record_type: str,
        properties: dict,
    ) -> bool:
        """Index a single record in the graph.

        Args:
            user_id: User UUID
            record_id: Record URN
            record_type: Type of record
            properties: Record properties

        Returns:
            True if indexed successfully
        """
        from backend.graph.service import Neo4jService

        neo4j = Neo4jService()
        try:
            await neo4j.connect()

            await neo4j.index_record(
                record_id=record_id,
                record_type=record_type,
                user_id=user_id,
                properties=properties,
            )

            logger.debug("Indexed record in graph", record_id=record_id)
            return True

        except Exception as e:
            logger.error("Failed to index record", record_id=record_id, error=str(e))
            return False
        finally:
            await neo4j.close()

    @task_registry.register("graph.create_relationship")
    async def create_graph_relationship(
        from_id: str,
        from_type: str,
        to_id: str,
        to_type: str,
        relationship_type: str,
        properties: Optional[dict] = None,
    ) -> bool:
        """Create a relationship in the graph.

        Args:
            from_id: Source node ID
            from_type: Source node type
            to_id: Target node ID
            to_type: Target node type
            relationship_type: Relationship type
            properties: Optional relationship properties

        Returns:
            True if created successfully
        """
        from backend.graph.service import Neo4jService

        neo4j = Neo4jService()
        try:
            await neo4j.connect()

            await neo4j.create_relationship(
                from_id=from_id,
                from_type=from_type,
                to_id=to_id,
                to_type=to_type,
                relationship_type=relationship_type,
                properties=properties,
            )

            logger.debug("Created relationship", from_id=from_id, to_id=to_id)
            return True

        except Exception as e:
            logger.error("Failed to create relationship", error=str(e))
            return False
        finally:
            await neo4j.close()

    @task_registry.register("graph.infer_relationships")
    async def infer_relationships(user_id: str) -> dict:
        """Infer relationships between entities for a user.

        Uses patterns and co-occurrence to suggest relationships.

        Args:
            user_id: User UUID

        Returns:
            Result with inferred relationship count
        """
        from backend.graph.service import Neo4jService

        neo4j = Neo4jService()
        try:
            await neo4j.connect()

            # Find entities that appear together in episodes but aren't linked
            query = """
            MATCH (e1:Entity {user_id: $user_id})-[:PARTICIPATED_IN]->(ep:Episode)
                  <-[:PARTICIPATED_IN]-(e2:Entity {user_id: $user_id})
            WHERE e1.id < e2.id
            AND NOT (e1)-[:RELATES_TO]-(e2)
            WITH e1, e2, COUNT(ep) as shared_episodes
            WHERE shared_episodes >= 3
            RETURN e1.id as entity1, e2.id as entity2, shared_episodes
            ORDER BY shared_episodes DESC
            LIMIT 50
            """

            results = await neo4j.query(query, {"user_id": user_id})

            # Create inferred relationships
            count = 0
            for row in results:
                await neo4j.create_relationship(
                    from_id=row["entity1"],
                    from_type="Entity",
                    to_id=row["entity2"],
                    to_type="Entity",
                    relationship_type="RELATED_TO",
                    properties={
                        "inferred": True,
                        "shared_episodes": row["shared_episodes"],
                        "confidence": min(0.9, row["shared_episodes"] * 0.1),
                    },
                )
                count += 1

            logger.info("Inferred relationships for user", count=count, user_id=user_id)
            return {"user_id": user_id, "relationships_created": count}

        except Exception as e:
            logger.error("Failed to infer relationships", error=str(e))
            raise
        finally:
            await neo4j.close()

    @task_registry.register("graph.optimize_indexes")
    async def optimize_graph_indexes() -> bool:
        """Optimize graph database indexes.

        Returns:
            True if optimization completed
        """
        from backend.graph.service import Neo4jService

        neo4j = Neo4jService()
        try:
            await neo4j.connect()

            # Run index optimization (Neo4j specific)
            await neo4j.query("CALL db.awaitIndexes(300)")
            logger.info("Graph indexes optimized")
            return True

        except Exception as e:
            logger.error("Failed to optimize indexes", error=str(e))
            return False
        finally:
            await neo4j.close()

    logger.debug("Graph tasks registered")
