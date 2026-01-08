# Graph Service

Neo4j integration for knowledge graph capabilities.

## Overview

This module provides async Neo4j driver connection management and graph operations for Continuum's knowledge graph. It enables semantic search and relationship discovery beyond vector similarity.

## Configuration

Set the following environment variables:

```bash
NEO4J_URI=bolt://localhost:7687  # or neo4j:// for cluster
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your-password
```

## Neo4jService (`service.py`)

### Connection Management

```python
from backend.graph.service import Neo4jService

service = Neo4jService()
await service.connect()

# Use the service...

await service.close()
```

### Key Methods

#### Index Setup
```python
await service.setup_indexes()
```
Creates node and vector indexes for efficient querying:
- Unique constraint on `Entity.id`
- Index on `Entity.canonical_name`
- Index on `Entity.entity_type`
- Vector index on `Entity.embedding`

#### Index Canonical Records
```python
await service.index_record(record, embedding)
```
Indexes a canonical memory record as a graph node with optional embedding.

#### Create Relationships
```python
await service.create_relationship(
    source_id="urn:continuum:entity:user123:abc",
    target_id="urn:continuum:entity:user123:def",
    relationship_type="KNOWS",
    properties={"since": "2024-01-01"}
)
```

#### Execute Cypher Queries
```python
result = await service.execute_query(
    "MATCH (e:Entity {entity_type: $type}) RETURN e",
    {"type": "person"}
)
```

#### Vector Similarity Search
```python
similar = await service.vector_search(
    embedding=[0.1, 0.2, ...],
    top_k=10,
    user_id="user123"
)
```

#### Rebuild from Storage
```python
await service.rebuild_from_storage(user_id, storage_service)
```
Rebuilds the graph from canonical JSON files in storage.

## Query Helpers (`queries.py`)

Common graph query patterns:

- **Entity-episode relationships**: Find events connected to entities
- **Shortest path algorithms**: Find connections between entities
- **Subgraph extraction**: Get local neighborhoods around entities

## User Isolation

All queries are scoped by `user_id` to ensure data isolation. The graph enforces RLS by filtering nodes on the `user_id` property.

## Usage Example

```python
from backend.graph.service import Neo4jService

async def find_connections(user_id: str, entity_id: str):
    service = Neo4jService()
    await service.connect()

    try:
        # Find entities within 2 hops
        result = await service.execute_query(
            """
            MATCH (start:Entity {id: $entity_id, user_id: $user_id})
            -[*1..2]-(connected:Entity)
            RETURN DISTINCT connected
            """,
            {"entity_id": entity_id, "user_id": user_id}
        )
        return result
    finally:
        await service.close()
```
