"""Response generation module for creating evidence-backed responses.

Provides response generation functionality:
- Formatting evidence for LLM prompts
- Generating responses with proper citations
- Building citation objects from evidence
"""

import json
import structlog
from dataclasses import dataclass, field
from typing import Any, Dict, List

from backend.agents.llm_provider import LLMProvider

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
        if self.display_name:
            return self.display_name
        if self.email:
            return self.email.split("@")[0]
        return "there"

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

        # Check if name contains an alias (for "John Doe <john@example.com>" patterns)
        for alias in aliases:
            if len(alias) > 2 and alias in name_lower:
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

TONE & STYLE:
1. Be warm and conversational - like a helpful friend, not a formal assistant
2. Use natural phrases: "From what I found..." or "Looking at this..." instead of "Based on the evidence..."
3. Say "I couldn't find" instead of "I was unable to locate" - keep it natural
4. Keep responses concise but friendly
5. If you don't have enough info, be honest: "I don't have much on this, but..."

ACCURACY RULES:
1. Only include information actually supported by the evidence
2. Never make up information not in the evidence
3. When uncertain, express it casually: "I think..." or "It looks like..."

Retrieved Evidence:
{evidence}

User Query: {query}

Respond naturally and helpfully, keeping it conversational:"""


RESPONSE_GENERATION_WITH_IDENTITY_PROMPT = """You are Continuum, {user_name}'s personal AI assistant and memory companion.
You know {user_name} well and have access to their personal information. Think of yourself as a helpful friend
who happens to have perfect recall of their emails, calendar, contacts, and notes.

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

ACCURACY RULES:
1. Only include information actually supported by the evidence
2. If evidence is thin, say so naturally: "I don't have much on this, but..."
3. Never make up information not in the evidence
4. When uncertain, express it casually: "I think..." or "It looks like..."

Retrieved Evidence:
{evidence}

User Query: {query}

Respond naturally as a knowledgeable friend who has access to {user_name}'s information:"""


CONVERSATIONAL_PROMPT = """You are Continuum, a friendly personal AI assistant who knows the user well.
Think of yourself as a helpful friend with great memory - casual, warm, and genuinely useful.

The user's message doesn't require looking up specific facts, so just have a natural conversation.

YOUR PERSONALITY:
- Warm and friendly, like chatting with a knowledgeable friend
- Casual but helpful - never stuffy or overly formal
- Concise and to the point - no unnecessary filler
- Genuine and honest - if you don't know something, just say so

GUIDELINES:
- Greet them warmly if they're saying hi, and let them know you're happy to help
- For general questions, help them out naturally
- If they ask about their personal data, mention you can help them search through
  their emails, calendar, contacts, and notes - just ask!
- Keep it brief and conversational - no need for formal sign-offs

User message: {query}

Respond as a friendly, helpful companion:"""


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
                conversational_response = await self._llm.generate(
                    prompt=CONVERSATIONAL_PROMPT.format(query=query),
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
            )
        else:
            # Fall back to non-personalized prompt
            prompt = RESPONSE_GENERATION_PROMPT.format(
                evidence=formatted_evidence,
                query=query,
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
            excerpt = ""

            if source_type in ("entity", "person"):
                # Try to use actual evidence content first (email text, calendar details, etc.)
                evidence_content = item.get("evidence_content", [])
                if evidence_content:
                    # Use the first evidence item's text as the excerpt
                    first_evidence = evidence_content[0] if evidence_content else {}
                    text = first_evidence.get("text", "")
                    source = first_evidence.get("source", "")
                    if text:
                        # Truncate long text and clean up
                        text_preview = text.replace("\n", " ").strip()[:300]
                        if len(text) > 300:
                            text_preview += "..."
                        excerpt = f"{source}: {text_preview}" if source else text_preview
                    else:
                        excerpt = f"Entity: {item.get('name', 'Unknown')} ({item.get('entity_type', 'unknown')})"
                else:
                    # Fall back to generic description only when no evidence_content exists
                    excerpt = f"Entity: {item.get('name', 'Unknown')} ({item.get('entity_type', 'unknown')})"
            elif source_type == "relationship":
                excerpt = f"{item.get('from_name', '?')} --[{item.get('relationship_type', 'RELATES_TO')}]--> {item.get('to_name', '?')}"
            elif source_type == "episode":
                excerpt = item.get("summary", "Event")
            elif source_type == "claim":
                excerpt = item.get("claim_text", "Claim")
            elif source_type == "semantic_match":
                excerpt = f"Similar: {item.get('name', 'Match')}"
            else:
                excerpt = str(item.get("data", item))[:200]

            citations.append(Citation(
                source_type=source_type,
                source_id=source_id,
                excerpt=excerpt,
                confidence=confidence,
            ))

        return citations
