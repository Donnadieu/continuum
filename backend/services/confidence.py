"""Confidence scoring service for progressive capture.

This module serves as a facade for confidence scoring operations,
delegating to specialized modules for prompt generation and answer application.
"""

import structlog
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.graph.service import Neo4jService
from backend.services.confidence_apply import AnswerApplicator
from backend.services.confidence_prompts import (
    DEFAULT_CONFIDENCE_THRESHOLD,
    EPISODE_SIGNIFICANCE_THRESHOLD,
    RELATIONSHIP_CONFIDENCE_THRESHOLD,
    PromptGenerator,
)
from backend.storage.interface import StorageService

logger = structlog.get_logger(__name__)

# Re-export thresholds for backward compatibility
__all__ = [
    "ConfidenceScoringService",
    "DEFAULT_CONFIDENCE_THRESHOLD",
    "RELATIONSHIP_CONFIDENCE_THRESHOLD",
    "EPISODE_SIGNIFICANCE_THRESHOLD",
]


class ConfidenceScoringService:
    """Service for identifying low-confidence entities and generating prompts.

    This class serves as a facade, delegating to:
    - PromptGenerator: For finding low-confidence entities and generating prompts
    - AnswerApplicator: For applying user answers to the graph
    """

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

        # Initialize delegates
        self._prompt_generator = PromptGenerator(session, neo4j_service)
        self._answer_applicator = AnswerApplicator(neo4j_service)

        # Expose prompt_queue for backward compatibility
        self.prompt_queue = self._prompt_generator.prompt_queue

    # Delegate prompt generation methods

    async def get_low_confidence_entities(
        self,
        user_id: UUID,
        threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        limit: int = 50,
    ) -> List[Dict]:
        """Query Neo4j for entities with confidence below threshold."""
        return await self._prompt_generator.get_low_confidence_entities(
            user_id, threshold, limit
        )

    async def get_untyped_relationships(
        self,
        user_id: UUID,
        limit: int = 50,
    ) -> List[Dict]:
        """Find relationships without proper type classification."""
        return await self._prompt_generator.get_untyped_relationships(user_id, limit)

    async def get_episodes_needing_significance(
        self,
        user_id: UUID,
        limit: int = 50,
    ) -> List[Dict]:
        """Find episodes with default/unknown significance."""
        return await self._prompt_generator.get_episodes_needing_significance(
            user_id, limit
        )

    async def find_potential_duplicates(
        self,
        user_id: UUID,
        similarity_threshold: float = 0.85,
        limit: int = 20,
    ) -> List[Tuple[Dict, Dict]]:
        """Find potential duplicate entities by name similarity."""
        return await self._prompt_generator.find_potential_duplicates(
            user_id, similarity_threshold, limit
        )

    async def generate_prompts_for_user(
        self,
        user_id: UUID,
        max_prompts: int = 20,
    ) -> int:
        """Generate prompts for all low-confidence areas."""
        return await self._prompt_generator.generate_prompts_for_user(
            user_id, max_prompts
        )

    # Delegate answer application methods

    async def apply_answer_to_graph(
        self,
        user_id: UUID,
        entity_id: str,
        prompt_type: str,
        answer: str,
        custom_input: Optional[str] = None,
    ) -> bool:
        """Apply a user's answer to the Neo4j graph."""
        return await self._answer_applicator.apply_answer_to_graph(
            user_id, entity_id, prompt_type, answer, custom_input
        )
