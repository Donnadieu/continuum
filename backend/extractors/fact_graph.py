"""Graph operations for fact/knowledge extraction.

Contains Neo4j graph operations for knowledge reinforcement
and indexing. Split from fact.py to separate concerns.
"""

import structlog
from typing import Any, Optional

from backend.graph.service import Neo4jService
from backend.memory.schemas.semantic import SemanticKnowledgeRecord

logger = structlog.get_logger(__name__)


class FactGraphOperations:
    """Neo4j graph operations for knowledge facts.

    Handles:
    - Checking for similar existing knowledge
    - Reinforcing existing knowledge
    - Indexing new knowledge in the graph
    """

    def __init__(self, graph_service: Optional[Neo4jService] = None):
        """Initialize the graph operations.

        Args:
            graph_service: Neo4j service for graph operations. Optional.
        """
        self._graph = graph_service

    @property
    def graph(self) -> Optional[Neo4jService]:
        """Get the graph service (may be None)."""
        return self._graph

    @graph.setter
    def graph(self, value: Optional[Neo4jService]) -> None:
        """Set the graph service."""
        self._graph = value

    @property
    def is_available(self) -> bool:
        """Check if graph service is available and connected."""
        return self._graph is not None and self._graph.is_connected

    async def check_and_reinforce_knowledge(
        self,
        knowledge: SemanticKnowledgeRecord,
        user_id: str,
    ) -> bool:
        """Check for similar existing knowledge in Neo4j and reinforce if found.

        Args:
            knowledge: New knowledge record to check.
            user_id: Owner user ID.

        Returns:
            True if existing knowledge was reinforced, False otherwise.
        """
        if not self._graph or not knowledge.embedding:
            return False

        try:
            # Search for similar knowledge using vector similarity
            similar = await self._graph.semantic_search(
                embedding=knowledge.embedding,
                user_id=user_id,
                node_type="SemanticKnowledge",
                limit=3,
                score_threshold=0.85,  # High threshold for near-duplicates
                index_name="semantic_knowledge_embeddings",
            )

            for result in similar:
                # Check if domain and topic match
                if (
                    result.get("domain") == knowledge.domain
                    and result.get("topic") == knowledge.topic
                ):
                    # Reinforce existing knowledge
                    record_id = result.get("id")
                    if record_id:
                        # Increment access count and boost confidence
                        current_count = result.get("access_count", 0)
                        current_confidence = result.get("confidence", 0.5)

                        new_count = current_count + 1
                        # Boost confidence slightly with each reinforcement (max 0.99)
                        new_confidence = min(
                            current_confidence + (1 - current_confidence) * 0.1,
                            0.99,
                        )

                        update_query = """
                        MATCH (k:SemanticKnowledge {id: $id, user_id: $user_id})
                        SET k.access_count = $new_count,
                            k.confidence = $new_confidence,
                            k.last_accessed_at = datetime()
                        RETURN k
                        """
                        await self._graph.query(
                            update_query,
                            {
                                "id": record_id,
                                "user_id": user_id,
                                "new_count": new_count,
                                "new_confidence": new_confidence,
                            },
                        )
                        return True

        except Exception as e:
            logger.warning("Failed to check/reinforce knowledge", error=str(e))

        return False

    async def index_knowledge(
        self,
        knowledge: SemanticKnowledgeRecord,
        user_id: str,
    ) -> None:
        """Index new knowledge record in Neo4j graph.

        Args:
            knowledge: Knowledge record to index.
            user_id: Owner user ID.
        """
        if not self._graph:
            return

        try:
            properties = {
                "domain": knowledge.domain,
                "topic": knowledge.topic,
                "fact": knowledge.fact,
                "fact_type": knowledge.fact_type,
                "confidence": knowledge.confidence,
                "source_type": knowledge.source_type,
                "is_verified": knowledge.is_verified,
                "access_count": knowledge.access_count,
                "created_at": knowledge.created_at.isoformat() if knowledge.created_at else None,
            }

            await self._graph.index_record(
                record_id=knowledge.id,
                record_type="SemanticKnowledge",
                user_id=user_id,
                properties=properties,
                embedding=knowledge.embedding,
            )

        except Exception as e:
            logger.warning("Failed to index knowledge in graph", error=str(e))

    async def process_knowledge_with_reinforcement(
        self,
        knowledge: SemanticKnowledgeRecord,
        user_id: str,
    ) -> bool:
        """Process knowledge: reinforce if similar exists, otherwise index as new.

        Args:
            knowledge: Knowledge record to process.
            user_id: Owner user ID.

        Returns:
            True if knowledge was reinforced, False if indexed as new.
        """
        if not self.is_available:
            return False

        # Try to reinforce existing knowledge first
        reinforced = await self.check_and_reinforce_knowledge(knowledge, user_id)
        if reinforced:
            logger.debug("Reinforced existing knowledge", fact_preview=knowledge.fact[:50])
            return True

        # Index as new knowledge
        await self.index_knowledge(knowledge, user_id)
        return False
