# Continuum Technical Specification v3

## Final Architecture Decision

**3 Services, $0/month, Best-in-Class**

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              APPLICATION LAYER                                  │
│                         Memory Coordinator Service                              │
│                              (Python / FastAPI)                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
                                       │
              ┌────────────────────────┴────────────────────────┐
              ▼                                                 ▼
┌───────────────────────────────────┐               ┌───────────────────────────┐
│           Supabase                │               │        Neo4j Aura         │
│                                   │               │                           │
│  ┌─────────┐  ┌────────────────┐  │               │     GRAPH + VECTOR        │
│  │  Auth   │  │    Storage     │  │               │        INDEX              │
│  │         │  │                │  │               │                           │
│  │ • JWT   │  │ • JSON files   │  │               │  • Nodes / Edges          │
│  │ • OAuth │  │ • Event log    │  │               │  • Cypher queries         │
│  │ • Users │  │ • Raw evidence │  │               │  • Native vector index    │
│  └─────────┘  └────────────────┘  │               │  • Hybrid graph+vector    │
│                                   │               │                           │
│  ┌─────────────────────────────┐  │               └───────────────────────────┘
│  │         Postgres            │  │
│  │                             │  │
│  │  • Session state            │  │
│  │  • User preferences         │  │
│  │  • Prompt queue             │  │
│  │  • Sync status              │  │
│  └─────────────────────────────┘  │
└───────────────────────────────────┘
```

---

## Technology Stack

### Backend (Python)

| Component | Technology |
|-----------|------------|
| Framework | FastAPI 0.109+ with Uvicorn |
| Validation | Pydantic 2.5+ |
| Database Client | asyncpg (for Supabase Postgres) |
| Auth/BaaS | Supabase (supabase-py, gotrue) |
| Graph Database | neo4j Python driver (async) |
| AI | OpenAI SDK 1.10+ |
| HTTP Client | httpx, aiohttp |
| Google APIs | google-api-python-client, google-auth-oauthlib |
| Testing | pytest, pytest-asyncio |
| Python Version | 3.11+ |

### Frontend (TypeScript/React)

| Component | Technology |
|-----------|------------|
| Framework | React 18.3 |
| Build Tool | Vite 7.3 |
| Language | TypeScript 5.6 |
| Styling | Tailwind CSS 3.4 |
| UI Components | Radix UI (shadcn/ui style) |
| Routing | Wouter |
| State/Data | TanStack React Query 5.60 |
| Auth Client | @supabase/supabase-js |
| Forms | react-hook-form + zod |

### Infrastructure Services

| Component | Service | Role | Free Tier |
|-----------|---------|------|-----------|
| Authentication | Supabase Auth | JWT, OAuth, user management | 50K MAU |
| Canonical Storage | Supabase Storage | JSON files, event log, evidence | 1GB |
| Session/Metadata | Supabase Postgres | Sessions, prompts, sync state | 500MB |
| Graph Index | Neo4j Aura Free | Nodes, edges, traversals | 200K nodes |
| Vector Index | Neo4j Aura Free | Native vector search (5.11+) | Included |

**Total: $0/month**

---

## Core Principles

1. **Canonical truth is JSON files** — Stored in Supabase Storage (swappable to S3)
2. **Neo4j is a rebuildable index** — Can be reconstructed from canonical files
3. **Every claim has provenance** — Traceable to evidence
4. **Storage abstraction layer** — Easy migration to S3 when funded

---

## Migration Path

**Phase 1 (MVP):** Supabase Storage for canonical truth
**Phase 2 (Funded):** Migrate to AWS S3 with Object Lock + cross-region replication

The abstraction layer ensures migration is just configuration change — same JSON format, same file paths.

---

## File Structure (Canonical Truth)

```
/users/{user_id}/
├── memories/
│   ├── person/{id}.json
│   ├── episode/{id}.json
│   ├── relationship/{id}.json
│   ├── preference/{id}.json
│   ├── decision/{id}.json
│   ├── knowledge/{id}.json
│   └── narrative/{id}.json
├── claims/{id}.json
├── evidence/{id}.json
├── raw/
│   ├── email/{id}.json
│   ├── calendar/{id}.json
│   └── contact/{id}.json
└── events/
    └── {year}/{month}/{day}/{timestamp}.json
```

---

## Canonical Record Formats

### Person Record

```json
{
  "@context": "https://continuum.dev/schema/v1",
  "@type": "Person",
  "@id": "urn:continuum:person:abc123",
  
  "user_id": "user_xyz",
  "created_at": "2025-01-05T10:30:00Z",
  "updated_at": "2025-01-05T10:30:00Z",
  "version": 1,
  
  "canonical_name": "Sarah Chen",
  "aliases": ["Sarah", "S. Chen"],
  "emails": ["sarah.chen@acme.com"],
  "phones": [],
  "current_company": "Acme Corp",
  "current_title": "Product Manager",
  "properties": {},
  
  "claims": [
    {"@ref": "urn:continuum:claim:claim789"}
  ],
  "evidence": [
    {"@ref": "urn:continuum:evidence:ev123", "type": "email"}
  ],
  
  "embedding": [0.123, 0.456, ...]
}
```

### Episode Record

```json
{
  "@context": "https://continuum.dev/schema/v1",
  "@type": "Episode",
  "@id": "urn:continuum:episode:def456",
  
  "user_id": "user_xyz",
  "created_at": "2025-01-05T10:30:00Z",
  "updated_at": "2025-01-05T10:30:00Z",
  "version": 1,
  
  "episode_type": "meeting",
  "occurred_at": "2024-12-15T14:00:00Z",
  "occurred_at_precision": "exact",
  "location": "Zoom",
  "location_type": "virtual",
  
  "summary": "Met with Sarah Chen to discuss Project Atlas",
  "detailed_narrative": "...",
  
  "participants": [
    {"@ref": "urn:continuum:person:abc123", "role": "attendee"}
  ],
  
  "emotional_valence": "positive",
  "significance_score": 0.7,
  
  "claims": [],
  "evidence": [],
  "embedding": []
}
```

### Relationship Record

```json
{
  "@context": "https://continuum.dev/schema/v1",
  "@type": "Relationship",
  "@id": "urn:continuum:relationship:rel789",
  
  "user_id": "user_xyz",
  "created_at": "2025-01-05T10:30:00Z",
  "updated_at": "2025-01-05T10:30:00Z",
  "version": 1,
  
  "person": {"@ref": "urn:continuum:person:abc123"},
  
  "relationship_type": "colleague",
  "relationship_subtype": "collaborator",
  "trust_level": "high",
  "emotional_valence": "positive",
  
  "how_met": "Met at 2023 Denver Tech Conference",
  "how_met_episode": {"@ref": "urn:continuum:episode:first123"},
  "first_interaction_date": "2023-06-15",
  "last_interaction_date": "2024-12-15",
  "interaction_count": 47,
  
  "shared_contexts": ["work", "product"],
  "confidence": 0.85,
  "is_verified": false,
  
  "claims": [],
  "evidence": []
}
```

### Claim Record

```json
{
  "@context": "https://continuum.dev/schema/v1",
  "@type": "Claim",
  "@id": "urn:continuum:claim:claim789",
  
  "user_id": "user_xyz",
  "created_at": "2025-01-05T10:30:00Z",
  "updated_at": "2025-01-05T10:30:00Z",
  "version": 1,
  
  "claim_type": "fact",
  "subject_type": "Person",
  "subject_id": "urn:continuum:person:abc123",
  "claim_text": "Sarah Chen is a Senior Product Manager at Acme Corp",
  
  "confidence": 0.85,
  "verification_status": "inferred",
  
  "evidence": [
    {"@ref": "urn:continuum:evidence:ev123", "confidence": 0.85}
  ],
  "inference_chain": "Extracted from email signature"
}
```

### Evidence Record

```json
{
  "@context": "https://continuum.dev/schema/v1",
  "@type": "Evidence",
  "@id": "urn:continuum:evidence:ev123",
  
  "user_id": "user_xyz",
  "created_at": "2025-01-05T10:30:00Z",
  "updated_at": "2025-01-05T10:30:00Z",
  "version": 1,
  
  "source_type": "email",
  "source_integration": "google",
  "source_id": "msg_abc123",
  "raw_data_ref": "users/xyz/raw/email/msg_abc123.json",
  
  "extracted_text": "Sarah mentioned she's now Senior PM...",
  "occurred_at": "2024-12-15T10:30:00Z",
  "metadata": {}
}
```

### Event Log Entry

```json
{
  "@type": "MemoryCreated",
  "event_id": "evt_123",
  "timestamp": "2025-01-05T10:30:00Z",
  "user_id": "user_xyz",
  "memory_type": "Person",
  "memory_id": "urn:continuum:person:abc123",
  "data": { "...full record..." },
  "source": "google_contacts_sync"
}
```

---

## Neo4j Graph Model

### Node Labels

```cypher
:User        — The account holder
:Person      — An individual in the user's world
:Episode     — An autobiographical event
:Claim       — An atomic assertion
:Evidence    — Link to source data
```

### Relationship Types

```cypher
(:User)-[:KNOWS {type, trust_level, confidence}]->(:Person)
(:User)-[:EXPERIENCED {significance}]->(:Episode)
(:Person)-[:PARTICIPATED_IN {role}]->(:Episode)
(:Claim)-[:SUPPORTED_BY {confidence}]->(:Evidence)
(:Person)-[:HAS_CLAIM]->(:Claim)
(:Episode)-[:HAS_CLAIM]->(:Claim)
```

### Vector Indexes

```cypher
CREATE VECTOR INDEX person_embeddings IF NOT EXISTS
FOR (p:Person) ON p.embedding
OPTIONS {indexConfig: {
  `vector.dimensions`: 1536,
  `vector.similarity_function`: 'cosine'
}}

CREATE VECTOR INDEX episode_embeddings IF NOT EXISTS
FOR (e:Episode) ON e.embedding
OPTIONS {indexConfig: {
  `vector.dimensions`: 1536,
  `vector.similarity_function`: 'cosine'
}}
```

### Key Cypher Queries

**Who is X?**
```cypher
MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person)
WHERE toLower(p.canonical_name) CONTAINS toLower($name)
OPTIONAL MATCH (u)-[r:KNOWS]->(p)
OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
WITH p, r, e
ORDER BY e.occurred_at DESC
RETURN p, r, collect(e)[0..5] as recent_episodes
LIMIT 1
```

**How do I know X?**
```cypher
MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person {id: $person_id})
MATCH (u)-[r:KNOWS]->(p)
OPTIONAL MATCH (u)-[:OWNS]->(first:Episode)<-[:HOW_MET]-(r)
OPTIONAL MATCH (u)-[:OWNS]->(e:Episode)<-[:PARTICIPATED_IN]-(p)
RETURN p, r, first, collect(e) as all_episodes
```

**Semantic Search + Graph Filter**
```cypher
MATCH (u:User {id: $user_id})-[:OWNS]->(p:Person)
WHERE p.embedding IS NOT NULL
WITH p, vector.similarity.cosine(p.embedding, $query_embedding) AS score
WHERE score > 0.7
OPTIONAL MATCH (p)-[:PARTICIPATED_IN]->(e:Episode)
RETURN p, score, collect(e)[0..3] as episodes
ORDER BY score DESC
LIMIT 10
```

---

## Supabase Postgres Schema

Used ONLY for session state and metadata, NOT canonical memory:

```sql
-- Sessions for working memory
CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users NOT NULL,
    started_at TIMESTAMPTZ DEFAULT NOW(),
    last_activity_at TIMESTAMPTZ DEFAULT NOW(),
    context_summary TEXT,
    turn_count INTEGER DEFAULT 0,
    working_memory JSONB DEFAULT '{}',
    entity_focus JSONB DEFAULT '[]'
);

-- Conversation turns within session
CREATE TABLE conversation_turns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES sessions ON DELETE CASCADE,
    role TEXT CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Data source tracking
CREATE TABLE data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users NOT NULL,
    source_type TEXT NOT NULL,
    credentials_encrypted TEXT,
    last_synced_at TIMESTAMPTZ,
    sync_cursor TEXT,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Progressive capture prompts
CREATE TABLE user_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users NOT NULL,
    prompt_type TEXT NOT NULL,
    question TEXT NOT NULL,
    context TEXT,
    entity_id TEXT,
    entity_type TEXT,
    entity_name TEXT,
    options JSONB,
    allow_custom BOOLEAN DEFAULT true,
    status TEXT DEFAULT 'pending',
    answer TEXT,
    custom_input TEXT,
    answered_at TIMESTAMPTZ,
    priority INTEGER DEFAULT 0,
    show_after TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Row Level Security
ALTER TABLE sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversation_turns ENABLE ROW LEVEL SECURITY;
ALTER TABLE data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_prompts ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users access own sessions" ON sessions
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY "Users access own turns" ON conversation_turns
    FOR ALL USING (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()));

CREATE POLICY "Users access own sources" ON data_sources
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY "Users access own prompts" ON user_prompts
    FOR ALL USING (auth.uid() = user_id);
```

---

## Project Structure

```
continuum/
├── backend/
│   ├── config.py                 # Settings from environment
│   ├── main.py                   # FastAPI app entry
│   │
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── dependencies.py       # get_current_user
│   │   └── supabase.py           # Supabase Auth client
│   │
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── interface.py          # StorageService ABC
│   │   ├── supabase.py           # SupabaseStorageService
│   │   └── s3.py                 # S3StorageService (future)
│   │
│   ├── graph/
│   │   ├── __init__.py
│   │   ├── service.py            # Neo4jService
│   │   └── queries.py            # Cypher query templates
│   │
│   ├── memory/
│   │   ├── __init__.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── base.py           # CanonicalRecord, RefLink
│   │   │   ├── person.py         # PersonRecord
│   │   │   ├── episode.py        # EpisodeRecord
│   │   │   ├── relationship.py   # RelationshipRecord
│   │   │   ├── preference.py     # PreferenceRecord
│   │   │   ├── decision.py       # DecisionRecord
│   │   │   ├── semantic.py       # SemanticKnowledgeRecord
│   │   │   ├── narrative.py      # NarrativeRecord
│   │   │   ├── reasoning.py      # ReasoningPatternRecord
│   │   │   ├── claim.py          # ClaimRecord
│   │   │   └── evidence.py       # EvidenceRecord
│   │   └── coordinator.py        # Memory Coordinator
│   │
│   ├── integrations/
│   │   ├── __init__.py
│   │   └── google/
│   │       ├── __init__.py
│   │       ├── auth.py           # OAuth flow
│   │       ├── gmail.py          # Gmail sync
│   │       ├── calendar.py       # Calendar sync
│   │       └── contacts.py       # Contacts sync
│   │
│   ├── extractors/
│   │   ├── __init__.py
│   │   ├── person.py             # Person extraction
│   │   ├── relationship.py       # Relationship extraction
│   │   ├── event.py              # Episode extraction
│   │   └── fact.py               # Semantic knowledge extraction
│   │
│   ├── query/
│   │   ├── __init__.py
│   │   └── retriever.py          # RetrievalOrchestrator
│   │
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── provider.py           # LLMProvider ABC
│   │   └── providers/
│   │       ├── __init__.py
│   │       ├── openai.py         # OpenAI implementation
│   │       └── ollama.py         # Ollama implementation
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── sync_worker.py        # Background sync
│   │   ├── prompt_queue.py       # Progressive capture
│   │   └── confidence.py         # Confidence scoring
│   │
│   └── api/
│       ├── __init__.py
│       └── v1/
│           ├── __init__.py
│           ├── chat.py           # Chat endpoints
│           ├── memory.py         # Memory dashboard
│           ├── prompts.py        # Progressive capture
│           ├── sync.py           # Sync triggers
│           └── export.py         # Data export
│
├── frontend/
│   ├── index.html
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── package.json
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── lib/
│       │   ├── api.ts            # API client
│       │   └── supabase.ts       # Supabase client
│       ├── pages/
│       │   ├── dashboard.tsx
│       │   ├── chat.tsx
│       │   └── onboarding.tsx
│       └── components/
│           ├── ui/               # shadcn components
│           ├── chat/
│           │   ├── ChatMessage.tsx
│           │   ├── ChatInput.tsx
│           │   └── EvidenceCard.tsx
│           └── prompts/
│               ├── PromptCard.tsx
│               └── PromptQueue.tsx
│
├── tests/
│   ├── conftest.py
│   ├── storage/
│   ├── graph/
│   ├── extractors/
│   ├── query/
│   └── api/
│
├── supabase/
│   └── migrations/               # Postgres migrations
│
├── pyproject.toml                # Python dependencies
└── .env                          # Environment variables
```

---

## Storage Abstraction Layer (Python)

```python
# backend/storage/interface.py

from abc import ABC, abstractmethod
from typing import List, Optional, AsyncGenerator

class StorageService(ABC):
    """Abstract interface for canonical storage. Swappable between Supabase and S3."""

    @abstractmethod
    async def write_memory(
        self,
        user_id: str,
        memory_type: str,
        memory_id: str,
        record: dict
    ) -> str:
        """Write a memory record to storage. Returns storage path."""
        pass

    @abstractmethod
    async def read_memory(
        self,
        user_id: str,
        memory_type: str,
        memory_id: str
    ) -> Optional[dict]:
        """Read a memory record from storage."""
        pass

    @abstractmethod
    async def list_memories(
        self,
        user_id: str,
        memory_type: str
    ) -> List[str]:
        """List all memory IDs of a type for a user."""
        pass

    @abstractmethod
    async def delete_memory(
        self,
        user_id: str,
        memory_type: str,
        memory_id: str
    ) -> bool:
        """Delete a memory record."""
        pass

    @abstractmethod
    async def write_event_log(
        self,
        user_id: str,
        event: dict
    ) -> str:
        """Write to the immutable event log."""
        pass

    @abstractmethod
    async def export_user_data(
        self,
        user_id: str
    ) -> AsyncGenerator[dict, None]:
        """Export all user data as JSON objects."""
        pass
```

```python
# backend/storage/supabase.py

import json
from typing import List, Optional, AsyncGenerator
from datetime import datetime
from uuid import uuid4

from supabase import create_client, Client
from backend.config import settings
from backend.storage.interface import StorageService

class SupabaseStorageService(StorageService):
    """Supabase Storage implementation."""

    def __init__(self):
        self.client: Client = create_client(
            settings.supabase_url,
            settings.supabase_service_key
        )
        self.bucket = settings.storage_bucket or "canonical"

    async def write_memory(
        self,
        user_id: str,
        memory_type: str,
        memory_id: str,
        record: dict
    ) -> str:
        path = f"users/{user_id}/memories/{memory_type}/{memory_id}.json"
        data = json.dumps(record, indent=2, default=str)

        self.client.storage.from_(self.bucket).upload(
            path,
            data.encode(),
            {"content-type": "application/json", "upsert": "true"}
        )

        # Write event log entry
        await self.write_event_log(user_id, {
            "@type": "MemoryWritten",
            "event_id": str(uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "memory_type": memory_type,
            "memory_id": record.get("@id", memory_id),
            "source": "api"
        })

        return path

    async def read_memory(
        self,
        user_id: str,
        memory_type: str,
        memory_id: str
    ) -> Optional[dict]:
        path = f"users/{user_id}/memories/{memory_type}/{memory_id}.json"

        try:
            response = self.client.storage.from_(self.bucket).download(path)
            return json.loads(response)
        except Exception:
            return None

    async def list_memories(
        self,
        user_id: str,
        memory_type: str
    ) -> List[str]:
        path = f"users/{user_id}/memories/{memory_type}"

        try:
            response = self.client.storage.from_(self.bucket).list(path)
            return [f["name"].replace(".json", "") for f in response if f["name"].endswith(".json")]
        except Exception:
            return []

    async def delete_memory(
        self,
        user_id: str,
        memory_type: str,
        memory_id: str
    ) -> bool:
        path = f"users/{user_id}/memories/{memory_type}/{memory_id}.json"

        try:
            self.client.storage.from_(self.bucket).remove([path])
            return True
        except Exception:
            return False

    async def write_event_log(
        self,
        user_id: str,
        event: dict
    ) -> str:
        now = datetime.utcnow()
        path = f"users/{user_id}/events/{now.year}/{now.month:02d}/{now.day:02d}/{now.isoformat()}.json"
        data = json.dumps(event, indent=2, default=str)

        self.client.storage.from_(self.bucket).upload(
            path,
            data.encode(),
            {"content-type": "application/json"}
        )

        return path

    async def write_raw_data(
        self,
        user_id: str,
        source_type: str,
        source_id: str,
        data: dict
    ) -> str:
        path = f"users/{user_id}/raw/{source_type}/{source_id}.json"
        content = json.dumps(data, indent=2, default=str)

        self.client.storage.from_(self.bucket).upload(
            path,
            content.encode(),
            {"content-type": "application/json", "upsert": "true"}
        )

        return path

    async def read_raw_file(
        self,
        user_id: str,
        path: str
    ) -> Optional[dict]:
        try:
            response = self.client.storage.from_(self.bucket).download(path)
            return json.loads(response)
        except Exception:
            return None

    async def export_user_data(
        self,
        user_id: str
    ) -> AsyncGenerator[dict, None]:
        memory_types = ["person", "episode", "relationship", "preference", "decision", "knowledge"]

        for memory_type in memory_types:
            ids = await self.list_memories(user_id, memory_type)
            for memory_id in ids:
                record = await self.read_memory(user_id, memory_type, memory_id)
                if record:
                    yield record


def get_storage_service() -> StorageService:
    """Factory to get configured storage service."""
    if settings.storage_provider == "s3":
        from backend.storage.s3 import S3StorageService
        return S3StorageService()
    return SupabaseStorageService()
```

```python
# backend/storage/s3.py (stub for future migration)

from backend.storage.interface import StorageService

class S3StorageService(StorageService):
    """AWS S3 implementation - for future migration."""

    def __init__(self):
        raise NotImplementedError(
            "S3 storage not yet implemented. "
            "Set STORAGE_PROVIDER=supabase for now."
        )
```

---

## Neo4j Graph Service (Python)

```python
# backend/graph/service.py

from typing import List, Dict, Any, Optional
from neo4j import AsyncGraphDatabase, AsyncDriver

from backend.config import settings

class Neo4jService:
    """Neo4j graph database service for indexing and queries."""

    def __init__(
        self,
        uri: str = None,
        username: str = None,
        password: str = None
    ):
        self.driver: AsyncDriver = AsyncGraphDatabase.driver(
            uri or settings.neo4j_uri,
            auth=(username or settings.neo4j_username, password or settings.neo4j_password)
        )

    async def close(self):
        await self.driver.close()

    async def setup_indexes(self):
        """Create indexes and constraints."""
        async with self.driver.session() as session:
            await session.run("CREATE INDEX user_id IF NOT EXISTS FOR (u:User) ON (u.id)")
            await session.run("CREATE INDEX person_user IF NOT EXISTS FOR (p:Person) ON (p.user_id)")
            await session.run("CREATE INDEX person_name IF NOT EXISTS FOR (p:Person) ON (p.canonical_name)")

            # Vector indexes (Neo4j 5.11+)
            await session.run("""
                CREATE VECTOR INDEX person_embeddings IF NOT EXISTS
                FOR (p:Person) ON p.embedding
                OPTIONS {indexConfig: {
                    `vector.dimensions`: 1536,
                    `vector.similarity_function`: 'cosine'
                }}
            """)

    async def index_record_dict(
        self,
        user_id: str,
        record_type: str,
        record: dict
    ) -> None:
        """Index a canonical record as a graph node."""
        record_id = record.get("@id", "")
        properties = {k: v for k, v in record.items() if not k.startswith("@") and k != "embedding"}
        embedding = record.get("embedding")

        async with self.driver.session() as session:
            if embedding:
                await session.run(
                    f"""
                    MERGE (n:{record_type} {{id: $id}})
                    SET n += $properties, n.embedding = $embedding, n.user_id = $user_id
                    WITH n
                    MERGE (u:User {{id: $user_id}})
                    MERGE (u)-[:OWNS]->(n)
                    """,
                    id=record_id, user_id=user_id, properties=properties, embedding=embedding
                )
            else:
                await session.run(
                    f"""
                    MERGE (n:{record_type} {{id: $id}})
                    SET n += $properties, n.user_id = $user_id
                    WITH n
                    MERGE (u:User {{id: $user_id}})
                    MERGE (u)-[:OWNS]->(n)
                    """,
                    id=record_id, user_id=user_id, properties=properties
                )

    async def create_relationship(
        self,
        from_id: str,
        to_id: str,
        relationship_type: str,
        properties: Dict[str, Any] = None
    ) -> None:
        """Create a relationship between two nodes."""
        async with self.driver.session() as session:
            await session.run(
                f"""
                MATCH (a {{id: $from_id}})
                MATCH (b {{id: $to_id}})
                MERGE (a)-[r:{relationship_type}]->(b)
                SET r += $properties
                """,
                from_id=from_id, to_id=to_id, properties=properties or {}
            )

    async def query(self, cypher: str, params: Dict[str, Any] = None) -> List[Dict]:
        """Execute a Cypher query and return results."""
        async with self.driver.session() as session:
            result = await session.run(cypher, params or {})
            return [record.data() async for record in result]

    async def semantic_search(
        self,
        user_id: str,
        embedding: List[float],
        node_type: str,
        limit: int = 10
    ) -> List[Dict]:
        """Search for similar nodes by embedding."""
        async with self.driver.session() as session:
            result = await session.run(
                f"""
                MATCH (u:User {{id: $user_id}})-[:OWNS]->(n:{node_type})
                WHERE n.embedding IS NOT NULL
                WITH n, vector.similarity.cosine(n.embedding, $embedding) AS score
                WHERE score > 0.7
                RETURN n, score
                ORDER BY score DESC
                LIMIT $limit
                """,
                user_id=user_id, embedding=embedding, limit=limit
            )
            return [record.data() async for record in result]
```

---

## Data Flow

### Write Path

```
1. User action triggers memory write
2. Create/update canonical JSON record
3. Validate with Pydantic schema
4. Write JSON to Supabase Storage
5. Write event to event log in Storage
6. Index node/edges in Neo4j (async acceptable)
7. Return success
```

### Read Path

```
1. Query arrives at API
2. Parse intent, extract entities
3. Generate query embedding (if semantic search)
4. Query Neo4j (graph traversal + vector search)
5. Optionally fetch full canonical record from Storage
6. Assemble response with citations
7. Return
```

### Rebuild Path

```
1. List all files in Storage for user
2. For each memory JSON:
   - Create node in Neo4j
   - Create edges for relationships
   - Index embedding
3. Validate counts match
4. Graph index fully rebuilt from canonical truth
```

---

## MVP Scope

### Memory Layers to Build

| Layer | Scope | Why |
|-------|-------|-----|
| Relationship Memory | Full | Core value — "Who is X?" must work |
| Episodic Memory | Basic | Events from calendar + email threads |
| Working Memory | Full | Session context required |
| Provenance | Full | Non-negotiable invariant |
| Preference Memory | Minimal | Explicit statements only |

### Skip for MVP

- Semantic Memory (domain knowledge)
- Decision Memory
- Reasoning Patterns
- Autobiographical Narrative
- Memory Dynamics (decay, reinforcement)

### Integration

- Google Workspace only (Gmail, Calendar, Contacts)

### Queries That Must Work

1. "Who is Sarah Chen?" → Person + relationship + recent episodes
2. "How do I know John?" → Relationship + first meeting + shared episodes
3. "When did I last talk to X?" → Most recent episode with person
4. "Who was at the meeting on Tuesday?" → Episode participants

---

## Environment Variables

```bash
# Supabase
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_KEY=eyJ...

# Neo4j
NEO4J_URI=neo4j+s://xxx.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=xxx

# LLM
OPENAI_API_KEY=sk-...
LLM_PROVIDER=openai

# Storage (for future migration)
STORAGE_PROVIDER=supabase  # or 's3'
STORAGE_BUCKET=canonical
```

---

## Security

### Authentication
- Supabase Auth handles all user authentication
- JWT tokens for API authentication
- OAuth for Google integration

### Data Isolation
- All Storage paths include user_id
- All Neo4j queries filter by user_id
- Supabase RLS on Postgres tables
- No cross-user data access possible

### Data Portability
- User can export all canonical JSON files
- Export is actual source of truth, not a dump
- Standard JSON-LD format

---

## Post-Funding Migration

When funded, migrate canonical truth to AWS S3:

1. **Create S3 bucket** with Object Lock, cross-region replication, versioning
2. **Copy files** from Supabase Storage (same paths, same format)
3. **Update config**: `STORAGE_PROVIDER=s3`
4. **Deploy** — Storage abstraction handles the switch

No code changes required.

---

## Timeline

| Week | Focus | Deliverables |
|------|-------|--------------|
| 1-2 | Foundation | Supabase integration, Neo4j client, Storage abstraction, Base schemas |
| 3-4 | Google Sync | OAuth flow, Gmail/Calendar/Contacts sync to Storage |
| 5-6 | Extraction | Person, Episode, Relationship extractors |
| 7-8 | Query API | Query pipeline, Chat endpoint, Evidence assembly |
| 9-10 | Progressive Capture | Prompt queue, Confidence system, User corrections |

---

## Summary

**3 services. Best-in-class. $0/month.**

- **Supabase** — Auth + Storage (canonical) + Postgres (sessions)
- **Neo4j Aura** — Graph + Vector index

**Key architectural decisions:**
- Canonical truth in JSON files (Storage)
- Neo4j is rebuildable index
- Storage abstraction enables S3 migration
- Every claim has provenance chain
