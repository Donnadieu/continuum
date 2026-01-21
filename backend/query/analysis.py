"""Query analysis module for understanding user intent.

Provides query analysis functionality:
- Extracting structured information from natural language queries
- Identifying query types, entities, relationships, and time context
- Determining if semantic search is needed
"""

import json
import structlog
from typing import Any, Dict

from backend.agents.llm_provider import LLMProvider

logger = structlog.get_logger(__name__)


# ==============================================================================
# Prompts
# ==============================================================================


QUERY_UNDERSTANDING_PROMPT = """You are a query analysis system for a personal knowledge graph.
Analyze the user's query and extract structured information about their intent.

Given the query, identify:
1. query_type: One of "who_is", "what_is", "when", "where", "how", "relationship", "event", "general"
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

    Uses LLM to extract structured information from queries including:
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

        Args:
            query: The natural language query

        Returns:
            Dictionary with query analysis results including:
            - query_type: Type of query (who_is, what_is, when, where, how, relationship, event, general)
            - entities: List of entity names mentioned
            - relationships: List of relationship types being asked about
            - time_context: Any temporal references
            - needs_semantic_search: Whether vector search is needed
        """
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
