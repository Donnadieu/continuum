# Align Database Architecture with Technical Spec v3

> **One-way migration**: No feature flags, no dual-write, no backwards compatibility.
> No existing users - clean slate implementation.

## Goal

Migrate from Postgres-centric architecture to Spec v3 architecture where:
- **Supabase Storage** = Canonical truth (JSON-LD files)
- **PostgreSQL** = Ephemeral state only (sessions, sync, prompts)
- **Neo4j** = Rebuildable query index

## Tables: KEEP vs REMOVE

### KEEP (Ephemeral State)
| Table | Reason |
|-------|--------|
| `users` | Auth integration with Supabase |
| `data_sources` | OAuth tokens, sync cursors |
| `user_prompts` | Progressive capture queue |
| `conversations` | Chat sessions |
| `messages` | Chat message history |

### REMOVE (Move to Storage + Neo4j)
| Table | Replacement |
|-------|-------------|
| `entities` | `PersonRecord` in Storage |
| `entity_aliases` | `PersonRecord.aliases` |
| `relationships` | `RelationshipRecord` in Storage |
| `events` | `EpisodeRecord` in Storage |
| `raw_artifacts` | `EvidenceRecord` + raw file storage |
| `embeddings` | Neo4j vector index |

## Implementation Phases

### Phase 1: Create MemoryService Layer
Create unified service that wraps Storage + Neo4j.

**Create:**
- `/workspace/backend/memory/service.py` - Main memory service

```python
class MemoryService:
    async def save_person(user_id, person: PersonRecord) -> str
    async def get_person(user_id, person_id) -> PersonRecord | None
    async def list_persons(user_id) -> list[PersonRecord]
    async def save_episode(user_id, episode: EpisodeRecord) -> str
    async def save_relationship(user_id, rel: RelationshipRecord) -> str
    async def save_evidence(user_id, evidence: EvidenceRecord) -> str
    async def query_persons_by_name(user_id, name: str) -> list[PersonRecord]
    async def semantic_search(user_id, query: str, limit: int) -> list[dict]
    async def rebuild_index(user_id) -> int
```

**Flow:**
- Write: Storage.write_memory() → Neo4j.index_record()
- Read: Neo4j.query() → Storage.read_memory() (for full data)
- Search: Neo4j.semantic_search() → Storage.read_memory()

### Phase 2: Fix Postgres Migrations (Minimal)
Create clean migrations for tables we KEEP only.

**Migrations:**
```
supabase/migrations/
├── 20260101000001_extensions.sql       # uuid-ossp, vector
├── 20260101000002_users.sql            # KEEP
├── 20260101000003_data_sources.sql     # KEEP
├── 20260101000004_conversations.sql    # KEEP
├── 20260101000005_messages.sql         # KEEP
├── 20260101000006_user_prompts.sql     # KEEP
```

Remove migrations for: entities, entity_aliases, relationships, events, raw_artifacts, embeddings

### Phase 3: Implement Entity/Evidence APIs with MemoryService
Replace TODO stubs with real implementations.

**Update:**
- `/workspace/backend/api/v1/entities.py` - Use MemoryService
- `/workspace/backend/api/v1/evidence.py` - Use MemoryService

### Phase 4: Update Retrieval Orchestrator
Make chat use MemoryService for canonical data.

**Update:**
- `/workspace/backend/query/retriever.py` - Inject MemoryService

### Phase 5: Update Sync Pipeline
New data flows to Storage as canonical.

**Update:**
- `/workspace/backend/integrations/google/` - Write EvidenceRecord to Storage
- `/workspace/backend/workers/` - Use MemoryService for extraction

### Phase 6: Delete Files and Clean Up
Delete all deprecated files and remove dead code references.

## Critical Files

| File | Action |
|------|--------|
| `backend/memory/service.py` | CREATE - Core memory service |
| `backend/memory/schemas/*.py` | EXISTS - JSON-LD Pydantic models |
| `backend/storage/interface.py` | EXISTS - May need extensions |
| `backend/graph/service.py` | EXISTS - Has rebuild_from_storage() |
| `backend/query/retriever.py` | UPDATE - Use MemoryService |
| `backend/api/v1/entities.py` | UPDATE - Implement with MemoryService |
| `supabase/migrations/*.sql` | RECREATE - Only 6 tables |

## API Endpoints Impact

### No Changes Needed
- `/api/v1/auth/*` - Uses users table (KEEP)
- `/api/v1/onboarding/*` - Uses users + data_sources (KEEP)
- `/api/v1/prompts/*` - Uses user_prompts (KEEP)
- `/api/v1/integrations/*` - Uses data_sources (KEEP)
- `/api/v1/chat/conversations/*` - Uses conversations/messages (KEEP)

### Needs Implementation
- `/api/v1/entities/*` - Currently stubs → MemoryService
- `/api/v1/evidence/*` - Currently stubs → MemoryService
- `/api/v1/chat` POST - RetrievalOrchestrator → MemoryService

## Immediate Next Steps

1. **Delete deprecated files**:
   - Delete all 4 migration files in `supabase/migrations/`
   - Delete SQLAlchemy models: `entity.py`, `relationship.py`, `event.py`, `raw_artifact.py`, `embedding.py`
   - Delete repositories: `entity_repository.py`, `raw_artifact_repository.py`
   - Update `__init__.py` files to remove dead imports

2. **Create new migrations** (6 files for KEEP tables only):
   - `20260101000001_extensions.sql`
   - `20260101000002_users.sql`
   - `20260101000003_data_sources.sql`
   - `20260101000004_conversations.sql`
   - `20260101000005_messages.sql`
   - `20260101000006_user_prompts.sql`

3. **Create MemoryService**: `/workspace/backend/memory/service.py`

4. **Implement entity/evidence APIs** using MemoryService

5. **Update chat retriever** to use MemoryService

## Files to DELETE

### Migration Files (all 4)
```
supabase/migrations/
├── 20260104223627_add_onboarding_field.sql      # DELETE
├── 20260105042300_cognitive_memory_layer.sql    # DELETE
├── 20260109171203_create_user_prompts.sql       # DELETE
├── 20260110200000_add_user_profile_and_conversation_type.sql  # DELETE
```

### SQLAlchemy Models (5 files)
```
backend/db/models/
├── entity.py          # DELETE - replaced by PersonRecord in Storage
├── relationship.py    # DELETE - replaced by RelationshipRecord in Storage
├── event.py           # DELETE - replaced by EpisodeRecord in Storage
├── raw_artifact.py    # DELETE - replaced by EvidenceRecord in Storage
├── embedding.py       # DELETE - replaced by Neo4j vector index
```

### Repository Files (2 files)
```
backend/db/repositories/
├── entity_repository.py       # DELETE - replaced by MemoryService
├── raw_artifact_repository.py # DELETE - replaced by MemoryService
```

### Update __init__.py Files
- `backend/db/models/__init__.py` - Remove deleted model imports
- `backend/db/repositories/__init__.py` - Remove deleted repository imports

## Code Cleanup

After deleting files, find and remove all dead references:
1. Search for imports of deleted models (Entity, Relationship, Event, RawArtifact, Embedding)
2. Search for imports of deleted repositories
3. Remove any API endpoints that used deprecated tables

## Documentation Updates

### CLAUDE.md
Update `/workspace/CLAUDE.md` to reflect new architecture:
- Remove references to deleted Postgres tables (entities, relationships, events, raw_artifacts, embeddings)
- Add MemoryService to Architecture Modules section
- Update Database Models section (only 5 tables: User, DataSource, Conversation, Message, UserPrompt)
- Update data flow descriptions (Storage + Neo4j for canonical data)

### README Files
- `/workspace/README.md` - Update architecture overview if present
- `/workspace/backend/README.md` - Update if exists
- `/workspace/backend/memory/README.md` - Create or update with MemoryService docs

### Agent Documentation
Update any agent-related documentation:
- `/workspace/backend/agents/` - Check for references to deprecated models
- `/workspace/.claude/` - Update any relevant rules or plans

### Technical Spec Alignment
Ensure all documentation matches Technical Spec v3:
- Storage is canonical truth for memories
- Postgres is ephemeral state only
- Neo4j is rebuildable index
