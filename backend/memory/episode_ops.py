"""Episode operations for MemoryService.

Contains all episode-related CRUD operations and Neo4j indexing logic.
"""

import structlog
from typing import TYPE_CHECKING
from uuid import UUID

from backend.memory.schemas.episode import EpisodeRecord

if TYPE_CHECKING:
    from backend.graph.service import Neo4jService
    from backend.storage.interface import StorageService

logger = structlog.get_logger(__name__)

# Memory type constant for storage paths
MEMORY_TYPE_EPISODE = "episode"


class EpisodeOperations:
    """Operations for episode records.

    Handles episode CRUD operations with storage and optional Neo4j indexing.
    """

    def __init__(
        self,
        storage: "StorageService",
        graph: "Neo4jService | None" = None,
    ):
        """Initialize EpisodeOperations.

        Args:
            storage: Storage service for canonical JSON files
            graph: Optional Neo4j service for graph operations
        """
        self.storage = storage
        self.graph = graph

    @property
    def graph_available(self) -> bool:
        """Check if Neo4j graph is available."""
        return self.graph is not None and self.graph.is_connected

    async def save_episode(
        self,
        user_id: UUID,
        episode: EpisodeRecord,
        extract_memory_id: "callable",
    ) -> str:
        """Save an episode record to Storage and index in Neo4j.

        Args:
            user_id: Owner user ID
            episode: EpisodeRecord to save
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            URN of the saved episode record
        """
        memory_id = extract_memory_id(episode.id)

        await self.storage.write_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
            memory_id=memory_id,
            data=episode,
        )

        logger.info("Saved episode", episode_id=episode.id)

        if self.graph_available:
            await self._index_episode_in_graph(user_id, episode)

        return episode.id

    async def get_episode(
        self,
        user_id: UUID,
        episode_id: str,
        extract_memory_id: "callable",
    ) -> EpisodeRecord | None:
        """Get an episode record from Storage.

        Args:
            user_id: Owner user ID
            episode_id: URN or UUID of the episode
            extract_memory_id: Function to extract UUID from URN or string

        Returns:
            EpisodeRecord or None if not found
        """
        memory_id = extract_memory_id(episode_id)

        return await self.storage.read_memory(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
            memory_id=memory_id,
            model_class=EpisodeRecord,
        )

    async def list_episodes(
        self,
        user_id: UUID,
    ) -> list[EpisodeRecord]:
        """List all episode records for a user.

        Uses batch read to efficiently retrieve all records in fewer
        storage operations, avoiding N+1 query performance issues.

        Args:
            user_id: Owner user ID

        Returns:
            List of EpisodeRecord objects
        """
        memory_ids = await self.storage.list_memories(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
        )

        if not memory_ids:
            return []

        return await self.storage.read_memories_batch(
            user_id=user_id,
            memory_type=MEMORY_TYPE_EPISODE,
            memory_ids=memory_ids,
            model_class=EpisodeRecord,
        )

    async def _index_episode_in_graph(
        self,
        user_id: UUID,
        episode: EpisodeRecord,
    ) -> None:
        """Index an episode record in Neo4j."""
        if not self.graph:
            return

        properties = {
            "summary": episode.summary,
            "event_type": episode.event_type.value if episode.event_type else None,
            "occurred_at": episode.occurred_at.isoformat() if episode.occurred_at else None,
            "significance": episode.significance.value if episode.significance else None,
            "significance_score": episode.significance_score,
        }

        await self.graph.index_record(
            record_id=episode.id,
            record_type="EpisodeRecord",
            user_id=str(user_id),
            properties=properties,
        )

        # Create relationships to participants
        for participant_ref in episode.participants:
            await self.graph.create_relationship(
                from_id=participant_ref.id,
                from_type="PersonRecord",
                to_id=episode.id,
                to_type="EpisodeRecord",
                relationship_type="PARTICIPATED_IN",
                properties={"role": participant_ref.role} if participant_ref.role else None,
            )

    async def index_episode(
        self,
        user_id: UUID,
        episode: EpisodeRecord,
    ) -> None:
        """Public method to index an episode in Neo4j.

        Used during index rebuilding.
        """
        await self._index_episode_in_graph(user_id, episode)
