"""Query module for evidence-backed retrieval and response generation.

Provides the RetrievalOrchestrator for answering user queries with
citations from the knowledge graph and memory records.

Module structure:
- retriever.py: Main orchestrator class
- analysis.py: Query understanding and intent extraction
- evidence.py: Evidence retrieval coordination
- graph_queries.py: Neo4j graph query functions
- response.py: Response generation with citations
"""

from backend.query.retriever import (
    Citation,
    QueryResult,
    RetrievalOrchestrator,
)
from backend.query.analysis import QueryAnalyzer
from backend.query.evidence import EvidenceRetriever
from backend.query.response import ResponseGenerator

__all__ = [
    # Main orchestrator
    "RetrievalOrchestrator",
    # Data classes
    "Citation",
    "QueryResult",
    # Sub-components
    "QueryAnalyzer",
    "EvidenceRetriever",
    "ResponseGenerator",
]
