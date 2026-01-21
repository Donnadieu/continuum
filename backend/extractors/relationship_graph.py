"""Neo4j graph operations for relationship extraction.

Handles graph queries and edge creation for the relationship extractor.
Separates graph concerns from LLM extraction logic.
"""

import structlog
from datetime import datetime
from typing import Any

from backend.graph.service import Neo4jService

logger = structlog.get_logger(__name__)


class RelationshipGraphOps:
    """Graph operations for relationship extraction.

    Handles Neo4j queries for person lookups, edge creation, and
    retrieving known people from the user's knowledge graph.
    """

    def __init__(self, graph: Neo4jService | None = None):
        """Initialize graph operations.

        Args:
            graph: Neo4j service instance. May be None if graph is not configured.
        """
        self._graph = graph

    @property
    def graph(self) -> Neo4jService | None:
        """Get Neo4j service (may be None if not configured)."""
        return self._graph

    async def ensure_connected(self) -> bool:
        """Ensure graph service is connected.

        Attempts to connect if not already connected.

        Returns:
            True if graph is connected, False otherwise.
        """
        if self._graph is None:
            return False

        if not self._graph.is_connected:
            try:
                await self._graph.connect()
            except Exception as e:
                logger.warning("Failed to connect to Neo4j", error=str(e))
                return False

        return self._graph.is_connected

    async def lookup_person_node(
        self,
        user_id: str,
        person_name: str,
    ) -> dict[str, Any] | None:
        """Look up existing Person node in Neo4j by name.

        Args:
            user_id: Owner user ID.
            person_name: Name of person to look up.

        Returns:
            Person node data if found, None otherwise.
        """
        if not await self.ensure_connected():
            logger.warning("Neo4j not connected, skipping person lookup")
            return None

        # Search for person by canonical_name (case-insensitive)
        query = """
        MATCH (p:Entity {entity_type: 'person', user_id: $user_id})
        WHERE toLower(p.canonical_name) = toLower($name)
        RETURN p {.*} as person
        LIMIT 1
        """

        try:
            results = await self._graph.query(
                query,
                {"user_id": user_id, "name": person_name},
            )
            if results:
                return results[0].get("person")
            return None
        except Exception as e:
            logger.error("Failed to lookup person node", error=str(e))
            return None

    async def create_knows_edge(
        self,
        user_id: str,
        user_entity_id: str,
        person_entity_id: str,
        relationship: dict[str, Any],
    ) -> bool:
        """Create KNOWS edge between user and person in Neo4j.

        Args:
            user_id: Owner user ID for filtering.
            user_entity_id: User's Entity node ID.
            person_entity_id: Person's Entity node ID.
            relationship: Relationship data with properties.

        Returns:
            True if edge created, False otherwise.
        """
        if not await self.ensure_connected():
            logger.warning("Neo4j not connected, skipping edge creation")
            return False

        try:
            await self._graph.create_relationship(
                from_id=user_entity_id,
                from_type="Entity",
                to_id=person_entity_id,
                to_type="Entity",
                relationship_type="KNOWS",
                properties={
                    "relationship_type": relationship["relationship_type"],
                    "relationship_subtype": relationship.get("relationship_subtype"),
                    "trust_level": relationship["trust_level"],
                    "emotional_valence": relationship["emotional_valence"],
                    "how_met": relationship.get("how_met"),
                    "confidence": relationship["confidence"],
                    "updated_at": datetime.utcnow().isoformat(),
                },
            )
            logger.debug("Created KNOWS edge", from_id=user_entity_id, to_id=person_entity_id)
            return True

        except Exception as e:
            logger.error("Failed to create KNOWS edge", error=str(e))
            return False

    async def get_known_people(
        self,
        user_id: str,
    ) -> list[dict[str, Any]]:
        """Get all known people from user's knowledge graph.

        Args:
            user_id: Owner user ID.

        Returns:
            List of person entities with id and name.
        """
        if not await self.ensure_connected():
            logger.warning("Neo4j not connected, returning empty known people list")
            return []

        query = """
        MATCH (p:Entity {entity_type: 'person', user_id: $user_id})
        RETURN p.id as id, p.canonical_name as name
        ORDER BY p.canonical_name
        """

        try:
            results = await self._graph.query(query, {"user_id": user_id})
            return [{"id": r["id"], "name": r["name"]} for r in results]
        except Exception as e:
            logger.error("Failed to get known people", error=str(e))
            return []

    async def get_user_entity_id(self, user_id: str) -> str | None:
        """Get the user's Entity node ID (representing 'self').

        Args:
            user_id: Owner user ID.

        Returns:
            User's Entity node ID if exists, None otherwise.
        """
        if not await self.ensure_connected():
            return None

        query = """
        MATCH (u:Entity {entity_type: 'self', user_id: $user_id})
        RETURN u.id as id
        LIMIT 1
        """

        try:
            results = await self._graph.query(query, {"user_id": user_id})
            if results:
                return results[0].get("id")
            return None
        except Exception as e:
            logger.error("Failed to get user entity", error=str(e))
            return None
