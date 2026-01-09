# Graph Module

Neo4j knowledge graph integration for semantic search and relationships.

## Quick Reference

- **Primary files**: `service.py`, `queries.py`
- **Depends on**: `memory/schemas/`, `storage/`
- **Used by**: `extractors/`, `query/`, `api/v1/`
- **Test location**: `tests/test_graph/`

## Key Patterns

- Async Neo4j driver with connection pooling
- Canonical records become graph nodes
- Vector embeddings stored on nodes for similarity search
- Pre-defined Cypher query templates in `queries.py`
- User isolation via `user_id` property on all nodes

## Entry Points

- `Neo4jService` - Main service class
- `WHO_IS_QUERY` - Find person by name
- `HOW_DO_I_KNOW_QUERY` - Find relationship path
- `FIND_CONNECTIONS_QUERY` - Discover related entities
- `ENTITY_HISTORY_QUERY` - Get entity timeline

## Common Tasks

### Index a canonical record
```python
from backend.graph import Neo4jService

graph = Neo4jService()
await graph.index_record(record, embedding_vector)
```

### Query for similar entities
```python
results = await graph.vector_search(
    user_id=user_id,
    query_embedding=embedding,
    limit=10,
)
```

### Execute custom Cypher
```python
results = await graph.execute_query(
    query="MATCH (p:Person {user_id: $user_id}) RETURN p",
    params={"user_id": str(user_id)},
)
```

## Pitfalls

- Always include `user_id` in queries for data isolation
- Vector search requires embeddings to be indexed first
- Connection is lazy - first query may be slow
- Use parameterized queries to prevent injection

## Related

- `../memory/schemas/AGENTS.md` - Record types that become nodes
- `../storage/AGENTS.md` - Source of canonical records
- `../query/AGENTS.md` - Uses graph for RAG retrieval
- `README.md` - Detailed query documentation
