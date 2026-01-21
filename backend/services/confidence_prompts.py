"""Prompt generation for confidence scoring.

Identifies low-confidence entities in Neo4j and generates
appropriate prompts for user verification.
"""

import structlog
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.graph.service import Neo4jService
from backend.services.prompt_queue import PromptQueueService

logger = structlog.get_logger(__name__)

# Default confidence thresholds
DEFAULT_CONFIDENCE_THRESHOLD = 0.7
RELATIONSHIP_CONFIDENCE_THRESHOLD = 0.5
EPISODE_SIGNIFICANCE_THRESHOLD = 0.5


class PromptGenerator:
    """Generates prompts for low-confidence entities."""

    def __init__(
        self,
        session: AsyncSession,
        neo4j_service: Optional[Neo4jService] = None,
    ):
        """Initialize the prompt generator.

        Args:
            session: Async SQLAlchemy session
            neo4j_service: Optional Neo4j service for graph queries
        """
        self.session = session
        self.neo4j = neo4j_service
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
            logger.warning("Duplicate detection query failed", error=str(e))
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
                    context="These names look similar - let us know if they should be merged",
                    options=[
                        {"value": "same", "label": "Yes, same person - merge them"},
                        {"value": "different", "label": "No, different people"},
                        {"value": "unsure", "label": "I'm not sure"},
                    ],
                    priority=7,  # Higher priority for duplicates
                )
                prompts_created += 1

        logger.info("Generated prompts for user", prompts_created=prompts_created, user_id=str(user_id))
        return prompts_created
