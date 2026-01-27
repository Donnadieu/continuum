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
        """Apply relationship type answer.

        Creates or updates a relationship between the user and a person entity.
        The entity can be matched by ID (URN) or by name extracted from the URN.
        """
        # Prefer custom_input (e.g., "wife") over category (e.g., "family") when available
        relationship_type = custom_input if custom_input else answer
        user_id_str = str(user_id)

        # Extract person name from URN if entity_id is a URN
        # Format: urn:continuum:person:{user_id}:{person-name-slug}
        person_name = None
        if entity_id and entity_id.startswith("urn:continuum:person:"):
            parts = entity_id.split(":")
            if len(parts) >= 5:
                # Get the slug and convert back to name
                person_name = parts[-1].replace("-", " ").title()

        # First try to update existing RelationshipRecord by person ID
        update_query = """
        MATCH (rel:RelationshipRecord {user_id: $user_id})-[:RELATES_TO]->(person:PersonRecord)
        WHERE person.id = $entity_id
        SET rel.relationship_type = $rel_type,
            rel.relationship_subtype = $rel_subtype,
            rel.confidence = 1.0,
            rel.is_verified = true,
            rel.user_provided = true
        RETURN count(rel) as updated
        """
        result = await self.neo4j.query(
            update_query,
            {
                "entity_id": entity_id,
                "user_id": user_id_str,
                "rel_type": relationship_type,
                "rel_subtype": answer,  # Category (family, friend, etc.)
            },
        )

        # Check if any relationships were updated
        updated_count = result[0].get("updated", 0) if result else 0

        logger.info(
            "Relationship update result",
            updated_count=updated_count,
            person_name=person_name,
            entity_id=entity_id,
            relationship_type=relationship_type,
            relationship_subtype=answer,
        )

        if updated_count == 0 and person_name:
            # No existing relationship found - try to find PersonRecord by name
            find_query = """
            MATCH (person:PersonRecord {user_id: $user_id})
            WHERE toLower(person.canonical_name) = toLower($person_name)
               OR toLower(person.name) = toLower($person_name)
            RETURN person.id as entity_id
            LIMIT 1
            """
            find_result = await self.neo4j.query(
                find_query,
                {"user_id": user_id_str, "person_name": person_name},
            )

            logger.info(
                "Find entity by name result",
                person_name=person_name,
                find_result=find_result,
            )

            if find_result:
                found_person_id = find_result[0].get("entity_id")
                logger.info("Found PersonRecord", person_id=found_person_id)
            else:
                # PersonRecord doesn't exist in Neo4j - create it
                found_person_id = f"urn:continuum:person:{user_id_str}:{person_name.lower().replace(' ', '-')}"
                logger.info("PersonRecord not found, will create", person_id=found_person_id)

            if found_person_id:
                # Use the correct architecture:
                # 1. PersonRecord node for the person
                # 2. RelationshipRecord node for the relationship
                # 3. Edge: (RelationshipRecord)-[:RELATES_TO]->(PersonRecord)
                relationship_id = f"urn:continuum:relationship:{user_id_str}:{person_name.lower().replace(' ', '-')}"

                merge_query = """
                // Ensure PersonRecord exists
                MERGE (person:PersonRecord {id: $person_id})
                ON CREATE SET person.user_id = $user_id,
                              person.canonical_name = $person_name,
                              person.name = $person_name,
                              person.user_provided = true,
                              person.confidence = 1.0,
                              person.is_verified = true

                // Create or update RelationshipRecord
                MERGE (rel:RelationshipRecord {id: $relationship_id})
                ON CREATE SET rel.user_id = $user_id,
                              rel.relationship_type = $rel_type,
                              rel.relationship_subtype = $rel_subtype,
                              rel.confidence = 1.0,
                              rel.is_verified = true,
                              rel.user_provided = true
                ON MATCH SET rel.relationship_type = $rel_type,
                             rel.relationship_subtype = $rel_subtype,
                             rel.confidence = 1.0,
                             rel.is_verified = true,
                             rel.user_provided = true

                // Create edge from RelationshipRecord to PersonRecord
                MERGE (rel)-[:RELATES_TO]->(person)
                """
                await self.neo4j.query(
                    merge_query,
                    {
                        "person_id": found_person_id,
                        "relationship_id": relationship_id,
                        "user_id": user_id_str,
                        "rel_type": relationship_type,
                        "rel_subtype": answer,  # Category (family, friend, etc.)
                        "person_name": person_name,
                    },
                )
                logger.info(
                    "Created user-provided relationship",
                    user_id=user_id_str,
                    person_name=person_name,
                    relationship_type=relationship_type,
                    relationship_subtype=answer,
                    person_id=found_person_id,
                    relationship_id=relationship_id,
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
