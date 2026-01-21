"""Answer application for confidence scoring.

Applies user answers from prompts to the Neo4j graph.
"""

import structlog
from typing import Optional
from uuid import UUID

from backend.graph.service import Neo4jService

logger = structlog.get_logger(__name__)


class AnswerApplicator:
    """Applies user answers to the Neo4j graph."""

    def __init__(
        self,
        neo4j_service: Optional[Neo4jService] = None,
    ):
        """Initialize the answer applicator.

        Args:
            neo4j_service: Optional Neo4j service for graph updates
        """
        self.neo4j = neo4j_service

    async def apply_answer_to_graph(
        self,
        user_id: UUID,
        entity_id: str,
        prompt_type: str,
        answer: str,
        custom_input: Optional[str] = None,
    ) -> bool:
        """Apply a user's answer to the Neo4j graph.

        Args:
            user_id: User's UUID
            entity_id: Entity URN
            prompt_type: Type of prompt answered
            answer: User's answer value
            custom_input: Optional custom input

        Returns:
            True if update was successful
        """
        if not self.neo4j or not self.neo4j.is_connected:
            logger.warning("Neo4j not connected, skipping graph update")
            return False

        try:
            if prompt_type == "confirmation":
                await self._apply_confirmation(user_id, entity_id, answer)
            elif prompt_type == "relationship":
                await self._apply_relationship(user_id, entity_id, answer, custom_input)
            elif prompt_type == "significance":
                await self._apply_significance(user_id, entity_id, answer)
            elif prompt_type == "disambiguation":
                await self._apply_disambiguation(user_id, entity_id, answer)
            elif prompt_type == "preference":
                await self._apply_preference(user_id, entity_id, answer)

            return True

        except Exception as e:
            logger.error("Failed to apply answer to graph", error=str(e))
            return False

    async def _apply_confirmation(
        self,
        user_id: UUID,
        entity_id: str,
        answer: str,
    ) -> None:
        """Apply confirmation answer to entity."""
        if answer == "correct":
            # Mark as verified with confidence 1.0
            query = """
            MATCH (e:Entity {id: $entity_id, user_id: $user_id})
            SET e.confidence = 1.0,
                e.is_verified = true,
                e.verified_at = datetime()
            """
            await self.neo4j.query(
                query,
                {"entity_id": entity_id, "user_id": str(user_id)},
            )
        elif answer == "incorrect":
            # Mark as rejected - could delete or flag for review
            query = """
            MATCH (e:Entity {id: $entity_id, user_id: $user_id})
            SET e.is_verified = false,
                e.confidence = 0.0,
                e.rejected_at = datetime()
            """
            await self.neo4j.query(
                query,
                {"entity_id": entity_id, "user_id": str(user_id)},
            )
        elif answer == "partially":
            # Needs more information
            query = """
            MATCH (e:Entity {id: $entity_id, user_id: $user_id})
            SET e.confidence = 0.5,
                e.needs_review = true
            """
            await self.neo4j.query(
                query,
                {"entity_id": entity_id, "user_id": str(user_id)},
            )

    async def _apply_relationship(
        self,
        user_id: UUID,
        entity_id: str,
        answer: str,
        custom_input: Optional[str],
    ) -> None:
        """Apply relationship type answer."""
        relationship_type = custom_input if answer == "other" else answer

        # Update relationship type on edges from user's self node
        query = """
        MATCH (from:Entity {user_id: $user_id})-[r:RELATES_TO]->(to:Entity {id: $entity_id})
        SET r.relationship_type = $rel_type,
            r.confidence = 1.0,
            r.is_verified = true,
            r.verified_at = datetime()
        """
        await self.neo4j.query(
            query,
            {
                "entity_id": entity_id,
                "user_id": str(user_id),
                "rel_type": relationship_type,
            },
        )

    async def _apply_significance(
        self,
        user_id: UUID,
        entity_id: str,
        answer: str,
    ) -> None:
        """Apply significance rating to episode."""
        # Map answer to score
        score_map = {
            "major": 1.0,
            "significant": 0.8,
            "moderate": 0.6,
            "minor": 0.3,
            "trivial": 0.1,
        }
        score = score_map.get(answer, 0.5)

        query = """
        MATCH (ep:Episode {id: $entity_id, user_id: $user_id})
        SET ep.significance = $significance,
            ep.significance_score = $score,
            ep.is_verified = true,
            ep.verified_at = datetime()
        """
        await self.neo4j.query(
            query,
            {
                "entity_id": entity_id,
                "user_id": str(user_id),
                "significance": answer,
                "score": score,
            },
        )

    async def _apply_disambiguation(
        self,
        user_id: UUID,
        entity_id: str,
        answer: str,
    ) -> None:
        """Apply disambiguation decision.

        Note: Actual merge is deferred to a separate process.
        This just records the user's decision.
        """
        if answer == "same":
            # Mark for merge
            query = """
            MATCH (e:Entity {id: $entity_id, user_id: $user_id})
            SET e.merge_pending = true,
                e.merge_approved_at = datetime()
            """
            await self.neo4j.query(
                query,
                {"entity_id": entity_id, "user_id": str(user_id)},
            )
        elif answer == "different":
            # Mark as distinct
            query = """
            MATCH (e:Entity {id: $entity_id, user_id: $user_id})
            SET e.is_distinct = true,
                e.distinctness_verified_at = datetime()
            """
            await self.neo4j.query(
                query,
                {"entity_id": entity_id, "user_id": str(user_id)},
            )

    async def _apply_preference(
        self,
        user_id: UUID,
        entity_id: str,
        answer: str,
    ) -> None:
        """Apply preference rating."""
        # Map answer to numeric value
        preference_map = {
            "strong_like": 1.0,
            "like": 0.7,
            "neutral": 0.5,
            "dislike": 0.3,
            "strong_dislike": 0.0,
        }
        value = preference_map.get(answer, 0.5)

        query = """
        MATCH (e:Entity {id: $entity_id, user_id: $user_id})
        SET e.preference = $preference,
            e.preference_value = $value,
            e.is_verified = true
        """
        await self.neo4j.query(
            query,
            {
                "entity_id": entity_id,
                "user_id": str(user_id),
                "preference": answer,
                "value": value,
            },
        )
