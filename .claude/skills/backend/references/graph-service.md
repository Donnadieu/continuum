# Graph Service for Continuum

**Read this file when:** Working with Neo4j, knowledge graph queries, vector
similarity search, or relationship traversal

This document covers the Neo4j graph service that enables semantic search and
relationship discovery in Continuum.

## Overview

The graph service:
- Stores canonical records as nodes
- Creates relationships between entities
- Supports vector similarity search via embeddings
- Provides Cypher query execution
- Enforces user isolation

## Neo4jService Class

```python
from backend.graph import Neo4jService

# Create service (uses env config)
graph = Neo4jService()

# Or with explicit config
graph = Neo4jService(
    uri="bolt://localhost:7687",
    user="neo4j",
    password="password",
)
```

## Core Operations

### Index a Record

Store a canonical record as a graph node:

```python
from backend.memory.schemas import ClaimRecord

claim = ClaimRecord(
    user_id="user123",
    claim_text="John works at Acme",
    confidence=0.9,
)

# Generate embedding
embedding = await llm.embed(claim.claim_text)

# Index in graph
await graph.index_record(claim, embedding)
```

### Vector Similarity Search

Find similar nodes by embedding:

```python
# Generate query embedding
query_embedding = await llm.embed("Who works at Acme?")

# Search for similar records
results = await graph.vector_search(
    user_id="user123",
    query_embedding=query_embedding,
    limit=10,
    min_score=0.7,  # Optional threshold
)

# Results contain nodes with similarity scores
for node, score in results:
    print(f"{node['claim_text']}: {score}")
```

### Create Relationships

Link entities together:

```python
await graph.create_relationship(
    source_urn="urn:continuum:person:user123:john",
    target_urn="urn:continuum:organization:user123:acme",
    relationship_type="WORKS_AT",
    properties={
        "start_date": "2024-01-01",
        "job_title": "Engineer",
    },
)
```

### Execute Custom Cypher

Run arbitrary Cypher queries:

```python
results = await graph.execute_query(
    query="""
    MATCH (p:Person {user_id: $user_id})-[:KNOWS]->(other:Person)
    RETURN p.name as person, collect(other.name) as connections
    """,
    params={"user_id": "user123"},
)
```

## Pre-defined Queries

### WHO_IS_QUERY

Find person by name:

```python
from backend.graph.queries import WHO_IS_QUERY

results = await graph.execute_query(
    WHO_IS_QUERY,
    {"user_id": "user123", "name": "John"},
)
```

### HOW_DO_I_KNOW_QUERY

Find relationship path between people:

```python
from backend.graph.queries import HOW_DO_I_KNOW_QUERY

results = await graph.execute_query(
    HOW_DO_I_KNOW_QUERY,
    {
        "user_id": "user123",
        "person1": "John",
        "person2": "Jane",
    },
)
```

### FIND_CONNECTIONS_QUERY

Discover related entities:

```python
from backend.graph.queries import FIND_CONNECTIONS_QUERY

results = await graph.execute_query(
    FIND_CONNECTIONS_QUERY,
    {"user_id": "user123", "entity_urn": "urn:..."},
)
```

### ENTITY_HISTORY_QUERY

Get entity timeline:

```python
from backend.graph.queries import ENTITY_HISTORY_QUERY

results = await graph.execute_query(
    ENTITY_HISTORY_QUERY,
    {"user_id": "user123", "entity_urn": "urn:..."},
)
```

## Node Labels

Records become nodes with labels matching their type:

| Record Type | Node Label |
|------------|------------|
| ClaimRecord | Claim |
| EvidenceRecord | Evidence |
| EpisodeRecord | Episode |
| PersonRecord | Person |
| OrganizationRecord | Organization |

## Index Setup

The service creates indexes on startup:

```python
async def setup_indexes(self):
    # Unique constraint on @id
    await self.execute_query("""
        CREATE CONSTRAINT IF NOT EXISTS
        FOR (n:CanonicalRecord)
        REQUIRE n.id IS UNIQUE
    """)

    # Vector index for similarity search
    await self.execute_query("""
        CREATE VECTOR INDEX IF NOT EXISTS
        FOR (n:CanonicalRecord) ON n.embedding
        OPTIONS {
            indexConfig: {
                `vector.dimensions`: 1536,
                `vector.similarity_function`: 'cosine'
            }
        }
    """)

    # User isolation index
    await self.execute_query("""
        CREATE INDEX IF NOT EXISTS
        FOR (n:CanonicalRecord) ON n.user_id
    """)
```

## User Isolation

**Always include user_id in queries:**

```python
# GOOD - includes user_id
results = await graph.execute_query(
    "MATCH (p:Person {user_id: $user_id}) RETURN p",
    {"user_id": "user123"},
)

# BAD - no user isolation
results = await graph.execute_query(
    "MATCH (p:Person) RETURN p",  # Returns ALL users' data!
    {},
)
```

## Connection Management

The service uses async connection pooling:

```python
class Neo4jService:
    def __init__(self, uri=None, user=None, password=None):
        self._driver = None
        self._uri = uri or os.getenv("NEO4J_URI")
        self._user = user or os.getenv("NEO4J_USER")
        self._password = password or os.getenv("NEO4J_PASSWORD")

    @property
    async def driver(self):
        if self._driver is None:
            self._driver = AsyncGraphDatabase.driver(
                self._uri,
                auth=(self._user, self._password),
            )
        return self._driver

    async def close(self):
        if self._driver:
            await self._driver.close()
            self._driver = None
```

## Testing with Mock Graph

```python
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_with_mock_graph():
    mock_graph = AsyncMock()
    mock_graph.vector_search.return_value = [
        ({"claim_text": "John works at Acme"}, 0.95),
    ]

    # Use mock in extractor
    extractor = ClaimExtractor(graph_service=mock_graph)
    ...

    mock_graph.index_record.assert_called()
```

## Rebuild Graph

Rebuild from canonical storage:

```python
async def rebuild_graph(user_id: str):
    storage = get_storage_service()
    graph = Neo4jService()

    # Clear existing nodes
    await graph.execute_query(
        "MATCH (n {user_id: $user_id}) DETACH DELETE n",
        {"user_id": user_id},
    )

    # Re-index all records
    for memory_type in ["claim", "evidence", "episode"]:
        records = await storage.list_memories(user_id, memory_type)
        for record in records:
            embedding = await llm.embed(record.summary)
            await graph.index_record(record, embedding)
```

## Cypher Query Patterns

### Find by property
```cypher
MATCH (n:Person {user_id: $user_id, name: $name})
RETURN n
```

### Traverse relationships
```cypher
MATCH (p:Person {user_id: $user_id})-[:KNOWS*1..3]-(other:Person)
RETURN DISTINCT other
```

### Aggregate connections
```cypher
MATCH (p:Person {user_id: $user_id})-[r]->(n)
RETURN p.name, type(r), count(n) as connections
```

### Shortest path
```cypher
MATCH path = shortestPath(
    (a:Person {name: $person1})-[*]-(b:Person {name: $person2})
)
WHERE all(n IN nodes(path) WHERE n.user_id = $user_id)
RETURN path
```

## Pitfalls

1. **Always include user_id** in queries for data isolation
2. **Vector search requires embeddings** - index them first
3. **Connection is lazy** - first query may be slow
4. **Use parameterized queries** - prevent Cypher injection
5. **Close driver on shutdown** - prevent connection leaks

## Environment Variables

```
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
```

## Related Files

- `backend/graph/service.py` - Neo4jService implementation
- `backend/graph/queries.py` - Pre-defined Cypher queries
- `backend/extractors/` - Uses graph for indexing
- `backend/query/` - Uses graph for RAG retrieval
