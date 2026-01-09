"""Confidence scoring service for progressive capture.

Identifies low-confidence entities in Neo4j and generates
appropriate prompts for user verification.
"""

import logging
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.graph.service import Neo4jService
from backend.services.prompt_queue import PromptQueueService
from backend.storage.interface import StorageService

logger = logging.getLogger(__name__)


# Default confidence thresholds
DEFAULT_CONFIDENCE_THRESHOLD = 0.7
RELATIONSHIP_CONFIDENCE_THRESHOLD = 0.5
EPISODE_SIGNIFICANCE_THRESHOLD = 0.5


class ConfidenceScoringService:
    """Service for identifying low-confidence entities and generating prompts."""

    def __init__(
        self,
        session: AsyncSession,
        neo4j_service: Optional[Neo4jService] = None,
        storage_service: Optional[StorageService] = None,
    ):
        """Initialize the confidence scoring service.

        Args:
            session: Async SQLAlchemy session
            neo4j_service: Optional Neo4j service for graph queries
            storage_service: Optional storage service for canonical records
        """
        self.session = session
        self.neo4j = neo4j_service
        self.storage = storage_service
        self.prompt_queue = PromptQueueService(session)

    async def get_low_confidence_entities(
        self,
        user_id: UUID,
        threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        limit: int = 50,
    ) -> List[Dict]:
        """Query Neo4j for entities with confidence below threshold.

        Args:
            user_id: User's UUID
            threshold: Confidence threshold (default 0.7)
            limit: Maximum entities to return

        Returns:
            List of entity dictionaries with confidence scores
        """
        if not self.neo4j or not self.neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty results")
            return []

        query = """
        MATCH (e:Entity {user_id: $user_id})
        WHERE e.confidence < $threshold
           OR e.confidence IS NULL
        RETURN e.id as id,
               e.canonical_name as name,
               e.entity_type as type,
               e.confidence as confidence,
               e.is_verified as is_verified
        ORDER BY COALESCE(e.confidence, 0) ASC
        LIMIT $limit
        """

        results = await self.neo4j.query(
            query,
            {
                "user_id": str(user_id),
                "threshold": threshold,
                "limit": limit,
            },
        )

        return results

    async def get_untyped_relationships(
        self,
        user_id: UUID,
        limit: int = 50,
    ) -> List[Dict]:
        """Find relationships without proper type classification.

        Args:
            user_id: User's UUID
            limit: Maximum relationships to return

        Returns:
            List of relationship dictionaries
        """
        if not self.neo4j or not self.neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty results")
            return []

        query = """
        MATCH (from:Entity {user_id: $user_id})-[r:RELATES_TO]->(to:Entity)
        WHERE r.relationship_type IS NULL
           OR r.relationship_type = 'unknown'
           OR r.relationship_type = ''
           OR r.confidence < $threshold
        RETURN from.id as from_id,
               from.canonical_name as from_name,
               to.id as to_id,
               to.canonical_name as to_name,
               r.relationship_type as relationship_type,
               r.confidence as confidence
        LIMIT $limit
        """

        results = await self.neo4j.query(
            query,
            {
                "user_id": str(user_id),
                "threshold": RELATIONSHIP_CONFIDENCE_THRESHOLD,
                "limit": limit,
            },
        )

        return results

    async def get_episodes_needing_significance(
        self,
        user_id: UUID,
        limit: int = 50,
    ) -> List[Dict]:
        """Find episodes with default/unknown significance.

        Args:
            user_id: User's UUID
            limit: Maximum episodes to return

        Returns:
            List of episode dictionaries
        """
        if not self.neo4j or not self.neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty results")
            return []

        query = """
        MATCH (ep:Episode {user_id: $user_id})
        WHERE ep.significance IS NULL
           OR ep.significance = 'unknown'
           OR ep.significance_score = $default_score
        RETURN ep.id as id,
               ep.summary as summary,
               ep.timestamp as timestamp,
               ep.significance as significance,
               ep.significance_score as significance_score
        ORDER BY ep.timestamp DESC
        LIMIT $limit
        """

        results = await self.neo4j.query(
            query,
            {
                "user_id": str(user_id),
                "default_score": EPISODE_SIGNIFICANCE_THRESHOLD,
                "limit": limit,
            },
        )

        return results

    async def find_potential_duplicates(
        self,
        user_id: UUID,
        similarity_threshold: float = 0.85,
        limit: int = 20,
    ) -> List[Tuple[Dict, Dict]]:
        """Find potential duplicate entities by name similarity.

        Args:
            user_id: User's UUID
            similarity_threshold: Name similarity threshold (0-1)
            limit: Maximum pairs to return

        Returns:
            List of (entity1, entity2) tuples that may be duplicates
        """
        if not self.neo4j or not self.neo4j.is_connected:
            logger.warning("Neo4j not connected, returning empty results")
            return []

        # Using Levenshtein similarity for name matching
        query = """
        MATCH (e1:Entity {user_id: $user_id})
        MATCH (e2:Entity {user_id: $user_id})
        WHERE e1.id < e2.id
          AND e1.entity_type = e2.entity_type
          AND apoc.text.sorensenDiceSimilarity(
                toLower(e1.canonical_name),
                toLower(e2.canonical_name)
              ) >= $threshold
        RETURN e1.id as id1,
               e1.canonical_name as name1,
               e2.id as id2,
               e2.canonical_name as name2,
               e1.entity_type as entity_type
        LIMIT $limit
        """

        try:
            results = await self.neo4j.query(
                query,
                {
                    "user_id": str(user_id),
                    "threshold": similarity_threshold,
                    "limit": limit,
                },
            )

            pairs = []
            for r in results:
                pairs.append((
                    {"id": r["id1"], "name": r["name1"], "type": r["entity_type"]},
                    {"id": r["id2"], "name": r["name2"], "type": r["entity_type"]},
                ))
            return pairs

        except Exception as e:
            # APOC might not be installed - fall back to simpler matching
            logger.warning(f"Duplicate detection query failed: {e}")
            return []

    async def generate_prompts_for_user(
        self,
        user_id: UUID,
        max_prompts: int = 20,
    ) -> int:
        """Generate prompts for all low-confidence areas.

        Args:
            user_id: User's UUID
            max_prompts: Maximum total prompts to generate

        Returns:
            Number of prompts generated
        """
        prompts_created = 0

        # 1. Generate prompts for low-confidence entities
        if prompts_created < max_prompts:
            entities = await self.get_low_confidence_entities(
                user_id,
                limit=max_prompts - prompts_created,
            )

            for entity in entities:
                if prompts_created >= max_prompts:
                    break

                # Check if prompt already exists
                if await self.prompt_queue.has_existing_prompt(
                    user_id, entity["id"], "confirmation"
                ):
                    continue

                # Calculate priority based on confidence
                confidence = entity.get("confidence") or 0
                priority = int((1 - confidence) * 10)  # Lower confidence = higher priority

                await self.prompt_queue.create_prompt(
                    user_id=user_id,
                    prompt_type="confirmation",
                    question=f"Do you know someone named {entity['name']}?",
                    entity_id=entity["id"],
                    entity_type=entity.get("type", "person"),
                    entity_name=entity["name"],
                    context=f"Found in your data with {int(confidence * 100)}% confidence",
                    priority=priority,
                )
                prompts_created += 1

        # 2. Generate prompts for untyped relationships
        if prompts_created < max_prompts:
            relationships = await self.get_untyped_relationships(
                user_id,
                limit=max_prompts - prompts_created,
            )

            for rel in relationships:
                if prompts_created >= max_prompts:
                    break

                entity_id = rel["to_id"]
                entity_name = rel["to_name"]

                # Check if prompt already exists
                if await self.prompt_queue.has_existing_prompt(
                    user_id, entity_id, "relationship"
                ):
                    continue

                await self.prompt_queue.create_prompt_from_template(
                    user_id=user_id,
                    prompt_type="relationship",
                    entity_id=entity_id,
                    entity_type="person",
                    entity_name=entity_name,
                    context=f"You've interacted with {entity_name} but we don't know the relationship",
                    priority=5,  # Medium priority
                )
                prompts_created += 1

        # 3. Generate prompts for episode significance
        if prompts_created < max_prompts:
            episodes = await self.get_episodes_needing_significance(
                user_id,
                limit=max_prompts - prompts_created,
            )

            for episode in episodes:
                if prompts_created >= max_prompts:
                    break

                entity_id = episode["id"]
                summary = episode.get("summary", "An event")

                # Check if prompt already exists
                if await self.prompt_queue.has_existing_prompt(
                    user_id, entity_id, "significance"
                ):
                    continue

                await self.prompt_queue.create_prompt_from_template(
                    user_id=user_id,
                    prompt_type="significance",
                    entity_id=entity_id,
                    entity_type="episode",
                    entity_name=summary[:100],  # Truncate for display
                    context=f"Event from {episode.get('timestamp', 'unknown date')}",
                    priority=3,  # Lower priority
                )
                prompts_created += 1

        # 4. Generate prompts for potential duplicates
        if prompts_created < max_prompts:
            duplicates = await self.find_potential_duplicates(
                user_id,
                limit=max_prompts - prompts_created,
            )

            for entity1, entity2 in duplicates:
                if prompts_created >= max_prompts:
                    break

                # Use entity1's ID as the primary reference
                entity_id = entity1["id"]

                # Check if prompt already exists
                if await self.prompt_queue.has_existing_prompt(
                    user_id, entity_id, "disambiguation"
                ):
                    continue

                await self.prompt_queue.create_prompt(
                    user_id=user_id,
                    prompt_type="disambiguation",
                    question=f"Are '{entity1['name']}' and '{entity2['name']}' the same person?",
                    entity_id=entity_id,
                    entity_type=entity1.get("type", "person"),
                    entity_name=f"{entity1['name']} / {entity2['name']}",
                    context=f"These names look similar - let us know if they should be merged",
                    options=[
                        {"value": "same", "label": "Yes, same person - merge them"},
                        {"value": "different", "label": "No, different people"},
                        {"value": "unsure", "label": "I'm not sure"},
                    ],
                    priority=7,  # Higher priority for duplicates
                )
                prompts_created += 1

        logger.info(f"Generated {prompts_created} prompts for user {user_id}")
        return prompts_created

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
            logger.error(f"Failed to apply answer to graph: {e}")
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
