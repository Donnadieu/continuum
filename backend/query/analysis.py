"""Query analysis module for understanding user intent.

Provides query analysis functionality:
- Extracting structured information from natural language queries
- Identifying query types, entities, relationships, and time context
- Determining if semantic search is needed
- Detecting special intents like greetings and self-referential queries
"""

import json
import re
import structlog
from typing import Any, Dict

from backend.agents.llm_provider import LLMProvider

logger = structlog.get_logger(__name__)


# ==============================================================================
# Self-Referential Query Detection
# ==============================================================================

# Patterns that indicate the user is asking about themselves
# Pre-compiled at module load time for performance
_SELF_REFERENTIAL_PATTERNS = [
    r"^\s*who\s+am\s+i\s*\??$",
    r"^\s*tell\s+me\s+about\s+myself\s*\??$",
    r"^\s*what\s+do\s+you\s+know\s+about\s+me\s*\??$",
    r"^\s*what\s+do\s+you\s+know\s+about\s+myself\s*\??$",
    r"^\s*describe\s+me\s*\??$",
    r"^\s*who\s+do\s+you\s+think\s+i\s+am\s*\??$",
    r"^\s*what\s+can\s+you\s+tell\s+me\s+about\s+myself\s*\??$",
    r"^\s*what\s+information\s+do\s+you\s+have\s+about\s+me\s*\??$",
    r"^\s*what\s+am\s+i\s+like\s*\??$",
    r"^\s*summarize\s+what\s+you\s+know\s+about\s+me\s*\??$",
]

SELF_REFERENTIAL_COMPILED = [re.compile(p, re.IGNORECASE) for p in _SELF_REFERENTIAL_PATTERNS]

# Greeting patterns
_GREETING_PATTERNS = [
    r"^\s*(hi|hello|hey|howdy|greetings|yo|sup|what'?s\s*up|hiya)\s*[!.,]?\s*$",
    r"^\s*good\s+(morning|afternoon|evening|day)\s*[!.,]?\s*$",
    r"^\s*(hi|hello|hey)[\s,]+there\s*[!.,]?\s*$",
]

GREETING_COMPILED = [re.compile(p, re.IGNORECASE) for p in _GREETING_PATTERNS]


def is_self_referential_query(query: str) -> bool:
    """Check if a query is asking about the user themselves.

    Detects patterns like:
    - "who am I?"
    - "tell me about myself"
    - "what do you know about me?"

    Args:
        query: The user's query string

    Returns:
        True if the query is self-referential, False otherwise
    """
    query_lower = query.lower().strip()
    for pattern in SELF_REFERENTIAL_COMPILED:
        if pattern.match(query_lower):
            return True
    return False


def is_greeting(query: str) -> bool:
    """Check if a query is a greeting.

    Detects patterns like:
    - "hi", "hello", "hey"
    - "good morning", "good afternoon"
    - "hi there"

    Args:
        query: The user's query string

    Returns:
        True if the query is a greeting, False otherwise
    """
    query_stripped = query.strip()
    for pattern in GREETING_COMPILED:
        if pattern.match(query_stripped):
            return True
    return False


# ==============================================================================
# Prompts
# ==============================================================================


QUERY_UNDERSTANDING_PROMPT = """You are a query analysis system for a personal knowledge graph.
Analyze the user's query and extract structured information about their intent.

Given the query, identify:
1. query_type: One of "who_is", "how_do_i_know", "what_is", "when", "where", "how", "relationship", "event", "general"
   - "who_is": Asking about a person (e.g., "Who is Sarah?", "Tell me about John", "What do you know about Mike?")
   - "how_do_i_know": Asking about relationship/connection to a person (e.g., "How do I know Sarah?", "Where did I meet John?")
   - "relationship": Asking about relationships between entities
   - "event": Asking about events or meetings
   - "general": Other queries that don't fit above categories
2. entities: Names of people, places, or things mentioned
3. relationships: Any relationships being asked about (e.g., "works with", "is friends with")
4. time_context: Any temporal references (e.g., "last week", "in 2023")
5. needs_semantic_search: Whether the query requires semantic/vector search (true/false)

Respond with valid JSON only, no other text:
{{
  "query_type": "string",
  "entities": ["list of entity names"],
  "relationships": ["list of relationship types"],
  "time_context": "string or null",
  "needs_semantic_search": boolean
}}

User query: {query}"""


# ==============================================================================
# Query Analyzer
# ==============================================================================


class QueryAnalyzer:
    """Analyzes natural language queries to understand intent.

    Uses pattern matching for common query types (greetings, self-referential)
    and LLM for more complex queries. Extracts:
    - Query type classification
    - Entity extraction
    - Relationship identification
    - Temporal context extraction
    """

    def __init__(self, llm: LLMProvider):
        """Initialize the query analyzer.

        Args:
            llm: LLM provider for query analysis.
        """
        self._llm = llm

    async def analyze(self, query: str) -> Dict[str, Any]:
        """Analyze a query to understand its intent and extract key information.

        Uses fast pattern matching for greetings and self-referential queries,
        then falls back to LLM for more complex query analysis.

        Args:
            query: The natural language query

        Returns:
            Dictionary with query analysis results including:
            - query_type: Type of query (greeting, self_referential, who_is, how_do_i_know,
                          what_is, when, where, how, relationship, event, general)
            - entities: List of entity names mentioned
            - relationships: List of relationship types being asked about
            - time_context: Any temporal references
            - needs_semantic_search: Whether vector search is needed
        """
        # Fast path: Check for greetings (no LLM call needed)
        if is_greeting(query):
            logger.debug("query_classified_as_greeting", query=query)
            return {
                "query_type": "greeting",
                "entities": [],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": False,
            }

        # Fast path: Check for self-referential queries (no LLM call needed)
        if is_self_referential_query(query):
            logger.debug("query_classified_as_self_referential", query=query)
            return {
                "query_type": "self_referential",
                "entities": [],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": False,
            }

        # Use LLM for complex query analysis
        prompt = QUERY_UNDERSTANDING_PROMPT.format(query=query)

        try:
            response = await self._llm.generate(
                prompt=prompt,
                temperature=0.1,  # Low temperature for consistent structured output
                max_tokens=500,
            )

            # Parse JSON response - strip markdown code blocks if present
            response = response.strip()
            if response.startswith("```"):
                lines = response.split("\n")
                # Remove first line and last line if it's a code block marker
                if lines[-1].strip() == "```":
                    response = "\n".join(lines[1:-1])
                else:
                    response = "\n".join(lines[1:])
                response = response.strip()

            analysis = json.loads(response)
            logger.debug("query_analysis_complete", query_type=analysis.get("query_type"), entities=analysis.get("entities"))
            return analysis

        except (json.JSONDecodeError, Exception) as e:
            logger.warning("failed_to_parse_query_analysis", error=str(e))
            # Return default analysis on failure
            return {
                "query_type": "general",
                "entities": [],
                "relationships": [],
                "time_context": None,
                "needs_semantic_search": True,
            }


def get_default_analysis() -> Dict[str, Any]:
    """Return default query analysis for fallback scenarios.

    Returns:
        Dictionary with default analysis values.
    """
    return {
        "query_type": "general",
        "entities": [],
        "relationships": [],
        "time_context": None,
        "needs_semantic_search": True,
    }
