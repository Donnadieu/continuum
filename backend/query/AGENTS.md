# Query Module

RAG retrieval orchestration for evidence-backed query responses.

## Quick Reference

- **Primary files**: `retriever.py`
- **Depends on**: `agents/`, `graph/`, `storage/`
- **Used by**: `api/v1/chat.py`
- **Test location**: `tests/query/`

## Key Patterns

- All responses MUST include citations to source evidence
- Query understanding uses structured LLM output (JSON)
- Evidence retrieval combines graph traversal + vector similarity
- Never generate claims without supporting evidence
- Confidence scores aggregate from underlying evidence

## Entry Points

- `RetrievalOrchestrator` - Main query processing class
- `QueryResult` - Dataclass with answer, citations, confidence
- `Citation` - Source reference with excerpt, type, confidence

## Common Tasks

### Answer a user query
```python
from backend.query import RetrievalOrchestrator

orchestrator = RetrievalOrchestrator(
    llm_provider=llm,
    graph_service=graph,
    storage_service=storage,
)
result = await orchestrator.query(user_id, "Who is John Smith?")
print(result.answer)
print(result.citations)  # List of Citation objects
print(result.confidence)  # 0.0-1.0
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

## Related

- `../graph/AGENTS.md` - Graph queries for evidence retrieval
- `../agents/AGENTS.md` - LLM provider for response generation
- `../api/v1/AGENTS.md` - Chat endpoint uses orchestrator
