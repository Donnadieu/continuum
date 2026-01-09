"""Query module for evidence-backed retrieval and response generation.

Provides the RetrievalOrchestrator for answering user queries with
citations from the knowledge graph and memory records.
"""

from backend.query.retriever import (
    Citation,
    QueryResult,
    RetrievalOrchestrator,
)

__all__ = [
    "Citation",
    "QueryResult",
    "RetrievalOrchestrator",
]
