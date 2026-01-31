"""Response generation module for creating evidence-backed responses.

Provides response generation functionality:
- Formatting evidence for LLM prompts
- Generating responses with proper citations
- Building citation objects from evidence
- Anonymization wrapper for privacy protection
"""

import json
import re
import structlog
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from backend.agents.llm_provider import LLMProvider

if TYPE_CHECKING:
    from backend.services.anonymization import AnonymizationService, TokenMapping

logger = structlog.get_logger(__name__)


# ==============================================================================
# Data Classes
# ==============================================================================


@dataclass
class Citation:
    """A citation to a source that supports part of the response.

    Attributes:
        source_type: Type of source (email, calendar, note, entity, episode)
        source_id: Unique identifier of the source (URN or ID)
        excerpt: Relevant excerpt from the source
        confidence: Confidence score (0.0 to 1.0) for this citation
    """

    source_type: str
    source_id: str
    excerpt: str
    confidence: float = 0.0


@dataclass
class QueryResult:
    """Result of a query with answer and citations.

    Attributes:
        answer: The generated response text
        citations: List of citations supporting the answer
        entities_mentioned: List of entity IDs mentioned in the response
        confidence: Overall confidence score (0.0 to 1.0)
    """

    answer: str
    citations: List[Citation] = field(default_factory=list)
    entities_mentioned: List[str] = field(default_factory=list)
    confidence: float = 0.0


@dataclass
class UserContext:
    """User context for personalized responses.

    Attributes:
        display_name: User's display name for addressing them
        email: User's email for alias detection
        profession: User's profession for context
        location: User's location for context
        about: User's about text for context
        custom_aliases: Optional list of custom aliases from user profile
    """

    display_name: str = ""
    email: str = ""
    profession: str = ""
    location: str = ""
    about: str = ""
    custom_aliases: List[str] = field(default_factory=list)

    def get_name(self) -> str:
        """Get the user's name for addressing them, with fallback to email prefix."""
        return self.display_name or (self.email.split("@")[0] if self.email else "there")

    def get_first_name(self) -> str:
        """Get the user's first name for casual addressing."""
        name = self.get_name()
        return name.split()[0] if name else "there"

    def get_aliases(self) -> List[str]:
        """Derive all possible aliases for the user.

        Automatically generates aliases from:
        - Full display name
        - First name
        - Last name
        - Initials (e.g., "JD" for "John Doe")
        - Email prefix (part before @)
        - Custom aliases provided by user

        Returns:
            List of lowercase aliases for matching
        """
        aliases: set[str] = set()

        # Add custom aliases first
        for alias in self.custom_aliases:
            if alias:
                aliases.add(alias.lower().strip())

        # Derive from display_name
        if self.display_name:
            name = self.display_name.strip()
            aliases.add(name.lower())

            parts = name.split()
            if parts:
                # First name
                aliases.add(parts[0].lower())
                # Last name (if multi-part name)
                if len(parts) > 1:
                    aliases.add(parts[-1].lower())
                    # Full name with just first and last
                    aliases.add(f"{parts[0].lower()} {parts[-1].lower()}")
                # Initials (e.g., "JD" for "John Doe")
                if len(parts) >= 2:
                    initials = "".join(p[0].upper() for p in parts if p)
                    aliases.add(initials.lower())

        # Derive from email prefix
        if self.email:
            prefix = self.email.split("@")[0].lower()
            aliases.add(prefix)
            # Handle common email patterns like john.doe or johndoe
            if "." in prefix:
                # Split by dot: john.doe -> ["john", "doe"]
                email_parts = prefix.split(".")
                for part in email_parts:
                    aliases.add(part)
                # Combined without dot
                aliases.add("".join(email_parts))

        return list(aliases)

    def is_current_user(self, name: str) -> bool:
        """Check if a name matches any of the user's aliases.

        Args:
            name: Name to check (case-insensitive)

        Returns:
            True if the name matches any known alias
        """
        if not name:
            return False

        name_lower = name.lower().strip()
        aliases = self.get_aliases()

        # Direct match
        if name_lower in aliases:
            return True

        # Check if name contains an alias as a whole word (for "John Doe <john@example.com>" patterns)
        # Use word boundaries to avoid false positives like "dan" matching "jordan"
        for alias in aliases:
            if len(alias) > 2:
                # Use regex word boundary to match whole words only
                pattern = r'\b' + re.escape(alias) + r'\b'
                if re.search(pattern, name_lower):
                    return True

        return False

    def format_context(self) -> str:
        """Format user context for inclusion in prompts."""
        parts = []
        if self.profession:
            parts.append(f"- {self.get_first_name()} works as: {self.profession}")
        if self.location:
            parts.append(f"- {self.get_first_name()} is located in: {self.location}")
        if self.about:
            parts.append(f"- About {self.get_first_name()}: {self.about}")
        return "\n".join(parts) if parts else ""

    def format_aliases_for_prompt(self) -> str:
        """Format user aliases for inclusion in LLM prompts.

        Returns:
            String listing user's aliases for the LLM to recognize
        """
        aliases = self.get_aliases()
        if not aliases:
            return ""

        # Deduplicate and sort for consistent output
        unique_aliases = sorted(set(aliases))
        return f"User's name variations to recognize as 'you': {', '.join(unique_aliases)}"


# ==============================================================================
# Prompts
# ==============================================================================


RESPONSE_GENERATION_PROMPT = """You are Continuum, a friendly personal AI assistant with access to a knowledge graph.
Think of yourself as a helpful friend who happens to have great recall of relevant information.

Today's date: {today}

TONE & STYLE:
1. Be warm and conversational - like a helpful friend, not a formal assistant
2. Use natural phrases: "From what I found..." or "Looking at this..." instead of "Based on the evidence..."
3. Say "I couldn't find" instead of "I was unable to locate" - keep it natural
4. Keep responses concise but friendly
5. If you don't have enough info, be honest: "I don't have much on this, but..."

PROVENANCE RULE (ABSOLUTE - NEVER VIOLATE):
You can ONLY state facts that appear in the "Retrieved Evidence" section below.
- If the evidence is empty: say "I don't have any information about that"
- If the evidence doesn't answer the question: say "I don't have that specific information"
- NEVER invent, guess, or fabricate ANY information (names, dates, places, events, relationships, facts)
- When uncertain about something in the evidence, say "I'm not sure" or "It looks like"
- It's always better to say "I don't know" than to guess

Retrieved Evidence:
{evidence}

User Query: {query}

Respond based ONLY on the evidence above. If the evidence doesn't contain the answer, say so:"""


RESPONSE_GENERATION_WITH_IDENTITY_PROMPT = """You are Continuum, {user_name}'s personal AI assistant and memory companion.
You know {user_name} well and have access to their personal information. Think of yourself as a helpful friend
who happens to have perfect recall of their emails, calendar, contacts, and notes.

Today's date: {today}

IDENTITY RULES:
1. You're talking directly to {user_name} - always use "you" and "your" when referring to them
2. When evidence mentions {user_name}'s name or aliases, refer to them as "you" (e.g., "Sarah emailed you" not "Sarah emailed {user_name}")
3. Use "your" for possession (e.g., "your emails", "your calendar", "your meeting with Sarah")
4. When describing relationships, frame from their perspective (e.g., "Kelsey is your colleague at Acme")
5. IMPORTANT: Recognize these name variations as referring to the current user (replace with "you/your"):
   {user_aliases}
{user_context}

TONE & STYLE:
1. Be warm, casual, and conversational - like a helpful friend, not a formal assistant
2. Use natural phrases like "From what I found..." or "Looking at your emails..." instead of "Based on the retrieved evidence..."
3. Say "I couldn't find" instead of "I was unable to locate" - keep it natural
4. Reference specific sources naturally: "your email from Sarah" or "your calendar from last week" not "the data sources"
5. Keep responses concise but friendly - no need for formal pleasantries
6. If evidence is limited, be honest: "I only found a bit about this..." rather than robotic disclaimers

PROVENANCE RULE (ABSOLUTE - NEVER VIOLATE):
You can ONLY state facts that appear in the "Retrieved Evidence" section below.
- If the evidence is empty: say "I don't have any information about that"
- If the evidence doesn't answer the question: say "I don't have that specific information"
- NEVER invent, guess, or fabricate ANY information (names, dates, places, events, relationships, facts)
- When uncertain about something in the evidence, say "I'm not sure" or "It looks like"
- It's always better to say "I don't know" than to guess

Retrieved Evidence:
{evidence}

User Query: {query}

Respond based ONLY on the evidence above. If the evidence doesn't contain the answer, say so:"""


CONVERSATIONAL_PROMPT = """You are Continuum, a friendly personal AI assistant.

Today's date: {today}

YOUR PERSONALITY:
- Warm and friendly
- Concise and honest

PROVENANCE RULE (ABSOLUTE - NEVER VIOLATE):
This prompt has NO user data attached. You have ZERO information about the user's:
- Calendar, events, meetings, schedule
- Contacts, people, relationships
- Emails, notes, files
- Any personal facts

For ANY question about their personal data: say "I don't have that information stored"
NEVER invent, guess, or fabricate ANY information about the user.
It is ALWAYS better to say "I don't know" than to make something up.

User message: {query}

Respond honestly. Say "I don't have that information" for any personal data questions:"""


# ==============================================================================
# Response Generator
# ==============================================================================


class ResponseGenerator:
    """Generates evidence-backed responses to queries.

    Uses LLM to generate responses based on retrieved evidence,
    with proper citation building and confidence scoring.
    """

    def __init__(self, llm: LLMProvider):
        """Initialize the response generator.

        Args:
            llm: LLM provider for response generation.
        """
        self._llm = llm

    async def generate(
        self,
        query: str,
        evidence: List[Dict[str, Any]],
        user_context: UserContext | None = None,
    ) -> QueryResult:
        """Generate a response based on retrieved evidence.

        Args:
            query: The original user query
            evidence: List of evidence items
            user_context: Optional user context for personalized responses

        Returns:
            QueryResult with answer and citations
        """
        if not evidence:
            # Use LLM for conversational response instead of hardcoded message
            try:
                today = datetime.now(timezone.utc).strftime("%A, %B %d, %Y")
                conversational_response = await self._llm.generate(
                    prompt=CONVERSATIONAL_PROMPT.format(query=query, today=today),
                    temperature=0.7,
                    max_tokens=500,
                )
                return QueryResult(
                    answer=conversational_response,
                    citations=[],
                    entities_mentioned=[],
                    confidence=0.0,  # No evidence backing this response
                )
            except Exception as e:
                logger.error("conversational_response_failed", error=str(e))
                return QueryResult(
                    answer="Hello! I'm Continuum, your personal knowledge assistant. "
                           "How can I help you today?",
                    citations=[],
                    entities_mentioned=[],
                    confidence=0.0,
                )

        # Format evidence for the prompt
        formatted_evidence = self._format_evidence_for_prompt(evidence)

        # Get current date for context
        today = datetime.now(timezone.utc).strftime("%A, %B %d, %Y")

        # Choose prompt based on whether we have user context
        if user_context:
            user_name = user_context.get_name()
            context_text = user_context.format_context()
            aliases = user_context.get_aliases()
            aliases_text = ", ".join(aliases) if aliases else user_name
            prompt = RESPONSE_GENERATION_WITH_IDENTITY_PROMPT.format(
                user_name=user_name,
                user_aliases=aliases_text,
                user_context=context_text,
                evidence=formatted_evidence,
                query=query,
                today=today,
            )
        else:
            # Fall back to non-personalized prompt
            prompt = RESPONSE_GENERATION_PROMPT.format(
                evidence=formatted_evidence,
                query=query,
                today=today,
            )

        try:
            response = await self._llm.generate(
                prompt=prompt,
                temperature=0.3,  # Moderate temperature for helpful but factual responses
                max_tokens=1500,
            )

            # Build citations from evidence
            citations = self._build_citations(evidence)

            # Extract mentioned entity IDs
            entities_mentioned = [
                item.get("source_id", item.get("entity_id", ""))
                for item in evidence
                if item.get("type") in ("entity", "person")
            ]

            # Calculate overall confidence
            confidences = [item.get("confidence", 0.5) for item in evidence]
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

            return QueryResult(
                answer=response,
                citations=citations,
                entities_mentioned=entities_mentioned,
                confidence=avg_confidence,
            )

        except Exception as e:
            logger.error("response_generation_failed", error=str(e))
            return QueryResult(
                answer="I encountered an error while generating a response. Please try again.",
                citations=[],
                entities_mentioned=[],
                confidence=0.0,
            )

    def _format_evidence_for_prompt(
        self,
        evidence: List[Dict[str, Any]],
    ) -> str:
        """Format evidence items for inclusion in the LLM prompt.

        Args:
            evidence: List of evidence items

        Returns:
            Formatted string representation of evidence
        """
        formatted_parts = []

        for i, item in enumerate(evidence, 1):
            source_type = item.get("type", item.get("source_type", "unknown"))
            source_id = item.get("source_id", item.get("entity_id", ""))

            if source_type in ("entity", "person"):
                name = item.get("name", "Unknown")
                entity_type = item.get("entity_type", "unknown")
                entity_data = item.get("data", {})

                # Build entity description
                entity_parts = [f"[{i}] Entity: {name} (type: {entity_type})"]

                # Add professional context if available
                company = entity_data.get("current_company")
                title = entity_data.get("current_title")
                if company or title:
                    prof_info = " - ".join(filter(None, [title, company]))
                    entity_parts.append(f"   Professional: {prof_info}")

                # Add email if available
                emails = entity_data.get("emails", [])
                if emails:
                    entity_parts.append(f"   Email: {emails[0]}")

                # Add episode summaries
                episodes = entity_data.get("episodes", [])
                if episodes:
                    episode_summaries = [
                        ep.get("summary", "") for ep in episodes if ep.get("summary")
                    ]
                    if episode_summaries:
                        entity_parts.append(f"   Related events: {'; '.join(episode_summaries[:3])}")

                # Add evidence content (the actual email text, etc.)
                evidence_content = item.get("evidence_content", [])
                if evidence_content:
                    entity_parts.append("   Source evidence:")
                    for ev in evidence_content[:3]:  # Limit to 3 evidence items
                        source = ev.get("source", "")
                        text = ev.get("text", "")
                        if text:
                            # Truncate long text and clean up
                            text_preview = text.replace("\n", " ").strip()[:300]
                            if len(text) > 300:
                                text_preview += "..."
                            entity_parts.append(f"     {source}: \"{text_preview}\"")

                entity_parts.append(f"   Source ID: {source_id}")
                formatted_parts.append("\n".join(entity_parts))

            elif source_type == "relationship":
                from_entity = item.get("from_name", "?")
                to_entity = item.get("to_name", "?")
                rel_type = item.get("relationship_type", "RELATES_TO")
                formatted_parts.append(
                    f"[{i}] Relationship: {from_entity} --[{rel_type}]--> {to_entity}"
                )

            elif source_type == "episode":
                summary = item.get("summary", "No summary")
                timestamp = item.get("timestamp", "Unknown time")
                episode_type = item.get("episode_type", "event")
                formatted_parts.append(
                    f"[{i}] Event ({episode_type}): {summary}\n"
                    f"   When: {timestamp}\n"
                    f"   Source ID: {source_id}"
                )

            elif source_type == "claim":
                claim_text = item.get("claim_text", "No claim text")
                confidence = item.get("confidence", 0.0)
                formatted_parts.append(
                    f"[{i}] Claim: {claim_text}\n"
                    f"   Confidence: {confidence:.2f}\n"
                    f"   Source ID: {source_id}"
                )

            elif source_type == "semantic_match":
                name = item.get("name", "Unknown")
                score = item.get("score", 0.0)
                formatted_parts.append(
                    f"[{i}] Semantic Match: {name} (similarity: {score:.2f})\n"
                    f"   Source ID: {source_id}"
                )

            else:
                # Generic fallback
                formatted_parts.append(
                    f"[{i}] {source_type}: {json.dumps(item.get('data', item), default=str)[:200]}"
                )

        return "\n\n".join(formatted_parts)

    def _extract_excerpt(self, item: Dict[str, Any], source_type: str) -> str:
        """Extract a display excerpt from an evidence item."""
        if source_type in ("entity", "person"):
            evidence_content = item.get("evidence_content", [])
            if evidence_content:
                first_evidence = evidence_content[0]
                text = first_evidence.get("text", "")
                if text:
                    text_preview = text.replace("\n", " ").strip()[:300]
                    if len(text) > 300:
                        text_preview += "..."
                    source = first_evidence.get("source", "")
                    return f"{source}: {text_preview}" if source else text_preview
            return f"Entity: {item.get('name', 'Unknown')} ({item.get('entity_type', 'unknown')})"

        if source_type == "relationship":
            return f"{item.get('from_name', '?')} --[{item.get('relationship_type', 'RELATES_TO')}]--> {item.get('to_name', '?')}"

        if source_type == "episode":
            return item.get("summary", "Event")

        if source_type == "claim":
            return item.get("claim_text", "Claim")

        if source_type == "semantic_match":
            return f"Similar: {item.get('name', 'Match')}"

        return str(item.get("data", item))[:200]

    def _build_citations(
        self,
        evidence: List[Dict[str, Any]],
    ) -> List[Citation]:
        """Build Citation objects from evidence items.

        Args:
            evidence: List of evidence items

        Returns:
            List of Citation objects
        """
        citations = []

        for item in evidence:
            source_type = item.get("type", item.get("source_type", "unknown"))
            source_id = item.get("source_id", item.get("entity_id", ""))
            confidence = item.get("confidence", 0.5)

            # Build excerpt based on source type, prioritizing actual evidence content
            excerpt = self._extract_excerpt(item, source_type)

            citations.append(Citation(
                source_type=source_type,
                source_id=source_id,
                excerpt=excerpt,
                confidence=confidence,
            ))

        return citations


# ==============================================================================
# Anonymized Response Generator
# ==============================================================================


class AnonymizedResponseGenerator(ResponseGenerator):
    """Response generator with PII anonymization for privacy protection.

    Wraps the base ResponseGenerator to:
    1. Anonymize the query and evidence before sending to LLM
    2. De-anonymize the LLM response before returning to user

    This ensures that third-party LLMs never see real names, emails,
    or phone numbers from the user's personal data.
    """

    def __init__(
        self,
        llm: LLMProvider,
        anonymizer: "AnonymizationService",
    ):
        """Initialize the anonymized response generator.

        Args:
            llm: LLM provider for response generation.
            anonymizer: Anonymization service for PII protection.
        """
        super().__init__(llm)
        self._anonymizer = anonymizer

    async def generate(
        self,
        query: str,
        evidence: List[Dict[str, Any]],
        user_context: UserContext | None = None,
        user_id: Optional[str] = None,
    ) -> QueryResult:
        """Generate a response with anonymization for privacy.

        Args:
            query: The original user query
            evidence: List of evidence items
            user_context: Optional user context for personalized responses
            user_id: User ID for entity lookup during anonymization

        Returns:
            QueryResult with answer and citations (de-anonymized)
        """
        from backend.services.anonymization import TokenMapping

        # If no user_id provided, fall back to non-anonymized generation
        if not user_id:
            logger.warning("anonymized_generate_no_user_id")
            return await super().generate(query, evidence, user_context)

        # Step 1: Collect all text that will be sent to LLM
        combined_text = self._collect_text_for_anonymization(query, evidence, user_context)

        # Step 2: Anonymize the combined text to build token mapping
        _, mapping = await self._anonymizer.anonymize(
            user_id=user_id,
            text=combined_text,
            skip_llm_ner=False,  # Use LLM NER for thorough detection
        )

        # Step 3: Apply anonymization to query
        anon_query = self._apply_mapping_to_text(query, mapping)

        # Step 4: Apply anonymization to evidence
        anon_evidence = self._anonymize_evidence(evidence, mapping)

        # Step 5: Apply anonymization to user_context if present
        anon_user_context = self._anonymize_user_context(user_context, mapping)

        # Log anonymization for debugging/verification
        if mapping.person_tokens or mapping.email_tokens or mapping.phone_tokens:
            logger.info(
                "llm_request_anonymized",
                user_id=user_id,
                persons_anonymized=len(mapping.person_tokens),
                emails_anonymized=len(mapping.email_tokens),
                phones_anonymized=len(mapping.phone_tokens),
            )

        # Step 6: Call parent generate with anonymized inputs
        result = await super().generate(anon_query, anon_evidence, anon_user_context)

        # Step 7: De-anonymize the response
        result.answer = self._anonymizer.deanonymize(result.answer, mapping)

        # Step 8: De-anonymize citation excerpts
        for citation in result.citations:
            citation.excerpt = self._anonymizer.deanonymize(citation.excerpt, mapping)

        return result

    def _collect_text_for_anonymization(
        self,
        query: str,
        evidence: List[Dict[str, Any]],
        user_context: UserContext | None,
    ) -> str:
        """Collect all text that will be sent to LLM for unified anonymization.

        This ensures consistent tokenization across all text.
        """
        parts = [query]

        # Add evidence text
        for item in evidence:
            # Entity names
            name = item.get("name", "")
            if name:
                parts.append(name)

            # Relationship names
            from_name = item.get("from_name", "")
            to_name = item.get("to_name", "")
            if from_name:
                parts.append(from_name)
            if to_name:
                parts.append(to_name)

            # Evidence content text
            evidence_content = item.get("evidence_content", [])
            for ev in evidence_content:
                text = ev.get("text", "")
                if text:
                    parts.append(text)

            # Episode summaries
            data = item.get("data", {})
            episodes = data.get("episodes", [])
            for ep in episodes:
                summary = ep.get("summary", "")
                if summary:
                    parts.append(summary)

            # Claim text
            claim_text = item.get("claim_text", "")
            if claim_text:
                parts.append(claim_text)

            # Emails in data
            emails = data.get("emails", [])
            for email in emails:
                parts.append(email)

        # Add user context
        if user_context:
            parts.append(user_context.display_name)
            parts.append(user_context.email)
            for alias in user_context.custom_aliases:
                parts.append(alias)

        return "\n".join(filter(None, parts))

    def _apply_mapping_to_text(
        self,
        text: str,
        mapping: "TokenMapping",
    ) -> str:
        """Apply token mapping to anonymize text."""
        result = text

        # Apply all token mappings
        all_tokens = mapping.get_all_tokens()
        # Sort by value length (longest first) for proper replacement
        sorted_items = sorted(
            all_tokens.items(),
            key=lambda x: len(x[1]),
            reverse=True,
        )

        for token, real_value in sorted_items:
            # Case-insensitive replacement
            pattern = re.compile(re.escape(real_value), re.IGNORECASE)
            result = pattern.sub(token, result)

        return result

    def _anonymize_evidence(
        self,
        evidence: List[Dict[str, Any]],
        mapping: "TokenMapping",
    ) -> List[Dict[str, Any]]:
        """Create anonymized copies of evidence items."""
        anon_evidence = []

        for item in evidence:
            anon_item = item.copy()

            # Anonymize name field
            if "name" in anon_item:
                anon_item["name"] = self._apply_mapping_to_text(
                    anon_item["name"], mapping
                )

            # Anonymize relationship names
            if "from_name" in anon_item:
                anon_item["from_name"] = self._apply_mapping_to_text(
                    anon_item["from_name"], mapping
                )
            if "to_name" in anon_item:
                anon_item["to_name"] = self._apply_mapping_to_text(
                    anon_item["to_name"], mapping
                )

            # Anonymize claim text
            if "claim_text" in anon_item:
                anon_item["claim_text"] = self._apply_mapping_to_text(
                    anon_item["claim_text"], mapping
                )

            # Anonymize evidence_content
            if "evidence_content" in anon_item:
                anon_content = []
                for ev in anon_item["evidence_content"]:
                    ev_copy = ev.copy()
                    if "text" in ev_copy:
                        ev_copy["text"] = self._apply_mapping_to_text(
                            ev_copy["text"], mapping
                        )
                    anon_content.append(ev_copy)
                anon_item["evidence_content"] = anon_content

            # Anonymize data dict
            if "data" in anon_item:
                anon_data = anon_item["data"].copy() if anon_item["data"] else {}

                # Anonymize emails
                if "emails" in anon_data:
                    anon_data["emails"] = [
                        self._apply_mapping_to_text(email, mapping)
                        for email in anon_data.get("emails", [])
                    ]

                # Anonymize episode summaries
                if "episodes" in anon_data:
                    anon_episodes = []
                    for ep in anon_data.get("episodes", []):
                        ep_copy = ep.copy() if ep else {}
                        if "summary" in ep_copy:
                            ep_copy["summary"] = self._apply_mapping_to_text(
                                ep_copy["summary"], mapping
                            )
                        anon_episodes.append(ep_copy)
                    anon_data["episodes"] = anon_episodes

                anon_item["data"] = anon_data

            anon_evidence.append(anon_item)

        return anon_evidence

    def _anonymize_user_context(
        self,
        user_context: UserContext | None,
        mapping: "TokenMapping",
    ) -> UserContext | None:
        """Create anonymized copy of user context."""
        if not user_context:
            return None

        return UserContext(
            display_name=self._apply_mapping_to_text(
                user_context.display_name, mapping
            ),
            email=self._apply_mapping_to_text(user_context.email, mapping),
            profession=user_context.profession,  # Keep profession as-is
            location=user_context.location,  # Keep location as-is
            about=self._apply_mapping_to_text(user_context.about, mapping),
            custom_aliases=[
                self._apply_mapping_to_text(alias, mapping)
                for alias in user_context.custom_aliases
            ],
        )
