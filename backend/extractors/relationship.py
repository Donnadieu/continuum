"""Relationship extractor from raw artifacts.

Extracts relationships between the user and people mentioned in artifacts,
creating RelationshipRecords with provenance tracking and graph edges.

Uses MemoryService as the primary interface for storing RelationshipRecords,
which handles both Storage writes and Neo4j indexing automatically.
"""

import json
import logging
import re
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.graph.service import Neo4jService
from backend.memory.schemas import (
    ClaimRecord,
    EvidenceRecord,
    EvidenceRefLink,
    create_urn,
)
from backend.memory.schemas.relationship import (
    EmotionalValence,
    RelationshipRecord,
    RelationshipSubtype,
    RelationshipType,
    TrustLevel,
)
from backend.memory.service import MemoryService, get_memory_service
from backend.storage.interface import StorageService, get_storage_service

logger = logging.getLogger(__name__)

RELATIONSHIP_EXTRACTION_PROMPT = """
Analyze the following content and identify relationships between the user and people mentioned.

Known people in user's network:
{known_people}

Content:
{content}

For each relationship, provide:
- person_name: Name of the person
- relationship_type: colleague, friend, family, manager, report, client, vendor, acquaintance
- relationship_subtype: More specific type if applicable
- trust_level: high, medium, low, unknown
- emotional_valence: positive, negative, neutral, complicated
- how_met: How the user knows this person (if evident)
- context: Evidence for this relationship
- confidence: 0.0-1.0

Return JSON array:
[
  {{
    "person_name": "John Smith",
    "relationship_type": "colleague",
    "relationship_subtype": "collaborator",
    "trust_level": "high",
    "emotional_valence": "positive",
    "how_met": "work project",
    "context": "frequently collaborates on projects",
    "confidence": 0.85
  }}
]

Return only the JSON array, no other text.
"""


class RelationshipExtractor:
    """Extract RelationshipRecords from raw artifacts.

    Uses LLM to analyze content and identify relationships between
    the user and people mentioned in the content. Creates RelationshipRecords
    with proper provenance tracking via MemoryService, which handles both
    Storage writes and Neo4j indexing automatically.
    """

    def __init__(
        self,
        llm: LLMProvider | None = None,
        storage: StorageService | None = None,
        graph: Neo4jService | None = None,
        memory_service: MemoryService | None = None,
    ):
        """Initialize the RelationshipExtractor.

        Args:
            llm: LLM provider for extraction. If None, uses default provider.
            storage: Storage service for reading/writing records.
            graph: Neo4j service for graph operations.
            memory_service: MemoryService for unified relationship operations.
                If not provided, creates one from storage and graph.
        """
        self._llm = llm
        self._storage = storage
        self._graph = graph
        self._memory_service = memory_service

    @property
    def llm(self) -> LLMProvider:
        """Get LLM provider, initializing if needed."""
        if self._llm is None:
            self._llm = get_llm_provider()
        return self._llm

    @property
    def storage(self) -> StorageService:
        """Get storage service, initializing if needed."""
        if self._storage is None:
            self._storage = get_storage_service()
        return self._storage

    @property
    def graph(self) -> Neo4jService | None:
        """Get Neo4j service (may be None if not configured)."""
        return self._graph

    @property
    def memory_service(self) -> MemoryService:
        """Get MemoryService, initializing if needed."""
        if self._memory_service is None:
            self._memory_service = get_memory_service(
                storage=self.storage,
                graph=self._graph,
            )
        return self._memory_service

    def _map_relationship_type(self, type_str: str) -> RelationshipType:
        """Map LLM relationship type string to RelationshipType enum.

        Args:
            type_str: Relationship type string from LLM.

        Returns:
            Corresponding RelationshipType enum value.
        """
        type_mapping = {
            "colleague": RelationshipType.COLLEAGUE,
            "friend": RelationshipType.FRIEND,
            "family": RelationshipType.FAMILY,
            "manager": RelationshipType.PROFESSIONAL,
            "report": RelationshipType.PROFESSIONAL,
            "client": RelationshipType.PROFESSIONAL,
            "vendor": RelationshipType.PROFESSIONAL,
            "acquaintance": RelationshipType.ACQUAINTANCE,
        }
        return type_mapping.get(type_str.lower(), RelationshipType.OTHER)

    def _map_relationship_subtype(self, subtype_str: str | None, type_str: str) -> RelationshipSubtype:
        """Map LLM relationship subtype string to RelationshipSubtype enum.

        Args:
            subtype_str: Optional subtype string from LLM.
            type_str: Relationship type string for context.

        Returns:
            Corresponding RelationshipSubtype enum value.
        """
        if not subtype_str:
            return RelationshipSubtype.UNSPECIFIED

        subtype_mapping = {
            # Professional subtypes
            "manager": RelationshipSubtype.MANAGER,
            "direct_report": RelationshipSubtype.DIRECT_REPORT,
            "report": RelationshipSubtype.DIRECT_REPORT,
            "peer": RelationshipSubtype.PEER,
            "mentor": RelationshipSubtype.MENTOR,
            "mentee": RelationshipSubtype.MENTEE,
            "client": RelationshipSubtype.CLIENT,
            "vendor": RelationshipSubtype.VENDOR,
            "collaborator": RelationshipSubtype.PEER,
            # Family subtypes
            "spouse": RelationshipSubtype.SPOUSE,
            "parent": RelationshipSubtype.PARENT,
            "child": RelationshipSubtype.CHILD,
            "sibling": RelationshipSubtype.SIBLING,
            # Friend subtypes
            "close_friend": RelationshipSubtype.CLOSE_FRIEND,
            "casual_friend": RelationshipSubtype.CASUAL_FRIEND,
            "neighbor": RelationshipSubtype.NEIGHBOR,
        }
        return subtype_mapping.get(subtype_str.lower(), RelationshipSubtype.UNSPECIFIED)

    def _map_trust_level(self, trust_str: str) -> TrustLevel:
        """Map LLM trust level string to TrustLevel enum.

        Args:
            trust_str: Trust level string from LLM.

        Returns:
            Corresponding TrustLevel enum value.
        """
        trust_mapping = {
            "high": TrustLevel.HIGH,
            "medium": TrustLevel.MEDIUM,
            "low": TrustLevel.LOW,
            "unknown": TrustLevel.UNKNOWN,
        }
        return trust_mapping.get(trust_str.lower(), TrustLevel.UNKNOWN)

    def _map_emotional_valence(self, valence_str: str) -> EmotionalValence:
        """Map LLM emotional valence string to EmotionalValence enum.

        Args:
            valence_str: Emotional valence string from LLM.

        Returns:
            Corresponding EmotionalValence enum value.
        """
        valence_mapping = {
            "positive": EmotionalValence.POSITIVE,
            "negative": EmotionalValence.NEGATIVE,
            "neutral": EmotionalValence.NEUTRAL,
            "complicated": EmotionalValence.MIXED,
            "mixed": EmotionalValence.MIXED,
        }
        return valence_mapping.get(valence_str.lower(), EmotionalValence.NEUTRAL)

    async def _ensure_graph_connected(self) -> bool:
        """Ensure graph service is connected.

        Attempts to connect if not already connected.

        Returns:
            True if graph is connected, False otherwise.
        """
        if self._graph is None:
            return False

        if not self._graph.is_connected:
            try:
                await self._graph.connect()
            except Exception as e:
                logger.warning(f"Failed to connect to Neo4j: {e}")
                return False

        return self._graph.is_connected

    async def extract_from_raw(
        self,
        content: str,
        known_people: list[dict[str, Any]],
        source_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Extract relationships from raw content using LLM.

        Args:
            content: Raw text content to analyze for relationships.
            known_people: List of known people in user's network with
                their names and node IDs for context.
            source_id: Optional source artifact ID for provenance.

        Returns:
            List of extracted relationship dictionaries with fields:
            - person_name: Name of the person
            - relationship_type: Type of relationship
            - relationship_subtype: Optional subtype
            - trust_level: high/medium/low/unknown
            - emotional_valence: positive/negative/neutral/complicated
            - how_met: How they met (if evident)
            - context: Evidence from content
            - confidence: 0.0-1.0
        """
        if not content or not content.strip():
            logger.warning("Empty content provided for relationship extraction")
            return []

        # Format known people for prompt
        known_people_str = "None" if not known_people else "\n".join(
            f"- {p.get('name', 'Unknown')} (ID: {p.get('id', 'unknown')})"
            for p in known_people
        )

        prompt = RELATIONSHIP_EXTRACTION_PROMPT.format(
            known_people=known_people_str,
            content=content[:4000],  # Limit content size
        )

        try:
            response = await self.llm.generate(
                prompt=prompt,
                temperature=0.3,  # Lower temperature for structured output
                max_tokens=2000,
            )

            # Parse JSON response
            relationships = self._parse_llm_response(response)
            logger.info(f"Extracted {len(relationships)} relationships from content")
            return relationships

        except Exception as e:
            logger.error(f"Failed to extract relationships: {e}")
            return []

    def _parse_llm_response(self, response: str) -> list[dict[str, Any]]:
        """Parse LLM response to extract relationship JSON.

        Args:
            response: Raw LLM response string.

        Returns:
            List of relationship dictionaries.
        """
        # Try to find JSON array in response
        response = response.strip()

        # Try direct JSON parse first
        try:
            result = json.loads(response)
            if isinstance(result, list):
                return self._validate_relationships(result)
        except json.JSONDecodeError:
            pass

        # Try to extract JSON from markdown code block
        json_match = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", response, re.DOTALL)
        if json_match:
            try:
                result = json.loads(json_match.group(1))
                if isinstance(result, list):
                    return self._validate_relationships(result)
            except json.JSONDecodeError:
                pass

        # Try to find array in response
        array_match = re.search(r"\[.*?\]", response, re.DOTALL)
        if array_match:
            try:
                result = json.loads(array_match.group(0))
                if isinstance(result, list):
                    return self._validate_relationships(result)
            except json.JSONDecodeError:
                pass

        logger.warning(f"Could not parse LLM response as JSON: {response[:200]}")
        return []

    def _validate_relationships(
        self, relationships: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Validate and normalize relationship data.

        Args:
            relationships: List of relationship dictionaries from LLM.

        Returns:
            List of validated relationship dictionaries.
        """
        valid_types = {
            "colleague",
            "friend",
            "family",
            "manager",
            "report",
            "client",
            "vendor",
            "acquaintance",
        }
        valid_trust = {"high", "medium", "low", "unknown"}
        valid_valence = {"positive", "negative", "neutral", "complicated"}

        validated = []
        for rel in relationships:
            if not isinstance(rel, dict):
                continue

            person_name = rel.get("person_name", "").strip()
            if not person_name:
                continue

            # Normalize relationship type
            rel_type = rel.get("relationship_type", "acquaintance").lower()
            if rel_type not in valid_types:
                rel_type = "acquaintance"

            # Normalize trust level
            trust = rel.get("trust_level", "unknown").lower()
            if trust not in valid_trust:
                trust = "unknown"

            # Normalize emotional valence
            valence = rel.get("emotional_valence", "neutral").lower()
            if valence not in valid_valence:
                valence = "neutral"

            # Normalize confidence
            confidence = rel.get("confidence", 0.5)
            try:
                confidence = float(confidence)
                confidence = max(0.0, min(1.0, confidence))
            except (TypeError, ValueError):
                confidence = 0.5

            validated.append({
                "person_name": person_name,
                "relationship_type": rel_type,
                "relationship_subtype": rel.get("relationship_subtype"),
                "trust_level": trust,
                "emotional_valence": valence,
                "how_met": rel.get("how_met"),
                "context": rel.get("context", ""),
                "confidence": confidence,
            })

        return validated

    async def _create_relationship_with_provenance(
        self,
        user_id: str,
        relationship: dict[str, Any],
        source_type: str,
        source_integration: str,
        source_artifact_id: str,
        extracted_text: str,
        person_id: str | None = None,
    ) -> tuple[RelationshipRecord | None, EvidenceRecord | None]:
        """Create RelationshipRecord with Evidence record for provenance.

        Creates the full provenance chain for an extracted relationship:
        1. Evidence record linking to the source artifact
        2. Claim record asserting the relationship
        3. RelationshipRecord via MemoryService (handles Storage + Neo4j)

        Args:
            user_id: Owner user ID.
            relationship: Extracted relationship data.
            source_type: Type of source (email, calendar, etc.).
            source_integration: Integration name (gmail, etc.).
            source_artifact_id: ID of source artifact.
            extracted_text: Text excerpt supporting the relationship.
            person_id: Optional URN of the person this relationship is with.

        Returns:
            Tuple of (RelationshipRecord, EvidenceRecord) or (None, None) on failure.
        """
        try:
            user_uuid = UUID(user_id)

            # Create evidence record first
            evidence = EvidenceRecord.create(
                user_id=user_id,
                source_type=source_type,
                source_integration=source_integration,
                source_id=source_artifact_id,
                extracted_text=extracted_text[:1000] if extracted_text else None,
                occurred_at=datetime.utcnow(),
                metadata={
                    "person_name": relationship["person_name"],
                    "relationship_type": relationship["relationship_type"],
                    "extraction_type": "relationship",
                },
            )

            # Save evidence via MemoryService
            await self.memory_service.save_evidence(user_uuid, evidence)
            logger.info(f"Saved evidence {evidence.id} to Storage")

            # Create claim record
            claim_text = (
                f"User has a {relationship['relationship_type']} relationship "
                f"with {relationship['person_name']}"
            )
            if relationship.get("relationship_subtype"):
                claim_text += f" ({relationship['relationship_subtype']})"

            evidence_ref = EvidenceRefLink(
                id=evidence.id,
                type="EvidenceRecord",
                confidence=relationship["confidence"],
            )

            claim = ClaimRecord.create(
                user_id=user_id,
                claim_type="relationship",
                subject_type="person",
                claim_text=claim_text,
                confidence=relationship["confidence"],
                evidence=[evidence_ref],
            )

            # Write claim to storage (MemoryService doesn't handle claims)
            await self.storage.write_memory(
                user_id=user_uuid,
                memory_type="claim",
                memory_id=UUID(claim.id.split(":")[-1]),
                data=claim,
            )
            logger.info(f"Saved claim {claim.id} to Storage")

            # Create RelationshipRecord using MemoryService
            # Use person_id if provided, otherwise create a placeholder URN
            target_person_id = person_id or create_urn("person", user_id)

            rel_record = RelationshipRecord.create(
                user_id=user_id,
                person_id=target_person_id,
                relationship_type=self._map_relationship_type(relationship["relationship_type"]),
                relationship_subtype=self._map_relationship_subtype(
                    relationship.get("relationship_subtype"),
                    relationship["relationship_type"],
                ),
                trust_level=self._map_trust_level(relationship["trust_level"]),
                emotional_valence=self._map_emotional_valence(relationship["emotional_valence"]),
                how_met=relationship.get("how_met"),
                confidence=relationship["confidence"],
            )

            # Add evidence reference to relationship
            rel_record.add_evidence(evidence.id)

            # Save relationship via MemoryService (handles both Storage and Neo4j)
            await self.memory_service.save_relationship(user_uuid, rel_record)
            logger.info(
                f"Saved RelationshipRecord for {relationship['person_name']} "
                f"to Storage via MemoryService"
            )

            return rel_record, evidence

        except Exception as e:
            logger.error(f"Failed to create relationship with provenance: {e}")
            return None, None

    async def _lookup_person_node(
        self,
        user_id: str,
        person_name: str,
    ) -> dict[str, Any] | None:
        """Look up existing Person node in Neo4j by name.

        Args:
            user_id: Owner user ID.
            person_name: Name of person to look up.

        Returns:
            Person node data if found, None otherwise.
        """
        if not await self._ensure_graph_connected():
            logger.warning("Neo4j not connected, skipping person lookup")
            return None

        # Search for person by canonical_name (case-insensitive)
        query = """
        MATCH (p:Entity {entity_type: 'person', user_id: $user_id})
        WHERE toLower(p.canonical_name) = toLower($name)
        RETURN p {.*} as person
        LIMIT 1
        """

        try:
            results = await self._graph.query(
                query,
                {"user_id": user_id, "name": person_name},
            )
            if results:
                return results[0].get("person")
            return None
        except Exception as e:
            logger.error(f"Failed to lookup person node: {e}")
            return None

    async def _create_knows_edge(
        self,
        user_id: str,
        user_entity_id: str,
        person_entity_id: str,
        relationship: dict[str, Any],
    ) -> bool:
        """Create KNOWS edge between user and person in Neo4j.

        Args:
            user_id: Owner user ID for filtering.
            user_entity_id: User's Entity node ID.
            person_entity_id: Person's Entity node ID.
            relationship: Relationship data with properties.

        Returns:
            True if edge created, False otherwise.
        """
        if not await self._ensure_graph_connected():
            logger.warning("Neo4j not connected, skipping edge creation")
            return False

        try:
            await self._graph.create_relationship(
                from_id=user_entity_id,
                from_type="Entity",
                to_id=person_entity_id,
                to_type="Entity",
                relationship_type="KNOWS",
                properties={
                    "relationship_type": relationship["relationship_type"],
                    "relationship_subtype": relationship.get("relationship_subtype"),
                    "trust_level": relationship["trust_level"],
                    "emotional_valence": relationship["emotional_valence"],
                    "how_met": relationship.get("how_met"),
                    "confidence": relationship["confidence"],
                    "updated_at": datetime.utcnow().isoformat(),
                },
            )
            logger.debug(
                f"Created KNOWS edge: {user_entity_id} -> {person_entity_id}"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to create KNOWS edge: {e}")
            return False

    async def _get_known_people_from_graph(
        self,
        user_id: str,
    ) -> list[dict[str, Any]]:
        """Get all known people from user's knowledge graph.

        Args:
            user_id: Owner user ID.

        Returns:
            List of person entities with id and name.
        """
        if not await self._ensure_graph_connected():
            logger.warning("Neo4j not connected, returning empty known people list")
            return []

        query = """
        MATCH (p:Entity {entity_type: 'person', user_id: $user_id})
        RETURN p.id as id, p.canonical_name as name
        ORDER BY p.canonical_name
        """

        try:
            results = await self._graph.query(query, {"user_id": user_id})
            return [{"id": r["id"], "name": r["name"]} for r in results]
        except Exception as e:
            logger.error(f"Failed to get known people: {e}")
            return []

    async def _get_user_entity_id(self, user_id: str) -> str | None:
        """Get the user's Entity node ID (representing 'self').

        Args:
            user_id: Owner user ID.

        Returns:
            User's Entity node ID if exists, None otherwise.
        """
        if not await self._ensure_graph_connected():
            return None

        query = """
        MATCH (u:Entity {entity_type: 'self', user_id: $user_id})
        RETURN u.id as id
        LIMIT 1
        """

        try:
            results = await self._graph.query(query, {"user_id": user_id})
            if results:
                return results[0].get("id")
            return None
        except Exception as e:
            logger.error(f"Failed to get user entity: {e}")
            return None

    async def process_for_user(
        self,
        user_id: str,
        content: str,
        source_type: str = "document",
        source_integration: str = "manual",
        source_artifact_id: str | None = None,
    ) -> dict[str, Any]:
        """Batch process content to extract relationships for a user.

        This is the main entry point for relationship extraction. It:
        1. Gets known people from the graph for context
        2. Extracts relationships using LLM
        3. Creates RelationshipRecords via MemoryService with provenance
        4. Creates KNOWS edges in Neo4j (only if Person node exists)

        Args:
            user_id: Owner user ID.
            content: Raw text content to analyze.
            source_type: Type of source (email, calendar, document, etc.).
            source_integration: Integration name (gmail, manual, etc.).
            source_artifact_id: Optional source artifact ID.

        Returns:
            Dict with extraction results:
            - extracted_count: Number of relationships extracted
            - created_count: Number of RelationshipRecords created
            - graph_edges_count: Number of KNOWS edges created
            - relationships: List of extracted relationship data
            - errors: List of any errors encountered
        """
        result = {
            "extracted_count": 0,
            "created_count": 0,
            "graph_edges_count": 0,
            "relationships": [],
            "errors": [],
        }

        if not content or not content.strip():
            result["errors"].append("Empty content provided")
            return result

        if source_artifact_id is None:
            source_artifact_id = str(uuid4())

        # Get known people for context
        known_people = await self._get_known_people_from_graph(user_id)
        logger.info(f"Found {len(known_people)} known people for context")

        # Extract relationships
        relationships = await self.extract_from_raw(
            content=content,
            known_people=known_people,
            source_id=source_artifact_id,
        )

        result["extracted_count"] = len(relationships)
        result["relationships"] = relationships

        if not relationships:
            logger.info("No relationships extracted from content")
            return result

        # Get user's entity ID for graph edges
        user_entity_id = await self._get_user_entity_id(user_id)

        # Process each relationship
        for rel in relationships:
            # Look up person node first to get their ID
            person_node = await self._lookup_person_node(
                user_id=user_id,
                person_name=rel["person_name"],
            )
            person_id = person_node.get("id") if person_node else None

            # Create RelationshipRecord with evidence records via MemoryService
            rel_record, evidence = await self._create_relationship_with_provenance(
                user_id=user_id,
                relationship=rel,
                source_type=source_type,
                source_integration=source_integration,
                source_artifact_id=source_artifact_id,
                extracted_text=rel.get("context", ""),
                person_id=person_id,
            )

            if rel_record and evidence:
                result["created_count"] += 1

                # Try to create graph edge if person exists
                # (Note: MemoryService.save_relationship already creates relationships in Neo4j,
                # but this creates the legacy KNOWS edge for backwards compatibility)
                if user_entity_id and person_id:
                    edge_created = await self._create_knows_edge(
                        user_id=user_id,
                        user_entity_id=user_entity_id,
                        person_entity_id=person_id,
                        relationship=rel,
                    )
                    if edge_created:
                        result["graph_edges_count"] += 1
                elif not person_id:
                    logger.debug(
                        f"Person node not found for {rel['person_name']}, "
                        "skipping KNOWS edge creation"
                    )
            else:
                result["errors"].append(
                    f"Failed to create records for {rel['person_name']}"
                )

        logger.info(
            f"Processed {result['extracted_count']} relationships, "
            f"created {result['created_count']} records, "
            f"{result['graph_edges_count']} graph edges"
        )

        return result
