"""LLM-driven memory extraction from chat messages.

Analyzes user messages to extract facts about:
- Self facts (user's own attributes, preferences)
- Relationships (connections to other people)
- Person facts (information about people the user knows)
- Preferences (user's likes, dislikes, habits)

Extracted memories are stored via MemoryService and indexed in Neo4j
for retrieval in future conversations.
"""

import asyncio
import json
import structlog
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.memory.service import MemoryService, get_memory_service
from backend.memory.schemas.person import PersonRecord
from backend.memory.schemas.relationship import (
    RelationshipRecord,
    RelationshipType,
    RelationshipSubtype,
    TrustLevel,
    EmotionalValence,
)
from backend.memory.schemas.claim import ClaimRecord, VerificationStatus
from backend.memory.schemas.base import create_urn
from backend.services.query_cache import invalidate_cache_for_entity
from backend.graph.service import Neo4jService

logger = structlog.get_logger(__name__)

# Minimum message length for extraction (skip very short messages)
MIN_MESSAGE_WORDS = 3

# Maximum retries for failed extractions
MAX_RETRIES = 3

# Base delay for exponential backoff (seconds)
BASE_RETRY_DELAY = 1.0


class ExtractionType(str, Enum):
    """Types of facts that can be extracted."""
    SELF_FACT = "self_fact"
    RELATIONSHIP = "relationship"
    PERSON_FACT = "person_fact"
    PREFERENCE = "preference"


@dataclass
class ExtractedMemory:
    """A single extracted memory from a chat message."""
    extraction_type: ExtractionType
    content: str
    subject: Optional[str] = None  # Person name for relationships/person_facts
    confidence: float = 0.7
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExtractionResult:
    """Result of memory extraction from a message."""
    message: str
    user_id: str
    memories: List[ExtractedMemory] = field(default_factory=list)
    extracted_at: datetime = field(default_factory=datetime.utcnow)
    error: Optional[str] = None


@dataclass
class RetryableExtraction:
    """An extraction task that can be retried."""
    user_id: str
    message: str
    attempt: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_error: Optional[str] = None


# Memory extraction prompt
EXTRACTION_PROMPT = """Analyze the following chat message from a user and extract any facts worth remembering.

Look for:
1. **Self facts**: Information about the user themselves (where they work, live, their role, age, etc.)
2. **Relationships**: Connections between the user and other people (family, friends, colleagues)
3. **Person facts**: Information about people the user mentions (where they work, their role, etc.)
4. **Preferences**: User's likes, dislikes, habits, or preferences
{conversation_context}
User message: "{message}"

Extract facts as JSON with this structure:
{{
  "memories": [
    {{
      "type": "self_fact" | "relationship" | "person_fact" | "preference",
      "content": "The extracted fact in a clear statement",
      "subject": "Person name (only for relationship/person_fact, null otherwise)",
      "confidence": 0.0-1.0,
      "metadata": {{
        "relationship_type": "family/friend/colleague/etc (only for relationships)",
        "field": "profession/location/etc (only for self_facts)"
      }}
    }}
  ]
}}

Rules:
- Only extract facts that are clearly stated or strongly implied
- Use the exact names mentioned (don't normalize names)
- Set confidence based on how explicit the statement is (1.0 for explicit, lower for implied)
- Return empty memories array if no extractable facts found
- Do NOT extract questions or hypotheticals

Respond with only valid JSON, no other text."""


class MemoryExtractor:
    """Service for extracting memories from chat messages.

    Uses LLM to analyze user messages and extract:
    - Self facts about the user
    - Relationships with other people
    - Facts about people the user knows
    - User preferences

    Extracted memories are persisted via MemoryService and indexed in Neo4j
    for future retrieval.

    Supports async extraction (non-blocking) and retry queue for failed extractions.
    """

    def __init__(
        self,
        llm: Optional[LLMProvider] = None,
        memory_service: Optional[MemoryService] = None,
        graph: Optional[Neo4jService] = None,
    ):
        """Initialize the memory extractor.

        Args:
            llm: LLM provider for extraction (lazy initialized if None)
            memory_service: Memory service for storage (lazy initialized if None)
            graph: Neo4j service for graph operations
        """
        self._llm = llm
        self._memory_service = memory_service
        self._graph = graph
        self._retry_queue: List[RetryableExtraction] = []

    @property
    def llm(self) -> LLMProvider:
        """Lazy-load LLM provider."""
        if self._llm is None:
            self._llm = get_llm_provider()
        return self._llm

    @property
    def memory_service(self) -> MemoryService:
        """Lazy-load memory service."""
        if self._memory_service is None:
            self._memory_service = get_memory_service(graph=self._graph)
        return self._memory_service

    def should_extract(self, message: str) -> bool:
        """Check if a message should be processed for extraction.

        Skips very short messages that are unlikely to contain extractable facts.

        Args:
            message: The user's message

        Returns:
            True if the message should be processed
        """
        words = message.strip().split()
        return len(words) >= MIN_MESSAGE_WORDS

    async def extract(
        self,
        user_id: str,
        message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> ExtractionResult:
        """Extract memories from a chat message.

        Args:
            user_id: The user's ID
            message: The user's message
            conversation_history: Recent conversation for pronoun resolution

        Returns:
            ExtractionResult with extracted memories or error
        """
        result = ExtractionResult(message=message, user_id=user_id)

        # Skip short messages
        if not self.should_extract(message):
            logger.debug(
                "skipping_short_message",
                user_id=user_id,
                word_count=len(message.split()),
            )
            return result

        try:
            # Build conversation context for pronoun resolution
            conversation_context = ""
            if conversation_history:
                recent = conversation_history[-6:]  # Last 3 exchanges
                context_lines = []
                for msg in recent:
                    role = "User" if msg["role"] == "user" else "Assistant"
                    context_lines.append(f"{role}: {msg['content']}")
                conversation_context = (
                    "\nRecent conversation (use for pronoun resolution like 'she', 'he', 'they'):\n"
                    + "\n".join(context_lines)
                    + "\n"
                )

            # Use LLM to extract memories
            prompt = EXTRACTION_PROMPT.format(
                message=message,
                conversation_context=conversation_context,
            )
            response = await self.llm.generate(
                prompt=prompt,
                temperature=0.1,  # Low temperature for consistent extraction
                max_tokens=1000,
            )

            # Parse the JSON response
            memories = self._parse_extraction_response(response)
            result.memories = memories

            logger.info(
                "extraction_complete",
                user_id=user_id,
                memory_count=len(memories),
                types=[m.extraction_type.value for m in memories],
            )

        except json.JSONDecodeError as e:
            result.error = f"JSON parsing error: {str(e)}"
            logger.warning(
                "extraction_parse_error",
                user_id=user_id,
                error=str(e),
            )
        except Exception as e:
            result.error = f"Extraction error: {str(e)}"
            logger.error(
                "extraction_error",
                user_id=user_id,
                error=str(e),
            )

        return result

    def _parse_extraction_response(self, response: str) -> List[ExtractedMemory]:
        """Parse the LLM response into ExtractedMemory objects.

        Args:
            response: The LLM's JSON response

        Returns:
            List of ExtractedMemory objects
        """
        memories = []

        # Try to extract JSON from the response
        # Handle potential markdown code blocks
        response = response.strip()
        if response.startswith("```"):
            # Remove markdown code block
            lines = response.split("\n")
            response = "\n".join(lines[1:-1]) if len(lines) > 2 else response
            response = response.strip()

        data = json.loads(response)

        for item in data.get("memories", []):
            extraction_type = self._parse_extraction_type(item.get("type", ""))
            if extraction_type is None:
                continue

            memory = ExtractedMemory(
                extraction_type=extraction_type,
                content=item.get("content", ""),
                subject=item.get("subject"),
                confidence=float(item.get("confidence", 0.7)),
                metadata=item.get("metadata", {}),
            )
            memories.append(memory)

        return memories

    def _parse_extraction_type(self, type_str: str) -> Optional[ExtractionType]:
        """Parse extraction type string to enum.

        Args:
            type_str: The type string from LLM response

        Returns:
            ExtractionType enum value or None if invalid
        """
        type_map = {
            "self_fact": ExtractionType.SELF_FACT,
            "relationship": ExtractionType.RELATIONSHIP,
            "person_fact": ExtractionType.PERSON_FACT,
            "preference": ExtractionType.PREFERENCE,
        }
        return type_map.get(type_str.lower())

    async def extract_and_store(
        self,
        user_id: str,
        message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> ExtractionResult:
        """Extract memories and store them via MemoryService.

        This is the main entry point for memory extraction. It:
        1. Extracts memories from the message
        2. Creates appropriate records (Person, Relationship, Claim)
        3. Saves records via MemoryService
        4. Invalidates relevant cache entries

        Args:
            user_id: The user's ID
            message: The user's message
            conversation_history: Recent conversation for pronoun resolution

        Returns:
            ExtractionResult with extraction status
        """
        result = await self.extract(user_id, message, conversation_history)

        if result.error:
            return result

        if not result.memories:
            return result

        # Store each extracted memory
        for memory in result.memories:
            try:
                await self._store_memory(user_id, memory)
            except Exception as e:
                logger.error(
                    "memory_storage_error",
                    user_id=user_id,
                    memory_type=memory.extraction_type.value,
                    error=str(e),
                )

        return result

    async def _store_memory(self, user_id: str, memory: ExtractedMemory) -> None:
        """Store an extracted memory.

        Args:
            user_id: The user's ID
            memory: The extracted memory to store
        """
        if memory.extraction_type == ExtractionType.RELATIONSHIP:
            await self._store_relationship(user_id, memory)
        elif memory.extraction_type == ExtractionType.PERSON_FACT:
            await self._store_person_fact(user_id, memory)
        elif memory.extraction_type in (ExtractionType.SELF_FACT, ExtractionType.PREFERENCE):
            await self._store_claim(user_id, memory)

    async def _store_relationship(self, user_id: str, memory: ExtractedMemory) -> None:
        """Store a relationship memory.

        Creates or updates a Person record and creates a Relationship record.

        Args:
            user_id: The user's ID
            memory: The relationship memory
        """
        if not memory.subject:
            logger.warning("relationship_missing_subject", content=memory.content)
            return

        person_name = memory.subject

        # Check if person already exists
        existing_persons = await self.memory_service.query_persons_by_name(
            UUID(user_id), person_name
        )

        if existing_persons:
            person = existing_persons[0]
            person.record_interaction()
        else:
            # Create new person
            person = PersonRecord.create(
                user_id=user_id,
                canonical_name=person_name,
                confidence=memory.confidence,
                source_type="chat",
            )

        # Save person
        await self.memory_service.save_person(UUID(user_id), person)

        # Determine relationship type from metadata
        rel_type_str = memory.metadata.get("relationship_type", "other")
        rel_type = self._parse_relationship_type(rel_type_str)

        # Create relationship
        relationship = RelationshipRecord.create(
            user_id=user_id,
            person_id=person.id,
            relationship_type=rel_type,
            confidence=memory.confidence,
        )
        relationship.notes = memory.content

        # Save relationship
        await self.memory_service.save_relationship(UUID(user_id), relationship)

        # Invalidate cache for this entity
        invalidate_cache_for_entity(user_id, person_name)

        logger.info(
            "stored_relationship",
            user_id=user_id,
            person_name=person_name,
            relationship_type=rel_type.value,
        )

    async def _store_person_fact(self, user_id: str, memory: ExtractedMemory) -> None:
        """Store a person fact memory.

        Creates or updates a Person record with the extracted information.

        Args:
            user_id: The user's ID
            memory: The person fact memory
        """
        if not memory.subject:
            logger.warning("person_fact_missing_subject", content=memory.content)
            return

        person_name = memory.subject

        # Check if person already exists
        existing_persons = await self.memory_service.query_persons_by_name(
            UUID(user_id), person_name
        )

        if existing_persons:
            person = existing_persons[0]
            person.record_interaction()
        else:
            # Create new person
            person = PersonRecord.create(
                user_id=user_id,
                canonical_name=person_name,
                confidence=memory.confidence,
                source_type="chat",
            )

        # Update person with extracted facts from metadata
        if "company" in memory.metadata:
            person.current_company = memory.metadata["company"]
        if "title" in memory.metadata:
            person.current_title = memory.metadata["title"]

        # Save person
        await self.memory_service.save_person(UUID(user_id), person)

        # Also create a claim for the fact
        claim = ClaimRecord.create(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text=memory.content,
            confidence=memory.confidence,
            subject_id=person.id,
        )

        # Store claim in Neo4j if available
        if self._graph and self._graph.is_connected:
            await self._index_claim_in_graph(user_id, claim)

        # Invalidate cache for this entity
        invalidate_cache_for_entity(user_id, person_name)

        logger.info(
            "stored_person_fact",
            user_id=user_id,
            person_name=person_name,
        )

    async def _store_claim(self, user_id: str, memory: ExtractedMemory) -> None:
        """Store a self fact or preference as a claim.

        Args:
            user_id: The user's ID
            memory: The self fact or preference memory
        """
        claim_type = "preference" if memory.extraction_type == ExtractionType.PREFERENCE else "fact"
        subject_type = "self"

        claim = ClaimRecord.create(
            user_id=user_id,
            claim_type=claim_type,
            subject_type=subject_type,
            claim_text=memory.content,
            confidence=memory.confidence,
        )

        # Store claim in Neo4j if available
        if self._graph and self._graph.is_connected:
            await self._index_claim_in_graph(user_id, claim)

        logger.info(
            "stored_claim",
            user_id=user_id,
            claim_type=claim_type,
        )

    async def _index_claim_in_graph(self, user_id: str, claim: ClaimRecord) -> None:
        """Index a claim in the Neo4j graph.

        Args:
            user_id: The user's ID
            claim: The claim to index
        """
        if not self._graph or not self._graph.is_connected:
            return

        try:
            # Create a node for the claim
            await self._graph.execute_query(
                """
                MERGE (c:Claim {id: $claim_id})
                SET c.user_id = $user_id,
                    c.claim_type = $claim_type,
                    c.subject_type = $subject_type,
                    c.claim_text = $claim_text,
                    c.confidence = $confidence,
                    c.created_at = datetime()
                """,
                parameters={
                    "claim_id": claim.id,
                    "user_id": user_id,
                    "claim_type": claim.claim_type,
                    "subject_type": claim.subject_type,
                    "claim_text": claim.claim_text,
                    "confidence": claim.confidence,
                },
            )
        except Exception as e:
            logger.warning("claim_graph_index_error", error=str(e))

    def _parse_relationship_type(self, type_str: str) -> RelationshipType:
        """Parse relationship type string to enum.

        Args:
            type_str: The relationship type string

        Returns:
            RelationshipType enum value
        """
        type_map = {
            "family": RelationshipType.FAMILY,
            "friend": RelationshipType.FRIEND,
            "colleague": RelationshipType.COLLEAGUE,
            "professional": RelationshipType.PROFESSIONAL,
            "acquaintance": RelationshipType.ACQUAINTANCE,
            "coworker": RelationshipType.COLLEAGUE,
            "co-worker": RelationshipType.COLLEAGUE,
        }
        return type_map.get(type_str.lower(), RelationshipType.OTHER)

    # Retry Queue Methods

    def add_to_retry_queue(self, user_id: str, message: str, error: str) -> None:
        """Add a failed extraction to the retry queue.

        Args:
            user_id: The user's ID
            message: The message that failed extraction
            error: The error that occurred
        """
        task = RetryableExtraction(
            user_id=user_id,
            message=message,
            last_error=error,
        )
        self._retry_queue.append(task)
        logger.info(
            "added_to_retry_queue",
            user_id=user_id,
            queue_size=len(self._retry_queue),
        )

    async def process_retry_queue(self) -> int:
        """Process the retry queue with exponential backoff.

        Returns:
            Number of successfully processed items
        """
        if not self._retry_queue:
            return 0

        processed = 0
        remaining = []

        for task in self._retry_queue:
            task.attempt += 1

            if task.attempt > MAX_RETRIES:
                logger.warning(
                    "extraction_max_retries_exceeded",
                    user_id=task.user_id,
                    attempts=task.attempt,
                )
                continue

            # Exponential backoff
            delay = BASE_RETRY_DELAY * (2 ** (task.attempt - 1))
            await asyncio.sleep(delay)

            try:
                result = await self.extract_and_store(task.user_id, task.message)
                if result.error:
                    task.last_error = result.error
                    remaining.append(task)
                else:
                    processed += 1
                    logger.info(
                        "retry_extraction_success",
                        user_id=task.user_id,
                        attempt=task.attempt,
                    )
            except Exception as e:
                task.last_error = str(e)
                remaining.append(task)
                logger.warning(
                    "retry_extraction_failed",
                    user_id=task.user_id,
                    attempt=task.attempt,
                    error=str(e),
                )

        self._retry_queue = remaining
        return processed

    @property
    def retry_queue_size(self) -> int:
        """Get the current size of the retry queue."""
        return len(self._retry_queue)

    def clear_retry_queue(self) -> int:
        """Clear the retry queue.

        Returns:
            Number of items cleared
        """
        count = len(self._retry_queue)
        self._retry_queue = []
        return count


async def extract_memories_async(
    user_id: str,
    message: str,
    llm: Optional[LLMProvider] = None,
    graph: Optional[Neo4jService] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None,
) -> None:
    """Fire-and-forget memory extraction.

    This function runs extraction asynchronously without blocking.
    Used by the chat endpoint to extract memories in the background.

    Creates its own Neo4j connection if none provided, so that extracted
    memories get indexed in the graph for retrieval in future conversations.

    Args:
        user_id: The user's ID
        message: The user's message
        llm: Optional LLM provider
        graph: Optional Neo4j service
        conversation_history: Recent conversation for pronoun resolution
    """
    # Create our own Neo4j connection if not provided.
    # The chat endpoint passes graph=None because its connection gets closed
    # after streaming. We need our own connection for indexing.
    own_graph = False
    if graph is None:
        try:
            from backend.config import get_settings
            settings = get_settings()
            if settings.neo4j_uri:
                graph = Neo4jService(
                    uri=settings.neo4j_uri,
                    username=settings.neo4j_username,
                    password=settings.neo4j_password,
                )
                await graph.connect()
                own_graph = True
        except Exception as e:
            logger.warning("neo4j_connect_failed_for_extraction", error=str(e))
            graph = None

    extractor = MemoryExtractor(llm=llm, graph=graph)

    if not extractor.should_extract(message):
        if own_graph and graph and graph.is_connected:
            await graph.close()
        return

    try:
        result = await extractor.extract_and_store(user_id, message, conversation_history)
        if result.error:
            # Add to retry queue for later processing
            extractor.add_to_retry_queue(user_id, message, result.error)
    except Exception as e:
        logger.error(
            "async_extraction_error",
            user_id=user_id,
            error=str(e),
        )
    finally:
        if own_graph and graph and graph.is_connected:
            await graph.close()


# Global extractor instance for retry queue persistence
_global_extractor: Optional[MemoryExtractor] = None


def get_memory_extractor(
    llm: Optional[LLMProvider] = None,
    graph: Optional[Neo4jService] = None,
) -> MemoryExtractor:
    """Get the global memory extractor instance.

    Args:
        llm: Optional LLM provider
        graph: Optional Neo4j service

    Returns:
        The global MemoryExtractor instance
    """
    global _global_extractor
    if _global_extractor is None:
        _global_extractor = MemoryExtractor(llm=llm, graph=graph)
    return _global_extractor
