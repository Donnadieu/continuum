# PRD: Align Database Architecture with Technical Spec v3

## Introduction

Migrate Continuum from a Postgres-centric architecture to the Technical Spec v3 architecture where Supabase Storage holds canonical JSON-LD memory files, PostgreSQL stores only ephemeral state (sessions, sync cursors, prompts), and Neo4j serves as a rebuildable graph/vector index.

This is a **one-way migration** with no feature flags, no dual-write, and no backwards compatibility. There are no existing users, so this is a clean slate implementation.

## Goals

- Establish Supabase Storage as the single source of truth for all memory data (persons, episodes, relationships, evidence)
- Reduce PostgreSQL to 5 ephemeral tables: `users`, `data_sources`, `conversations`, `messages`, `user_prompts`
- Create a unified `MemoryService` that abstracts Storage + Neo4j operations
- Delete all deprecated SQLAlchemy models, repositories, and migrations
- Update all documentation to reflect the new architecture

## User Stories

### US-001: Delete deprecated migration files
**Description:** As a developer, I need to remove old migrations so the database schema only includes tables we're keeping.

**Acceptance Criteria:**
- [ ] Delete `supabase/migrations/20260104223627_add_onboarding_field.sql`
- [ ] Delete `supabase/migrations/20260105042300_cognitive_memory_layer.sql`
- [ ] Delete `supabase/migrations/20260109171203_create_user_prompts.sql`
- [ ] Delete `supabase/migrations/20260110200000_add_user_profile_and_conversation_type.sql`
- [ ] `supabase/migrations/` directory is empty after deletion

---

### US-002: Delete deprecated SQLAlchemy models
**Description:** As a developer, I need to remove SQLAlchemy models for tables being moved to Storage so the codebase doesn't reference non-existent tables.

**Acceptance Criteria:**
- [ ] Delete `backend/db/models/entity.py`
- [ ] Delete `backend/db/models/relationship.py`
- [ ] Delete `backend/db/models/event.py`
- [ ] Delete `backend/db/models/raw_artifact.py`
- [ ] Delete `backend/db/models/embedding.py`
- [ ] Update `backend/db/models/__init__.py` to remove deleted imports
- [ ] No import errors when running `uv run python -c "from backend.db.models import *"`

---

### US-003: Delete deprecated repository files
**Description:** As a developer, I need to remove repository classes for deleted models so there are no dangling references.

**Acceptance Criteria:**
- [ ] Delete `backend/db/repositories/entity_repository.py`
- [ ] Delete `backend/db/repositories/raw_artifact_repository.py`
- [ ] Update `backend/db/repositories/__init__.py` to remove deleted imports
- [ ] No import errors when running `uv run python -c "from backend.db.repositories import *"`

---

### US-004: Remove dead code references
**Description:** As a developer, I need to find and remove all imports and usages of deleted models/repositories across the codebase.

**Acceptance Criteria:**
- [ ] Search for and remove imports of `Entity`, `Relationship`, `Event`, `RawArtifact`, `Embedding`
- [ ] Search for and remove imports of `EntityRepository`, `RawArtifactRepository`
- [ ] `uv run ruff check backend` passes with no import errors
- [ ] `uv run mypy backend` passes (or only has pre-existing errors)

---

### US-005: Create extensions migration
**Description:** As a developer, I need a migration that enables required PostgreSQL extensions.

**Acceptance Criteria:**
- [ ] Create `supabase/migrations/20260101000001_extensions.sql`
- [ ] Migration enables `uuid-ossp` extension
- [ ] Migration enables `vector` extension (for pgvector)
- [ ] Migration creates `update_updated_at()` trigger function

---

### US-006: Create users table migration
**Description:** As a developer, I need a migration for the users table that matches the SQLAlchemy User model.

**Acceptance Criteria:**
- [ ] Create `supabase/migrations/20260101000002_users.sql`
- [ ] Table includes: id, email, full_name, avatar_url, profession, location, about, onboarding_completed, onboarding_chat_completed_at, created_at, updated_at
- [ ] RLS policy: users can only see/modify their own row
- [ ] Trigger applies `update_updated_at()` function

---

### US-007: Create data_sources table migration
**Description:** As a developer, I need a migration for the data_sources table to store OAuth tokens and sync state.

**Acceptance Criteria:**
- [ ] Create `supabase/migrations/20260101000003_data_sources.sql`
- [ ] Table includes: id, user_id, source_type, credentials (JSONB), sync_cursor, last_synced_at, status, error_message, created_at, updated_at
- [ ] Foreign key to users table with CASCADE delete
- [ ] RLS policy scoped to user_id

---

### US-008: Create conversations table migration
**Description:** As a developer, I need a migration for the conversations table to store chat sessions.

**Acceptance Criteria:**
- [ ] Create `supabase/migrations/20260101000004_conversations.sql`
- [ ] Table includes: id, user_id, title, conversation_type, created_at, updated_at
- [ ] Foreign key to users table with CASCADE delete
- [ ] RLS policy scoped to user_id

---

### US-009: Create messages table migration
**Description:** As a developer, I need a migration for the messages table to store chat message history.

**Acceptance Criteria:**
- [ ] Create `supabase/migrations/20260101000005_messages.sql`
- [ ] Table includes: id, conversation_id, role, content, citations (JSONB), created_at, updated_at
- [ ] Foreign key to conversations table with CASCADE delete
- [ ] RLS policy scoped via conversation's user_id

---

### US-010: Create user_prompts table migration
**Description:** As a developer, I need a migration for the user_prompts table for progressive capture.

**Acceptance Criteria:**
- [ ] Create `supabase/migrations/20260101000006_user_prompts.sql`
- [ ] Table includes: id, user_id, prompt_type, question, context (JSONB), response, status, priority, expires_at, created_at, updated_at
- [ ] Foreign key to users table with CASCADE delete
- [ ] RLS policy scoped to user_id

---

### US-011: Create MemoryService class
**Description:** As a developer, I need a unified service that wraps Storage + Neo4j operations so API endpoints have a single interface for memory operations.

**Acceptance Criteria:**
- [ ] Create `backend/memory/service.py`
- [ ] Class `MemoryService` with constructor accepting `StorageService` and optional `Neo4jService`
- [ ] Method `save_person(user_id, person: PersonRecord) -> str` - writes to Storage, indexes in Neo4j
- [ ] Method `get_person(user_id, person_id: str) -> PersonRecord | None` - reads from Storage
- [ ] Method `list_persons(user_id) -> list[PersonRecord]` - lists from Storage
- [ ] Method `save_episode(user_id, episode: EpisodeRecord) -> str`
- [ ] Method `save_relationship(user_id, rel: RelationshipRecord) -> str`
- [ ] Method `save_evidence(user_id, evidence: EvidenceRecord) -> str`
- [ ] Method `query_persons_by_name(user_id, name: str) -> list[PersonRecord]` - uses Neo4j if available
- [ ] Method `semantic_search(user_id, query: str, limit: int) -> list[dict]` - uses Neo4j vectors
- [ ] Method `rebuild_index(user_id) -> int` - rebuilds Neo4j from Storage
- [ ] If Neo4j unavailable, methods return empty results with logged warning (graceful degradation)
- [ ] `uv run pytest tests/test_memory_service.py` passes

---

### US-012: Write MemoryService unit tests
**Description:** As a developer, I need comprehensive tests for MemoryService to ensure reliability.

**Acceptance Criteria:**
- [ ] Create `tests/test_memory_service.py`
- [ ] Test `save_person` writes to Storage and indexes in Neo4j
- [ ] Test `get_person` retrieves correct record from Storage
- [ ] Test `list_persons` returns all user's persons
- [ ] Test `save_episode`, `save_relationship`, `save_evidence` methods
- [ ] Test `query_persons_by_name` returns matching records
- [ ] Test `semantic_search` returns ranked results
- [ ] Test graceful degradation when Neo4j is unavailable
- [ ] Test `rebuild_index` reindexes all records from Storage
- [ ] All tests pass: `uv run pytest tests/test_memory_service.py -v`

---

### US-013: Implement entities API with MemoryService
**Description:** As a developer, I need to replace the stub entity endpoints with real implementations using MemoryService.

**Acceptance Criteria:**
- [ ] Update `backend/api/v1/entities.py` to inject MemoryService
- [ ] `GET /api/v1/entities` calls `memory_service.list_persons()`
- [ ] `GET /api/v1/entities/{id}` calls `memory_service.get_person()`
- [ ] `GET /api/v1/entities/{id}/relationships` uses MemoryService
- [ ] Existing API tests pass or are updated
- [ ] `uv run pytest tests/test_api/test_entities.py` passes

---

### US-014: Implement evidence API with MemoryService
**Description:** As a developer, I need to replace the stub evidence endpoints with real implementations.

**Acceptance Criteria:**
- [ ] Update `backend/api/v1/evidence.py` to inject MemoryService
- [ ] `GET /api/v1/evidence/{id}` retrieves EvidenceRecord from Storage
- [ ] Endpoints return proper 404 when evidence not found
- [ ] `uv run pytest tests/test_api/test_evidence.py` passes

---

### US-015: Update RetrievalOrchestrator to use MemoryService
**Description:** As a developer, I need the chat retrieval to use MemoryService for fetching context so chat responses are backed by canonical Storage data.

**Acceptance Criteria:**
- [ ] Update `backend/query/retriever.py` to accept MemoryService dependency
- [ ] Retrieval uses `memory_service.semantic_search()` for context
- [ ] Falls back gracefully if Neo4j unavailable (returns warning, not error)
- [ ] Chat endpoint continues to work end-to-end
- [ ] `uv run pytest tests/test_query/` passes

---

### US-016: Update sync pipeline to write to Storage
**Description:** As a developer, I need the Google sync pipeline to write EvidenceRecords to Storage instead of Postgres.

**Acceptance Criteria:**
- [ ] Update `backend/integrations/google/` to use MemoryService
- [ ] Gmail sync creates EvidenceRecords in Storage
- [ ] Calendar sync creates EpisodeRecords in Storage
- [ ] Records are indexed in Neo4j after creation
- [ ] Sync status still tracked in `data_sources` table (Postgres)

---

### US-017: Update extraction workers to use MemoryService
**Description:** As a developer, I need background workers to extract entities/relationships using MemoryService.

**Acceptance Criteria:**
- [ ] Update `backend/workers/` to inject MemoryService
- [ ] Entity extraction creates PersonRecords via MemoryService
- [ ] Relationship extraction creates RelationshipRecords via MemoryService
- [ ] Worker logs indicate successful writes to Storage

---

### US-018: Update CLAUDE.md documentation
**Description:** As a developer, I need CLAUDE.md to reflect the new architecture so future developers understand the system.

**Acceptance Criteria:**
- [ ] Remove references to deleted Postgres tables (entities, relationships, events, raw_artifacts, embeddings)
- [ ] Add MemoryService to "Architecture Modules" section
- [ ] Update "Database Models" section to list only 5 tables
- [ ] Update data flow descriptions (Storage + Neo4j for canonical data)
- [ ] Document the Storage → Neo4j write flow

---

### US-019: Update README files
**Description:** As a developer, I need README files updated to reflect the new architecture.

**Acceptance Criteria:**
- [ ] Update `/workspace/README.md` architecture overview (if present)
- [ ] Create or update `/workspace/backend/memory/README.md` with MemoryService docs
- [ ] Document how to rebuild Neo4j index from Storage

---

### US-020: Verify complete migration
**Description:** As a developer, I need to verify the migration is complete and the system works end-to-end.

**Acceptance Criteria:**
- [ ] `uv run pytest` - all tests pass
- [ ] `uv run ruff check backend` - no linting errors
- [ ] `uv run mypy backend` - no new type errors
- [ ] `uv run uvicorn backend.main:app` - server starts without errors
- [ ] API endpoints return expected responses (manual or integration test)

## Functional Requirements

- FR-1: PostgreSQL shall contain only 5 tables: `users`, `data_sources`, `conversations`, `messages`, `user_prompts`
- FR-2: All memory records (PersonRecord, EpisodeRecord, RelationshipRecord, EvidenceRecord) shall be stored as JSON-LD files in Supabase Storage
- FR-3: MemoryService shall write to Storage first, then index in Neo4j
- FR-4: MemoryService shall read from Storage for full record data
- FR-5: MemoryService shall use Neo4j for queries and semantic search when available
- FR-6: If Neo4j is unavailable, MemoryService shall return empty results with a logged warning (not throw error)
- FR-7: Neo4j index shall be fully rebuildable from Storage data
- FR-8: All API endpoints using entities/evidence shall use MemoryService
- FR-9: Chat retrieval shall use MemoryService for context fetching
- FR-10: Sync pipelines shall write to Storage via MemoryService

## Non-Goals

- No migration of existing data (no users exist)
- No feature flags or gradual rollout
- No backwards compatibility with old Postgres schema
- No dual-write to both Postgres and Storage
- No support for running without Supabase Storage configured
- No changes to authentication flow (still uses Supabase Auth)
- No changes to conversation/message storage (remains in Postgres)

## Technical Considerations

- **Existing schemas**: JSON-LD Pydantic models already exist in `backend/memory/schemas/`
- **Storage service**: `backend/storage/interface.py` already has `write_memory()`, `read_memory()` methods
- **Neo4j service**: `backend/graph/service.py` already has `rebuild_from_storage()` method
- **Testing**: Use mocks for Storage and Neo4j in unit tests
- **Graceful degradation**: Neo4j is optional; system should work (with reduced functionality) if Neo4j is down

## Success Metrics

- All existing tests pass after migration
- Backend server starts without errors
- API endpoints return expected responses
- No references to deleted models/tables in codebase
- Documentation accurately reflects new architecture

## Open Questions

- None - requirements are clear from Technical Spec v3
