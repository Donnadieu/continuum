# Query Module

RAG retrieval orchestration for evidence-backed query responses.

## Quick Reference

- **Primary files**: `retriever.py` (orchestrator), `analysis.py`, `evidence.py`, `response.py`, `graph_queries.py`
- **Depends on**: `agents/`, `graph/`, `memory/`, `storage/`
- **Used by**: `api/v1/chat.py`
- **Test location**: `tests/query/`

## Module Structure

- `retriever.py` - RetrievalOrchestrator facade (orchestrates the query flow)
- `analysis.py` - QueryAnalyzer for understanding query intent
- `evidence.py` - EvidenceRetriever for coordinating evidence retrieval
- `graph_queries.py` - Neo4j query functions (entity lookup, relationships, episodes, claims)
- `response.py` - ResponseGenerator for generating cited responses; Citation and QueryResult dataclasses

## Key Patterns

- All responses MUST include citations to source evidence
- Query understanding uses structured LLM output (JSON)
- Evidence retrieval combines graph traversal + vector similarity
- Never generate claims without supporting evidence
- Confidence scores aggregate from underlying evidence
- Sub-components (QueryAnalyzer, EvidenceRetriever, ResponseGenerator) can be tested independently

## Entry Points

- `RetrievalOrchestrator` - Main query processing class
- `QueryResult` - Dataclass with answer, citations, confidence
- `Citation` - Source reference with excerpt, type, confidence
- `QueryAnalyzer` - For testing/extending query understanding
- `EvidenceRetriever` - For testing/extending evidence retrieval
- `ResponseGenerator` - For testing/extending response generation

## Common Tasks

### Answer a user query
```python
from backend.query import RetrievalOrchestrator

orchestrator = RetrievalOrchestrator(
    llm=llm,
    graph=graph,
    storage=storage,
    memory_service=memory_service,
)
result = await orchestrator.query(user_id, "Who is John Smith?")
print(result.answer)
print(result.citations)  # List of Citation objects
print(result.confidence)  # 0.0-1.0
```

### Use sub-components directly
```python
from backend.query import QueryAnalyzer, EvidenceRetriever, ResponseGenerator

# Analyze a query
analyzer = QueryAnalyzer(llm)
analysis = await analyzer.analyze("Who is John?")
# Returns: {"query_type": "who_is", "entities": ["John"], ...}

# Retrieve evidence
retriever = EvidenceRetriever(graph, memory_service, llm)
evidence = await retriever.retrieve(user_id, analysis, "Who is John?")

# Generate response
generator = ResponseGenerator(llm)
result = await generator.generate("Who is John?", evidence)
```

### Handle "Who is X?" queries
```python
# The orchestrator detects query patterns:
# - "Who is X?" -> entity lookup
# - "How do I know X?" -> relationship path finding
# - General queries -> vector search + RAG
```

## Pitfalls

- ALWAYS include citations - responses without evidence violate system design
- Query understanding prompt expects specific JSON schema - don't modify without updating parsing
- Vector search requires embeddings to be populated in graph
- Long queries may need chunking for LLM context limits
- graph_queries.py functions take Neo4jService as first arg - check graph.is_connected before calling

## Related

- `../graph/AGENTS.md` - Graph queries for evidence retrieval
- `../agents/AGENTS.md` - LLM provider for response generation
- `../memory/AGENTS.md` - MemoryService for semantic search
- `../api/v1/AGENTS.md` - Chat endpoint uses orchestrator
