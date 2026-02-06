"""Extraction processing tasks for sync pipeline.

Handles extraction of entities from raw artifacts after sync:
- Person extraction
- Relationship extraction
- Event/Episode extraction
"""

import structlog
from typing import Any
from uuid import UUID

from backend.extractors.person import PersonExtractor
from backend.extractors.relationship import RelationshipExtractor
from backend.extractors.event import EventExtractor
from backend.memory.service import get_memory_service
from backend.storage.interface import get_storage_service
from backend.workers.base import task_registry

logger = structlog.get_logger(__name__)


def register_extraction_tasks() -> None:
    """Register extraction-specific task handlers."""

    @task_registry.register("sync.process_extraction")
    async def process_extraction(
        user_id: str,
        source_type: str,
        artifact_id: str,
        raw_data: dict | None = None,
    ) -> dict:
        """Process extraction for a raw artifact.

        Runs person and relationship extraction on raw artifacts using
        MemoryService for unified storage operations. MemoryService handles
        both Storage writes and Neo4j indexing automatically.

        Args:
            user_id: User UUID
            source_type: Type of source data (email, calendar, document, etc.)
            artifact_id: Artifact UUID
            raw_data: Optional raw artifact data. If provided, extraction runs
                on this data directly. If not provided, returns status pending.

        Returns:
            Extraction result with counts for persons and relationships extracted
        """
        logger.info("Processing extraction", source_type=source_type, artifact_id=artifact_id)

        result: dict[str, Any] = {
            "status": "completed",
            "artifact_id": artifact_id,
            "source_type": source_type,
            "persons_extracted": 0,
            "relationships_extracted": 0,
            "episodes_extracted": 0,
            "errors": [],
            "neo4j_skipped": False,
            "neo4j_reason": None,
        }

        # If no raw_data provided, return pending status
        if not raw_data:
            result["status"] = "pending"
            logger.info(
                "No raw_data provided for extraction, will be processed later",
                artifact_id=artifact_id,
            )
            return result

        # Initialize services
        storage = get_storage_service()

        # Connect to Neo4j for graph indexing
        graph = None
        neo4j_skip_reason = None
        try:
            from backend.graph.service import Neo4jService

            graph = Neo4jService()
            await graph.connect()
            if not graph.is_connected:
                # Check for specific connection error from Neo4jConnection
                # Access via _connection since Neo4jService wraps Neo4jConnection
                connection_error = getattr(graph._connection, 'connection_error', None)
                if connection_error:
                    neo4j_skip_reason = connection_error
                else:
                    neo4j_skip_reason = "Neo4j connection not established"
                logger.warning(
                    "Neo4j indexing skipped during extraction",
                    artifact_id=artifact_id,
                    reason=neo4j_skip_reason,
                )
                graph = None
        except Exception as e:
            neo4j_skip_reason = f"Neo4j connection failed ({type(e).__name__}): {str(e)}"
            logger.warning(
                "Neo4j indexing skipped during extraction",
                artifact_id=artifact_id,
                reason=neo4j_skip_reason,
                error=str(e),
            )
            graph = None

        # Set neo4j_skipped status in result
        if graph is None:
            result["neo4j_skipped"] = True
            result["neo4j_reason"] = neo4j_skip_reason

        memory_service = get_memory_service(storage=storage, graph=graph)

        # Initialize extractors with MemoryService and graph injection
        person_extractor = PersonExtractor(
            storage=storage,
            graph=graph,
            memory_service=memory_service,
        )
        relationship_extractor = RelationshipExtractor(
            storage=storage,
            graph=graph,
            memory_service=memory_service,
        )
        event_extractor = EventExtractor(
            storage_service=storage,
            graph_service=graph,
        )

        try:
            # Extract persons
            person_results = await person_extractor.extract_and_store(
                user_id=user_id,
                raw_data=raw_data,
                source_id=artifact_id,
            )
            result["persons_extracted"] = len(person_results)
            logger.info(
                "Extracted PersonRecords from artifact to Storage via MemoryService",
                count=len(person_results),
                artifact_id=artifact_id,
            )

            # Extract relationships from the same content
            content = raw_data.get("body") or raw_data.get("content") or ""
            if content:
                rel_result = await relationship_extractor.process_for_user(
                    user_id=user_id,
                    content=content,
                    source_type=source_type,
                    source_integration=raw_data.get("source_integration", source_type),
                    source_artifact_id=artifact_id,
                )
                result["relationships_extracted"] = rel_result.get("created_count", 0)
                rel_errors = rel_result.get("errors", [])
                if rel_errors:
                    result["errors"].extend(rel_errors)
                logger.info(
                    "Extracted RelationshipRecords from artifact to Storage via MemoryService",
                    count=result["relationships_extracted"],
                    artifact_id=artifact_id,
                )

            # Extract episodes/events from calendar data
            # source_type can be "calendar" or "google_calendar"
            if source_type in ("calendar", "google_calendar"):
                episodes = await event_extractor.extract_from_raw(
                    raw_data=raw_data,
                    source_type="calendar",
                    user_id=user_id,
                )
                # Save episodes via MemoryService and index in Neo4j
                for episode in episodes:
                    try:
                        await memory_service.save_episode(UUID(user_id), episode)
                        # Create participant edges in graph if available
                        if graph and graph.is_connected:
                            await event_extractor.create_participant_edges(
                                episode=episode,
                                person_ids={},  # Person IDs would come from person extraction
                            )
                    except Exception as e:
                        logger.error(
                            "Failed to save episode",
                            episode_id=episode.id,
                            error=str(e),
                        )
                        result["errors"].append(f"Episode save failed: {str(e)}")

                result["episodes_extracted"] = len(episodes)
                logger.info(
                    "Extracted EpisodeRecords from calendar to Storage via MemoryService",
                    count=len(episodes),
                    artifact_id=artifact_id,
                )

            logger.info(
                "Extraction complete",
                source_type=source_type,
                artifact_id=artifact_id,
                persons=result["persons_extracted"],
                relationships=result["relationships_extracted"],
                episodes=result["episodes_extracted"],
            )

        except Exception as e:
            result["status"] = "failed"
            result["errors"].append(str(e))
            logger.error("Extraction failed", artifact_id=artifact_id, error=str(e))

        finally:
            # Close Neo4j connection
            if graph:
                await graph.close()

        return result

    logger.debug("Extraction tasks registered")
