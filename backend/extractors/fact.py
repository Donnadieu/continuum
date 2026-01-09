"""Fact/Semantic knowledge extractor from raw artifacts."""

import json
import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID, uuid4

from backend.agents.llm_provider import LLMProvider, get_llm_provider
from backend.graph.service import Neo4jService
from backend.memory.schemas.base import RefLink, create_urn
from backend.memory.schemas.evidence import EvidenceRecord
from backend.memory.schemas.semantic import SemanticKnowledgeRecord
from backend.storage.interface import StorageService, get_storage_service

logger = logging.getLogger(__name__)

FACT_EXTRACTION_PROMPT = """
Analyze the following content and extract factual knowledge about the user.

Focus on:
- Skills and expertise demonstrated
- Projects being worked on
- Topics discussed frequently
- Preferences mentioned
- Professional or personal facts

Content:
{content}

For each fact, provide:
- domain: technology, business, personal, health, finance, etc.
- topic: Specific topic within domain
- fact: The knowledge statement (about the user)
- fact_type: skill, preference, project, relationship, experience
- confidence: 0.0-1.0

Return JSON array:
[
  {{
    "domain": "technology",
    "topic": "Python",
    "fact": "User is proficient in Python and uses it for data analysis",
    "fact_type": "skill",
    "confidence": 0.85
  }}
]

Only extract facts about the USER, not about other people.
If no relevant facts, return empty array: []
"""


class FactExtractor:
    """Extract semantic knowledge from raw artifacts.

    Uses LLM to analyze raw content (emails, notes, etc.) and extract
    factual knowledge about the user. Creates SemanticKnowledgeRecord
    and EvidenceRecord instances with proper provenance linking.
    """

    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        storage_service: Optional[StorageService] = None,
        graph_service: Optional[Neo4jService] = None,
    ):
        """Initialize the fact extractor.

        Args:
            llm_provider: LLM provider for fact extraction. Uses default if not provided.
            storage_service: Storage service for persisting records. Uses default if not provided.
            graph_service: Neo4j service for knowledge graph operations. Optional.
        """
        self._llm = llm_provider
        self._storage = storage_service
        self._graph = graph_service

    @property
    def llm(self) -> LLMProvider:
        """Get or create the LLM provider."""
        if self._llm is None:
            self._llm = get_llm_provider()
        return self._llm

    @property
    def storage(self) -> StorageService:
        """Get or create the storage service."""
        if self._storage is None:
            self._storage = get_storage_service()
        return self._storage

    @property
    def graph(self) -> Optional[Neo4jService]:
        """Get the graph service (may be None)."""
        return self._graph

    async def extract_from_raw(
        self,
        raw_data: Dict[str, Any],
        user_id: str,
        source_type: str,
        source_integration: str,
        source_id: str,
    ) -> List[Tuple[SemanticKnowledgeRecord, EvidenceRecord]]:
        """Extract facts from raw JSON data using LLM.

        Args:
            raw_data: Raw data dictionary to extract facts from.
            user_id: Owner user ID for data isolation.
            source_type: Category of the source (email, calendar, note).
            source_integration: Integration that provided the data.
            source_id: Unique identifier within the source system.

        Returns:
            List of tuples containing (SemanticKnowledgeRecord, EvidenceRecord) pairs.
        """
        # Serialize raw data to text content for LLM analysis
        content = self._serialize_content(raw_data)
        if not content.strip():
            logger.debug(f"No content to extract facts from for source {source_id}")
            return []

        # Extract facts using LLM
        prompt = FACT_EXTRACTION_PROMPT.format(content=content[:8000])  # Limit content size
        try:
            response = await self.llm.generate(
                prompt=prompt,
                system_prompt="You are a fact extraction assistant. Extract factual knowledge about the user from content and return valid JSON.",
                temperature=0.3,  # Lower temperature for more consistent extraction
                max_tokens=2000,
            )
        except Exception as e:
            logger.error(f"LLM extraction failed for source {source_id}: {e}")
            return []

        # Parse LLM response
        extracted_facts = self._parse_llm_response(response)
        if not extracted_facts:
            logger.debug(f"No facts extracted from source {source_id}")
            return []

        # Create knowledge records with provenance
        results: List[Tuple[SemanticKnowledgeRecord, EvidenceRecord]] = []
        for fact_data in extracted_facts:
            try:
                knowledge, evidence = await self._create_knowledge_with_provenance(
                    fact_data=fact_data,
                    user_id=user_id,
                    source_type=source_type,
                    source_integration=source_integration,
                    source_id=source_id,
                    raw_content=content,
                )
                results.append((knowledge, evidence))
            except Exception as e:
                logger.warning(f"Failed to create knowledge record: {e}")
                continue

        logger.info(f"Extracted {len(results)} facts from source {source_id}")
        return results

    async def _create_knowledge_with_provenance(
        self,
        fact_data: Dict[str, Any],
        user_id: str,
        source_type: str,
        source_integration: str,
        source_id: str,
        raw_content: str,
    ) -> Tuple[SemanticKnowledgeRecord, EvidenceRecord]:
        """Create SemanticKnowledge and Evidence records with provenance linking.

        Args:
            fact_data: Extracted fact data from LLM.
            user_id: Owner user ID.
            source_type: Category of the source.
            source_integration: Integration that provided the data.
            source_id: Unique identifier within the source system.
            raw_content: Original raw content for excerpt extraction.

        Returns:
            Tuple of (SemanticKnowledgeRecord, EvidenceRecord).
        """
        # Find supporting excerpt from raw content
        fact_text = fact_data.get("fact", "")
        excerpt = self._find_excerpt(raw_content, fact_text)

        # Create evidence record
        evidence_id = str(uuid4())
        evidence_urn = create_urn("evidence", user_id, evidence_id)
        evidence = EvidenceRecord(
            id=evidence_urn,
            user_id=user_id,
            source_type=source_type,
            source_integration=source_integration,
            source_id=source_id,
            extracted_text=excerpt,
            occurred_at=datetime.utcnow(),
            metadata={"fact": fact_text},
        )

        # Create knowledge record
        knowledge_id = str(uuid4())
        knowledge_urn = create_urn("semantic_knowledge", user_id, knowledge_id)

        # Generate embedding for the fact if LLM supports it
        embedding = None
        try:
            embedding = await self.llm.embed(fact_text)
        except Exception as e:
            logger.debug(f"Failed to generate embedding: {e}")

        knowledge = SemanticKnowledgeRecord(
            id=knowledge_urn,
            user_id=user_id,
            domain=fact_data.get("domain", "general"),
            topic=fact_data.get("topic", "unknown"),
            fact=fact_text,
            fact_type=fact_data.get("fact_type", "general"),
            confidence=min(max(fact_data.get("confidence", 0.5), 0.0), 1.0),
            source_type="extracted",
            is_verified=False,
            evidence=[RefLink(id=evidence_urn)],
            access_count=1,
            last_accessed_at=datetime.utcnow(),
            embedding=embedding,
        )

        return knowledge, evidence

    def _find_excerpt(
        self,
        content: str,
        fact: str,
        window_size: int = 200,
    ) -> str:
        """Find relevant excerpt that supports the fact using sliding window approach.

        Searches for keywords from the fact in the content and returns
        a window of text around the best match.

        Args:
            content: Full content to search in.
            fact: The fact statement to find support for.
            window_size: Size of the excerpt window in characters.

        Returns:
            Excerpt string from the content, or truncated content if no match found.
        """
        if not content or not fact:
            return content[:window_size] if content else ""

        # Extract keywords from fact (words longer than 3 chars)
        keywords = [
            word.lower()
            for word in re.findall(r"\b\w+\b", fact)
            if len(word) > 3 and word.lower() not in {"user", "the", "and", "for", "with", "from", "that", "this", "have", "has"}
        ]

        if not keywords:
            return content[:window_size]

        content_lower = content.lower()
        best_score = 0
        best_position = 0

        # Sliding window to find best match
        half_window = window_size // 2
        for i in range(0, len(content), 50):  # Step by 50 chars for efficiency
            window_start = max(0, i - half_window)
            window_end = min(len(content), i + half_window)
            window_text = content_lower[window_start:window_end]

            # Score based on keyword matches
            score = sum(1 for keyword in keywords if keyword in window_text)
            if score > best_score:
                best_score = score
                best_position = i

        if best_score == 0:
            # No keyword matches, return beginning of content
            return content[:window_size]

        # Extract window around best position
        start = max(0, best_position - half_window)
        end = min(len(content), best_position + half_window)

        # Adjust to word boundaries
        if start > 0:
            # Find next space after start
            space_pos = content.find(" ", start)
            if space_pos != -1 and space_pos < start + 20:
                start = space_pos + 1

        if end < len(content):
            # Find last space before end
            space_pos = content.rfind(" ", start, end)
            if space_pos != -1 and space_pos > end - 20:
                end = space_pos

        excerpt = content[start:end].strip()

        # Add ellipsis if truncated
        if start > 0:
            excerpt = "..." + excerpt
        if end < len(content):
            excerpt = excerpt + "..."

        return excerpt

    def _serialize_content(self, raw_data: Dict[str, Any]) -> str:
        """Serialize raw data to text content for LLM analysis.

        Args:
            raw_data: Raw data dictionary to serialize.

        Returns:
            Text representation of the data.
        """
        # Try common text fields first
        text_fields = ["content", "body", "text", "message", "description", "summary", "subject"]
        parts = []

        for field in text_fields:
            if field in raw_data and raw_data[field]:
                value = raw_data[field]
                if isinstance(value, str) and value.strip():
                    parts.append(f"{field}: {value}")
                elif isinstance(value, dict):
                    parts.append(f"{field}: {json.dumps(value)}")

        if parts:
            return "\n\n".join(parts)

        # Fall back to JSON serialization, but filter out empty values
        filtered_data = {
            k: v for k, v in raw_data.items()
            if v and (not isinstance(v, str) or v.strip())
        }
        if not filtered_data:
            return ""

        try:
            return json.dumps(filtered_data, indent=2, default=str)
        except Exception:
            return str(filtered_data) if filtered_data else ""

    def _parse_llm_response(self, response: str) -> List[Dict[str, Any]]:
        """Parse LLM response to extract fact dictionaries.

        Args:
            response: Raw LLM response string.

        Returns:
            List of fact dictionaries.
        """
        if not response:
            return []

        # Try to find JSON array in response
        response = response.strip()

        # Handle markdown code blocks
        if "```json" in response:
            match = re.search(r"```json\s*(.*?)\s*```", response, re.DOTALL)
            if match:
                response = match.group(1)
        elif "```" in response:
            match = re.search(r"```\s*(.*?)\s*```", response, re.DOTALL)
            if match:
                response = match.group(1)

        # Try to find array in response
        array_match = re.search(r"\[.*\]", response, re.DOTALL)
        if array_match:
            response = array_match.group(0)

        try:
            data = json.loads(response)
            if isinstance(data, list):
                return [
                    item for item in data
                    if isinstance(item, dict) and "fact" in item
                ]
            return []
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse LLM response as JSON: {response[:200]}...")
            return []

    async def process_artifacts(
        self,
        artifacts: List[Dict[str, Any]],
        user_id: str,
        source_type: str,
        source_integration: str,
    ) -> List[Tuple[SemanticKnowledgeRecord, EvidenceRecord]]:
        """Batch process multiple raw artifacts.

        Args:
            artifacts: List of raw artifact dictionaries with 'id' and data fields.
            user_id: Owner user ID.
            source_type: Category of the source.
            source_integration: Integration that provided the data.

        Returns:
            All extracted knowledge-evidence pairs.
        """
        all_results: List[Tuple[SemanticKnowledgeRecord, EvidenceRecord]] = []

        for artifact in artifacts:
            source_id = artifact.get("id") or artifact.get("source_id") or str(uuid4())
            try:
                results = await self.extract_from_raw(
                    raw_data=artifact,
                    user_id=user_id,
                    source_type=source_type,
                    source_integration=source_integration,
                    source_id=str(source_id),
                )

                # Check for similar existing knowledge and reinforce
                for knowledge, evidence in results:
                    if self.graph and self.graph.is_connected:
                        reinforced = await self._check_and_reinforce_knowledge(
                            knowledge=knowledge,
                            user_id=user_id,
                        )
                        if reinforced:
                            logger.debug(f"Reinforced existing knowledge for: {knowledge.fact[:50]}...")
                        else:
                            # Index new knowledge in graph (only if not reinforced)
                            await self._index_knowledge_in_graph(knowledge, user_id)

                    # Always add to results, whether reinforced or new
                    all_results.append((knowledge, evidence))

            except Exception as e:
                logger.error(f"Failed to process artifact {source_id}: {e}")
                continue

        logger.info(f"Processed {len(artifacts)} artifacts, extracted {len(all_results)} facts")
        return all_results

    async def _check_and_reinforce_knowledge(
        self,
        knowledge: SemanticKnowledgeRecord,
        user_id: str,
    ) -> bool:
        """Check for similar existing knowledge in Neo4j and reinforce if found.

        Args:
            knowledge: New knowledge record to check.
            user_id: Owner user ID.

        Returns:
            True if existing knowledge was reinforced, False otherwise.
        """
        if not self.graph or not knowledge.embedding:
            return False

        try:
            # Search for similar knowledge using vector similarity
            similar = await self.graph.semantic_search(
                embedding=knowledge.embedding,
                user_id=user_id,
                node_type="SemanticKnowledge",
                limit=3,
                score_threshold=0.85,  # High threshold for near-duplicates
                index_name="semantic_knowledge_embeddings",
            )

            for result in similar:
                # Check if domain and topic match
                if (
                    result.get("domain") == knowledge.domain
                    and result.get("topic") == knowledge.topic
                ):
                    # Reinforce existing knowledge
                    record_id = result.get("id")
                    if record_id:
                        # Increment access count and boost confidence
                        current_count = result.get("access_count", 0)
                        current_confidence = result.get("confidence", 0.5)

                        new_count = current_count + 1
                        # Boost confidence slightly with each reinforcement (max 0.99)
                        new_confidence = min(
                            current_confidence + (1 - current_confidence) * 0.1,
                            0.99,
                        )

                        update_query = """
                        MATCH (k:SemanticKnowledge {id: $id, user_id: $user_id})
                        SET k.access_count = $new_count,
                            k.confidence = $new_confidence,
                            k.last_accessed_at = datetime()
                        RETURN k
                        """
                        await self.graph.query(
                            update_query,
                            {
                                "id": record_id,
                                "user_id": user_id,
                                "new_count": new_count,
                                "new_confidence": new_confidence,
                            },
                        )
                        return True

        except Exception as e:
            logger.warning(f"Failed to check/reinforce knowledge: {e}")

        return False

    async def _index_knowledge_in_graph(
        self,
        knowledge: SemanticKnowledgeRecord,
        user_id: str,
    ) -> None:
        """Index new knowledge record in Neo4j graph.

        Args:
            knowledge: Knowledge record to index.
            user_id: Owner user ID.
        """
        if not self.graph:
            return

        try:
            properties = {
                "domain": knowledge.domain,
                "topic": knowledge.topic,
                "fact": knowledge.fact,
                "fact_type": knowledge.fact_type,
                "confidence": knowledge.confidence,
                "source_type": knowledge.source_type,
                "is_verified": knowledge.is_verified,
                "access_count": knowledge.access_count,
                "created_at": knowledge.created_at.isoformat() if knowledge.created_at else None,
            }

            await self.graph.index_record(
                record_id=knowledge.id,
                record_type="SemanticKnowledge",
                user_id=user_id,
                properties=properties,
                embedding=knowledge.embedding,
            )

        except Exception as e:
            logger.warning(f"Failed to index knowledge in graph: {e}")
