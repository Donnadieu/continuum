"""Person entity extractor from raw artifacts.

This module provides the PersonExtractor class which extracts Person entities
from raw artifacts (emails, contacts, calendar events) using LLM analysis.
Each extracted person is stored with full provenance tracking via Evidence
and Claim records.

Uses MemoryService as the primary interface for storing PersonRecords,
which handles both Storage writes and Neo4j indexing automatically.
"""

import structlog
from datetime import datetime
from typing import Any
from uuid import UUID

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.extractors.person_llm import (
    PERSON_EXTRACTION_PROMPT,
    PersonLLMExtractor,
)
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import EvidenceRefLink
from backend.memory.schemas.claim import ClaimRecord
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.schemas.person import PersonRecord
from backend.memory.service import MemoryService, get_memory_service
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger(__name__)

# Re-export for backward compatibility
__all__ = ["PersonExtractor", "ExtractionError", "PERSON_EXTRACTION_PROMPT"]


class ExtractionError(Exception):
    """Raised when extraction fails due to an error (not just empty results)."""

    pass


class PersonExtractor:
    """Extract Person entities from raw artifacts in canonical storage.

    This extractor processes raw JSON files (emails, contacts, calendar events)
    and uses an LLM to identify and extract information about people mentioned
    in those artifacts. Each extracted person is stored with:
    - A PersonRecord via MemoryService (handles both Storage and Neo4j)
    - An Evidence record linking to the source artifact
    - A Claim record asserting the person's attributes

    This ensures full provenance tracking for all extracted entities.
    Uses MemoryService as the primary interface for person operations.
    """

    def __init__(
        self,
        llm: LLMProvider | None = None,
        storage: StorageService | None = None,
        graph: Neo4jService | None = None,
        memory_service: MemoryService | None = None,
    ):
        """Initialize the PersonExtractor.

        Args:
            llm: LLM provider for entity extraction. If not provided,
                uses the default configured provider.
            storage: Storage service for reading/writing canonical records.
                If not provided, uses the default configured service.
            graph: Neo4j service for indexing entities. Optional - if not
                provided, graph indexing is skipped.
            memory_service: MemoryService for unified person operations.
                If not provided, creates one from storage and graph.
        """
        self.llm = llm or get_llm_provider()
        self.storage = storage or get_storage_service()
        self.graph = graph
        self._memory_service = memory_service
        self._llm_extractor = PersonLLMExtractor()

    @property
    def memory_service(self) -> MemoryService:
        """Get MemoryService, initializing if needed."""
        if self._memory_service is None:
            self._memory_service = get_memory_service(
                storage=self.storage,
                graph=self.graph,
            )
        return self._memory_service

    async def extract_from_raw(
        self,
        user_id: str,
        raw_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Extract people from raw artifact JSON using LLM.

        Analyzes the provided raw data using an LLM to identify and extract
        structured information about people mentioned in the content.

        Args:
            user_id: The user ID who owns this data.
            raw_data: Dictionary containing the raw artifact data.
                Expected to contain 'content' or 'body' field with text,
                and optionally 'source_type' to indicate the data source.

        Returns:
            List of dictionaries containing extracted person information.
            Each dict includes name, email, role, organization, context,
            and confidence fields.

        Raises:
            ValueError: If raw_data is empty or missing required fields.
        """
        if not raw_data:
            raise ValueError("raw_data cannot be empty")

        # Extract content from various possible fields
        content = self._llm_extractor.extract_content(raw_data)
        if not content:
            logger.debug(
                f"No content found in raw_data for user {user_id}, "
                f"keys={list(raw_data.keys())}"
            )
            return []

        # Determine source type
        source_type = raw_data.get("source_type", "unknown")

        # Build prompt and call LLM
        prompt = self._llm_extractor.build_extraction_prompt(content, source_type)

        try:
            response = await self.llm.generate(
                prompt=prompt,
                system_prompt="You are a precise entity extraction assistant. Extract only people who are clearly mentioned with identifying information.",
                temperature=0.1,  # Low temperature for consistency
                max_tokens=2000,
            )

            # Parse JSON response
            people = self._llm_extractor.parse_llm_response(response)
            logger.info("Extracted people from raw artifact", count=len(people), user_id=user_id)
            return people

        except Exception as e:
            logger.error("LLM extraction failed", user_id=user_id, error=str(e))
            return []

    async def _create_person_with_provenance(
        self,
        user_id: str,
        person_data: dict[str, Any],
        raw_data: dict[str, Any],
        source_id: str,
    ) -> dict[str, Any]:
        """Create PersonRecord with associated Evidence and Claim records.

        Creates the full provenance chain for an extracted person:
        1. Evidence record linking to the source artifact
        2. Claim record asserting the person's attributes
        3. PersonRecord with all extracted information

        Args:
            user_id: The user ID who owns this data.
            person_data: Extracted person information from LLM.
            raw_data: Original raw artifact data.
            source_id: Identifier of the source artifact.

        Returns:
            Dictionary containing 'person', 'evidence', and 'claim' records.
        """
        now = datetime.utcnow()
        source_type = raw_data.get("source_type", "unknown")
        source_integration = raw_data.get("source_integration", source_type)

        # Extract relevant excerpt around the person mention
        content = self._llm_extractor.extract_content(raw_data)
        excerpt = self._llm_extractor.get_excerpt(
            content=content,
            name=person_data.get("name") or "",
        )

        # Parse occurred_at from raw data
        occurred_at_str = raw_data.get("occurred_at") or raw_data.get("date")
        if occurred_at_str:
            try:
                occurred_at = datetime.fromisoformat(occurred_at_str.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                occurred_at = now
        else:
            occurred_at = now

        # 1. Create Evidence record using Pydantic model
        evidence = EvidenceRecord.create(
            user_id=user_id,
            source_type=source_type,
            source_integration=source_integration,
            source_id=source_id,
            extracted_text=excerpt,
            occurred_at=occurred_at,
            metadata={
                "person_name": person_data.get("name") or "Unknown",
                "extraction_context": person_data.get("context"),
            },
        )

        # 2. Create Claim record using Pydantic model
        claim_text = self._llm_extractor.build_claim_text(person_data)
        confidence = min(max(person_data.get("confidence", 0.8), 0.0), 1.0)

        evidence_ref = EvidenceRefLink(
            id=evidence.id,
            type="EvidenceRecord",
            confidence=confidence,
        )

        claim = ClaimRecord.create(
            user_id=user_id,
            claim_type="fact",
            subject_type="person",
            claim_text=claim_text,
            confidence=confidence,
            evidence=[evidence_ref],
        )

        # 3. Create PersonRecord using Pydantic model
        # Extract email as list if present
        emails = []
        if person_data.get("email"):
            emails.append(person_data["email"])

        person = PersonRecord.create(
            user_id=user_id,
            canonical_name=person_data.get("name") or "Unknown",
            emails=emails,
            current_company=person_data.get("organization"),
            current_title=person_data.get("role"),
            confidence=confidence,
            source_type=source_type,
        )

        # Add evidence reference to person
        person.add_evidence(evidence.id)

        return {
            "person": person,
            "evidence": evidence,
            "claim": claim,
        }

    async def process_pending_raw_files(
        self,
        user_id: str,
        data_type: str = "email",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Batch process raw files for a user and extract people.

        Reads raw files from storage, extracts people from each,
        creates provenance records, and optionally indexes in Neo4j.

        Args:
            user_id: The user ID whose data to process.
            data_type: Type of raw data to process (e.g., 'email', 'contact').
            limit: Maximum number of files to process.

        Returns:
            List of all created person records with their provenance chains.
        """
        all_records: list[dict[str, Any]] = []
        # Validate user_id early (used for storage operations)
        _ = UUID(user_id) if isinstance(user_id, str) else user_id

        # Note: The storage interface doesn't have a list_raw_data method,
        # so this implementation assumes raw data IDs are provided or
        # we have another way to discover them. For now, this is a
        # placeholder that processes a single item when called with raw_data.

        logger.info("Processing pending raw files", user_id=user_id, data_type=data_type)

        # In a full implementation, we would:
        # 1. List raw files from storage
        # 2. Track which have been processed
        # 3. Process unprocessed files

        return all_records

    def _parse_user_uuid(self, user_id: str) -> UUID:
        """Parse user_id string to UUID with validation.

        Args:
            user_id: User ID as string or UUID.

        Returns:
            UUID instance.

        Raises:
            ValueError: If user_id is not a valid UUID.
        """
        if isinstance(user_id, UUID):
            return user_id
        try:
            return UUID(user_id)
        except (ValueError, AttributeError) as e:
            raise ValueError(f"Invalid user_id format: {user_id}") from e

    async def extract_and_store(
        self,
        user_id: str,
        raw_data: dict[str, Any],
        source_id: str,
    ) -> list[dict[str, Any]]:
        """Extract people from raw data and store with full provenance.

        This is the main entry point for extracting and persisting person
        entities. It:
        1. Extracts people using LLM
        2. Creates provenance records (Evidence, Claim, PersonRecord)
        3. Writes records to Storage via MemoryService
        4. Indexes in Neo4j automatically via MemoryService

        Args:
            user_id: The user ID who owns this data.
            raw_data: Dictionary containing the raw artifact data.
            source_id: Identifier of the source artifact.

        Returns:
            List of created record sets, each containing person, evidence,
            and claim records.

        Raises:
            ValueError: If user_id is not a valid UUID format.
        """
        # Validate user_id early
        user_uuid = self._parse_user_uuid(user_id)

        # Extract people using LLM
        people = await self.extract_from_raw(user_id, raw_data)

        if not people:
            return []

        results = []

        for person_data in people:
            # Create provenance chain
            records = await self._create_person_with_provenance(
                user_id=user_id,
                person_data=person_data,
                raw_data=raw_data,
                source_id=source_id,
            )

            # Store records using MemoryService for unified person operations
            try:
                # Save evidence via MemoryService
                evidence: EvidenceRecord = records["evidence"]
                await self.memory_service.save_evidence(user_uuid, evidence)
                logger.info("Saved evidence to Storage", evidence_id=evidence.id)

                # Write claim record directly to storage (MemoryService doesn't handle claims)
                claim: ClaimRecord = records["claim"]
                await self.storage.write_memory(
                    user_id=user_uuid,
                    memory_type="claim",
                    memory_id=UUID(claim.id.split(":")[-1]),
                    data=claim,
                )
                logger.info("Saved claim to Storage", claim_id=claim.id)

                # Save person via MemoryService (handles both Storage and Neo4j)
                person: PersonRecord = records["person"]
                await self.memory_service.save_person(user_uuid, person)
                logger.info("Saved PersonRecord to Storage via MemoryService", person_name=person.canonical_name)

                results.append(records)

            except Exception as e:
                logger.error("Failed to store person records", error=str(e))
                continue

        return results
