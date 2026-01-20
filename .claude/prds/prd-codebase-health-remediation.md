# PRD: Codebase Health Remediation

## Introduction

This PRD addresses all critical, high, and medium priority issues identified in the comprehensive codebase audit dated 2026-01-20. The audit found 83 total issues with an overall health score of 72/100. This remediation effort targets 60 issues (9 critical, 20 high, 31 medium) to improve the codebase health score to 90+.

The work spans six major areas: Security, Architecture, API Design, Code Quality, Test Coverage, and Documentation. Issues are organized by priority to ensure the most impactful fixes are addressed first.

## Goals

- Eliminate all 9 critical security and architecture issues
- Resolve all 20 high priority issues across all categories
- Address all 31 medium priority issues for long-term maintainability
- Improve overall health score from 72/100 to 90+/100
- Establish consistent patterns for pagination, logging, and error handling
- Achieve >80% test coverage for frontend components
- Complete API documentation for all 47 endpoints

---

## User Stories

### Phase 1: Critical Issues (Immediate)

#### US-001: Remove Committed Credentials from Frontend
**Description:** As a security engineer, I need to remove exposed credentials from version control so that our Supabase keys are not compromised.

**Acceptance Criteria:**
- [ ] Add `frontend/.env` to `.gitignore`
- [ ] Remove `frontend/.env` from git history using `git rm --cached frontend/.env`
- [ ] Verify `.env.example` exists with placeholder values only
- [ ] Document credential rotation requirement in PR description
- [ ] `git status` shows `frontend/.env` as untracked
- [ ] `uv run pytest` passes
- [ ] `npm run build` passes

---

#### US-002: Migrate Facts Endpoint to UUID Identifiers
**Description:** As an API consumer, I need consistent ID types across all endpoints so that my client code doesn't need special handling for facts.

**Acceptance Criteria:**
- [ ] Change `fact_id` parameter type from `int` to `UUID` in `backend/api/v1/facts.py`
- [ ] Update any database queries to use UUID for facts
- [ ] Update frontend `factsApi` to pass UUID strings
- [ ] Update TypeScript `types/index.ts` if fact ID type is defined
- [ ] `uv run pytest` passes
- [ ] `npm run typecheck` passes

---

#### US-003: Consolidate Memory Abstractions
**Description:** As a developer, I need a single memory interface so that I know which service to use for memory operations.

**Acceptance Criteria:**
- [ ] Audit all usages of `MemoryCoordinator` in codebase
- [ ] Migrate all `MemoryCoordinator` usages to `MemoryService`
- [ ] Add any missing methods from `MemoryCoordinator` to `MemoryService`
- [ ] Mark `MemoryCoordinator` as deprecated with `@deprecated` decorator
- [ ] Update CLAUDE.md to reference only `MemoryService`
- [ ] `uv run pytest` passes
- [ ] `uv run mypy backend` passes

---

#### US-004: Add Batch Read Operations to MemoryService
**Description:** As a developer, I need batch read operations so that list endpoints don't cause N+1 query performance issues.

**Acceptance Criteria:**
- [ ] Add `read_memories_batch(user_id, memory_type, ids)` method to `StorageService` interface
- [ ] Implement batch read in `SupabaseStorageService`
- [ ] Refactor `MemoryService.list_persons()` to use batch read instead of loop
- [ ] Refactor `MemoryService.list_episodes()` to use batch read
- [ ] Refactor `MemoryService.list_relationships()` to use batch read
- [ ] Refactor `MemoryService.list_evidence()` to use batch read
- [ ] Add performance test comparing before/after for 100+ records
- [ ] `uv run pytest` passes

---

#### US-005: Split query/retriever.py (926 lines)
**Description:** As a developer, I need smaller, focused modules so that the retriever code is easier to understand and maintain.

**Acceptance Criteria:**
- [ ] Create `backend/query/analysis.py` for query analysis logic
- [ ] Create `backend/query/evidence.py` for evidence retrieval logic
- [ ] Create `backend/query/response.py` for response generation logic
- [ ] Keep `backend/query/retriever.py` as orchestrator importing from new modules
- [ ] Each new file is under 300 lines
- [ ] `retriever.py` is under 300 lines after refactor
- [ ] All imports updated throughout codebase
- [ ] `uv run pytest tests/query/` passes
- [ ] `uv run mypy backend/query/` passes

---

#### US-006: Split memory/service.py (799 lines)
**Description:** As a developer, I need the memory service split by entity type so that each type's logic is isolated.

**Acceptance Criteria:**
- [ ] Create `backend/memory/person_ops.py` for person operations
- [ ] Create `backend/memory/episode_ops.py` for episode operations
- [ ] Create `backend/memory/relationship_ops.py` for relationship operations
- [ ] Create `backend/memory/evidence_ops.py` for evidence operations
- [ ] Keep `backend/memory/service.py` as facade importing from new modules
- [ ] Each new file is under 250 lines
- [ ] `service.py` is under 200 lines after refactor
- [ ] `uv run pytest tests/memory/` passes

---

#### US-007: Split extractors/relationship.py (790 lines)
**Description:** As a developer, I need the relationship extractor split so that graph operations are separate from extraction logic.

**Acceptance Criteria:**
- [ ] Create `backend/extractors/relationship_graph.py` for Neo4j graph operations
- [ ] Keep `backend/extractors/relationship.py` for LLM extraction logic only
- [ ] Each file is under 400 lines
- [ ] `uv run pytest tests/extractors/` passes

---

#### US-008: Split api/v1/memory.py (721 lines)
**Description:** As a developer, I need the memory API split by resource type for better organization.

**Acceptance Criteria:**
- [ ] Create `backend/api/v1/memory_stats.py` for stats endpoint
- [ ] Create `backend/api/v1/memory_people.py` for people endpoints
- [ ] Create `backend/api/v1/memory_episodes.py` for episodes endpoints
- [ ] Update router imports in `backend/api/v1/__init__.py`
- [ ] Each file is under 250 lines
- [ ] `uv run pytest tests/api/` passes

---

#### US-009: Split extractors/event.py (701 lines)
**Description:** As a developer, I need the event extractor split to separate LLM logic from storage logic.

**Acceptance Criteria:**
- [ ] Create `backend/extractors/event_llm.py` for LLM extraction prompts and parsing
- [ ] Keep `backend/extractors/event.py` as orchestrator under 350 lines
- [ ] `uv run pytest tests/extractors/` passes

---

#### US-010: Split api/v1/integrations.py (645 lines)
**Description:** As a developer, I need integration endpoints split by provider for easier maintenance.

**Acceptance Criteria:**
- [ ] Create `backend/api/v1/integrations_google.py` for Google OAuth endpoints
- [ ] Create `backend/api/v1/integrations_linkedin.py` for LinkedIn import
- [ ] Create `backend/api/v1/integrations_manual.py` for manual notes
- [ ] Keep `backend/api/v1/integrations.py` for list/sync/status endpoints
- [ ] Each file is under 200 lines
- [ ] Update router imports
- [ ] `uv run pytest tests/api/` passes

---

#### US-011: Split services/confidence.py (601 lines)
**Description:** As a developer, I need confidence service split to separate prompt generation from answer application.

**Acceptance Criteria:**
- [ ] Create `backend/services/confidence_prompts.py` for prompt generation
- [ ] Create `backend/services/confidence_apply.py` for answer application
- [ ] Keep `backend/services/confidence.py` as facade under 150 lines
- [ ] `uv run pytest tests/test_services/` passes

---

#### US-012: Split Remaining Large Files
**Description:** As a developer, I need all remaining large files split for consistency.

**Acceptance Criteria:**
- [ ] Split `backend/extractors/person.py` (555 lines) - extract graph indexing
- [ ] Split `backend/extractors/fact.py` (553 lines) - extract knowledge reinforcement
- [ ] Split `backend/memory/coordinator.py` (549 lines) - split sync from CRUD
- [ ] Split `backend/workers/tasks/sync.py` (547 lines) - split by sync type
- [ ] Split `backend/graph/service.py` (506 lines) - split setup from querying
- [ ] Each resulting file is under 350 lines
- [ ] `uv run pytest` passes
- [ ] `uv run mypy backend` passes

---

### Phase 2: High Priority Issues

#### US-013: Create ConversationRepository
**Description:** As a developer, I need chat operations to use the repository pattern so that the architecture is consistent.

**Acceptance Criteria:**
- [ ] Create `backend/db/repositories/conversation.py` with `ConversationRepository` class
- [ ] Implement `get_by_id`, `list_by_user`, `create`, `delete` methods
- [ ] Create `backend/db/repositories/message.py` with `MessageRepository` class
- [ ] Refactor `backend/api/v1/chat.py` to use repositories instead of direct session access
- [ ] Remove direct SQLAlchemy usage from chat.py (lines 80-88)
- [ ] `uv run pytest tests/api/test_chat.py` passes

---

#### US-014: Fix API Layer Direct DB Access
**Description:** As a developer, I need all API endpoints to use repositories so that data access is properly abstracted.

**Acceptance Criteria:**
- [ ] Audit all `api/v1/*.py` files for direct `session` usage
- [ ] Refactor any direct session usage to use appropriate repository
- [ ] Verify no SQLAlchemy `select()` or `execute()` calls in API layer
- [ ] `uv run pytest` passes

---

#### US-015: Add Background Task State Tracking
**Description:** As a developer, I need background extraction tasks tracked so that they can be recovered after server restart.

**Acceptance Criteria:**
- [ ] Add `extraction_task_id` column to `data_sources` table
- [ ] Create migration file for the new column
- [ ] Update `services/sync/__init__.py` to store task ID before `asyncio.create_task()`
- [ ] Add task status check on application startup
- [ ] Log warning for any orphaned tasks found on startup
- [ ] `uv run pytest` passes

---

#### US-016: Remove CORS Wildcard Patterns from Defaults
**Description:** As a security engineer, I need CORS defaults to be restrictive so that development patterns don't leak to production.

**Acceptance Criteria:**
- [ ] Remove `https://*.replit.dev` and `https://*.repl.co` from default `cors_origins`
- [ ] Add these patterns to `.env.example` with comment explaining they're for Replit dev only
- [ ] Ensure `cors_origins_production` is documented as required for production
- [ ] Add startup warning if wildcards detected in production mode
- [ ] `uv run pytest` passes

---

#### US-017: Standardize Pagination Pattern
**Description:** As an API consumer, I need consistent pagination across all list endpoints so that my client code is simpler.

**Acceptance Criteria:**
- [ ] Define standard pagination using `page` and `page_size` parameters
- [ ] Create `PaginatedResponse[T]` generic type in `backend/api/v1/schemas/common.py`
- [ ] Refactor `/prompts` endpoint to use page-based pagination (currently limit/offset)
- [ ] Refactor `/memory/people` endpoint to use page-based pagination
- [ ] Refactor `/memory/episodes` endpoint to use page-based pagination
- [ ] Refactor `/facts` endpoint to return `PaginatedResponse` instead of bare list
- [ ] Refactor `/chat/conversations` to use `PaginatedResponse`
- [ ] All list endpoints return `{ items: [], pagination: { page, page_size, total, total_pages } }`
- [ ] Update frontend API client to use new pagination format
- [ ] `uv run pytest` passes
- [ ] `npm run typecheck` passes

---

#### US-018: Refactor Verb-based Endpoints to REST Convention
**Description:** As an API designer, I need REST-compliant endpoint naming so that the API follows industry standards.

**Acceptance Criteria:**
- [ ] Refactor `POST /integrations/sync-all` to `POST /sync` with `{"scope": "all"}` body
- [ ] Refactor `POST /prompts/generate` to `POST /prompts/batch` or similar noun-based name
- [ ] Update frontend API client for renamed endpoints
- [ ] Update CLAUDE.md with new endpoint paths
- [ ] `uv run pytest` passes
- [ ] `npm run typecheck` passes

---

#### US-019: Standardize List Response Formats
**Description:** As an API consumer, I need all list endpoints to return wrapped responses so that I can access pagination metadata.

**Acceptance Criteria:**
- [ ] Refactor `/evidence/artifact/{id}` to return `{ items: [...], pagination: {...} }`
- [ ] Refactor `/entities/{id}/relationships` to return wrapped response
- [ ] Refactor `/entities/{id}/evidence` to return wrapped response
- [ ] Create response schemas for each wrapped list type
- [ ] Update frontend to handle new response format
- [ ] `uv run pytest` passes
- [ ] `npm run typecheck` passes

---

#### US-020: Add Tests for S3 Storage Provider
**Description:** As a developer, I need S3 storage tests so that the provider is validated before production use.

**Acceptance Criteria:**
- [ ] Create `tests/storage/test_s3_storage.py`
- [ ] Add unit tests with mocked boto3 client for all `S3StorageService` methods
- [ ] Test `write_memory`, `read_memory`, `list_memories`, `delete_memory`
- [ ] Test `write_raw_data`, `write_event_log`
- [ ] Test error handling for S3 errors
- [ ] Achieve 90%+ coverage on `backend/storage/s3.py`
- [ ] `uv run pytest tests/storage/` passes

---

#### US-021: Add Tests for Facts API Endpoint
**Description:** As a developer, I need facts API tests so that the endpoint behavior is verified.

**Acceptance Criteria:**
- [ ] Create `tests/api/test_api_facts.py`
- [ ] Test `GET /facts` with and without search parameter
- [ ] Test `DELETE /facts/{id}` success case
- [ ] Test `DELETE /facts/{id}` with non-existent ID (404)
- [ ] Test authentication required for both endpoints
- [ ] `uv run pytest tests/api/test_api_facts.py` passes

---

#### US-022: Document extractors/ Module in CLAUDE.md
**Description:** As a developer, I need extractors documentation so that I understand the entity extraction system.

**Acceptance Criteria:**
- [ ] Add "Extractors" section to CLAUDE.md under "Architecture Modules"
- [ ] Document `PersonExtractor`, `EventExtractor`, `FactExtractor`, `RelationshipExtractor`
- [ ] Explain extraction pipeline flow (sync → raw data → extraction → memory records)
- [ ] List key methods and their purposes
- [ ] Reference `backend/extractors/AGENTS.md` for detailed guidance

---

#### US-023: Document query/ Module in CLAUDE.md
**Description:** As a developer, I need query/retriever documentation so that I understand the RAG system.

**Acceptance Criteria:**
- [ ] Add "Query/Retrieval" section to CLAUDE.md under "Architecture Modules"
- [ ] Document `RetrievalOrchestrator` class and its responsibilities
- [ ] Explain RAG flow (query → analysis → evidence retrieval → response generation)
- [ ] Document integration with MemoryService and Neo4j

---

#### US-024: Document All Undocumented API Endpoints
**Description:** As a developer, I need complete API documentation so that I can understand all available endpoints.

**Acceptance Criteria:**
- [ ] Add to CLAUDE.md API section:
  - `POST /integrations/sync-all`
  - `POST /chat/stream`
  - `GET /sync/progress`
  - `GET /onboarding/chat/start`
  - `POST /onboarding/chat`
  - `GET /memory/stats`
  - `GET /memory/people`
  - `GET /memory/people/{id}`
  - `PUT /memory/people/{id}/verify`
  - `GET /memory/episodes`
  - `GET /facts`
  - `DELETE /facts/{id}`
  - `GET /export/summary`
  - `GET /export/full`
  - `GET /export/memories/{type}`
  - `GET /export/raw`
- [ ] Include HTTP method, path, and brief description for each

---

#### US-025: Fix Outdated Frontend Auth Reference
**Description:** As a developer, I need accurate frontend documentation so that I understand the auth system.

**Acceptance Criteria:**
- [ ] Update `frontend/requirements.md` to remove Replit Auth references
- [ ] Document Supabase Auth as the authentication provider
- [ ] Explain auth flow: Supabase JS client → JWT → Backend verification

---

### Phase 3: Medium Priority Issues

#### US-026: Fix Bare Exception Handling
**Description:** As a developer, I need specific exception handling so that errors are properly logged and debugged.

**Acceptance Criteria:**
- [ ] Fix `backend/extractors/fact.py:347` - catch `json.JSONDecodeError` specifically
- [ ] Fix `backend/integrations/google/gmail.py:295` - catch `ValueError` for date parsing
- [ ] Fix `backend/integrations/google/gmail.py:358` - catch `UnicodeDecodeError` for body decoding
- [ ] Fix `backend/storage/supabase.py:205` - catch `StorageException` specifically
- [ ] Fix `backend/storage/supabase.py:358` - catch specific download errors
- [ ] Fix `backend/storage/supabase.py:397` - catch specific export errors
- [ ] Fix `backend/storage/supabase.py:468` - catch specific listing errors
- [ ] Add error context to log messages for each fix
- [ ] `uv run pytest` passes

---

#### US-027: Migrate All Logging to structlog
**Description:** As a developer, I need consistent structured logging so that log aggregation works properly.

**Acceptance Criteria:**
- [ ] Replace `import logging` with `import structlog` in:
  - `backend/services/confidence.py`
  - `backend/services/prompt_queue.py`
  - `backend/extractors/event.py`
  - `backend/extractors/fact.py`
  - `backend/extractors/person.py`
  - `backend/extractors/relationship.py`
  - `backend/graph/service.py`
  - `backend/config/__init__.py`
  - `backend/query/retriever.py`
  - `backend/memory/service.py`
  - `backend/memory/coordinator.py`
  - `backend/workers/base.py`
  - `backend/workers/scheduler.py`
  - `backend/workers/tasks/sync.py`
  - `backend/workers/tasks/extraction.py`
  - `backend/workers/tasks/cleanup.py`
- [ ] Replace `logger = logging.getLogger(__name__)` with `logger = structlog.get_logger(__name__)`
- [ ] Update log calls to use structlog format (kwargs instead of % formatting)
- [ ] `uv run pytest` passes

---

#### US-028: Add Return Type Hints to Factory Functions
**Description:** As a developer, I need type hints on factory functions so that IDE autocomplete works correctly.

**Acceptance Criteria:**
- [ ] Add return type to `get_memory_service()` in `backend/dependencies.py`
- [ ] Add return types to rate limit factory functions in `backend/middleware/rate_limit.py`
- [ ] Run `uv run mypy backend` and fix any new errors
- [ ] `uv run mypy backend` passes with no errors

---

#### US-029: Implement Entity Merging Endpoint
**Description:** As a user, I need to merge duplicate entities so that my knowledge graph stays clean.

**Acceptance Criteria:**
- [ ] Implement `POST /entities/{entity_id}/merges` in `backend/api/v1/entities.py`
- [ ] Accept request body with `merge_from_ids: list[UUID]`
- [ ] Merge all evidence from source entities to target entity
- [ ] Update all relationships pointing to source entities
- [ ] Delete source entities after merge
- [ ] Return merged entity with updated evidence count
- [ ] Add tests for merge operation
- [ ] `uv run pytest tests/api/test_api_entities.py` passes

---

#### US-030: Implement Entity Update Endpoint
**Description:** As a user, I need to update entity attributes so that I can correct extraction errors.

**Acceptance Criteria:**
- [ ] Implement `PATCH /entities/{entity_id}` in `backend/api/v1/entities.py`
- [ ] Accept partial updates for entity fields (name, type, attributes)
- [ ] Validate that user owns the entity
- [ ] Return updated entity
- [ ] Add tests for update operation
- [ ] `uv run pytest tests/api/test_api_entities.py` passes

---

#### US-031: Implement Claim Verification Endpoint
**Description:** As a user, I need to verify claims so that I can confirm or reject extracted facts.

**Acceptance Criteria:**
- [ ] Implement `POST /evidence/verifications` in `backend/api/v1/evidence.py`
- [ ] Accept `claim_id`, `verified: bool`, `notes: Optional[str]`
- [ ] Update claim's verification status and confidence
- [ ] Create verification evidence record
- [ ] Return updated claim
- [ ] Add tests for verification
- [ ] `uv run pytest tests/api/test_api_evidence.py` passes

---

#### US-032: Implement LinkedIn Content Parsing
**Description:** As a user, I need LinkedIn profile parsing so that I can import my professional network.

**Acceptance Criteria:**
- [ ] Implement parsing logic in `backend/api/v1/integrations.py` (line 372)
- [ ] Parse LinkedIn profile export format (connections CSV, profile HTML)
- [ ] Extract person entities with name, title, company
- [ ] Create evidence records linking to LinkedIn source
- [ ] Add tests for LinkedIn parsing
- [ ] `uv run pytest` passes

---

#### US-033: Implement Manual Notes Storage
**Description:** As a user, I need manual notes stored so that I can add context not available from integrations.

**Acceptance Criteria:**
- [ ] Implement storage logic in `backend/api/v1/integrations.py` (line 421)
- [ ] Create DataSource record for manual notes
- [ ] Store note content as raw data
- [ ] Trigger extraction pipeline for the note
- [ ] Return created DataSource
- [ ] Add tests for manual notes
- [ ] `uv run pytest` passes

---

#### US-034: Standardize Error Response Format
**Description:** As an API consumer, I need consistent error responses so that my error handling is simpler.

**Acceptance Criteria:**
- [ ] Create custom exception handler in `backend/main.py`
- [ ] All errors return `{ "error": "ErrorType", "message": "...", "details": {...} }`
- [ ] Map `HTTPException` to standard format
- [ ] Map `ContinuumError` subclasses to standard format
- [ ] Update OpenAPI schema to document error responses
- [ ] `uv run pytest` passes

---

#### US-035: Standardize Path Parameter Types
**Description:** As an API designer, I need consistent path parameter types so that the API is predictable.

**Acceptance Criteria:**
- [ ] Change `person_id: str` to `person_id: UUID` in `/memory/people/{person_id}`
- [ ] Update any string-based ID parameters to UUID
- [ ] Update frontend API client if needed
- [ ] `uv run pytest` passes
- [ ] `npm run typecheck` passes

---

#### US-036: Add Frontend Tests for Onboarding Components
**Description:** As a developer, I need onboarding component tests so that the critical onboarding flow is verified.

**Acceptance Criteria:**
- [ ] Create `frontend/src/components/onboarding/__tests__/ProgressIndicator.test.tsx`
- [ ] Create `frontend/src/components/onboarding/__tests__/GoogleSourceCard.test.tsx`
- [ ] Create `frontend/src/components/onboarding/__tests__/LinkedInSourceCard.test.tsx`
- [ ] Create `frontend/src/components/onboarding/__tests__/ManualNotesCard.test.tsx`
- [ ] Create `frontend/src/components/onboarding/__tests__/OnboardingChat.test.tsx`
- [ ] Create `frontend/src/components/onboarding/__tests__/SyncProgressIndicator.test.tsx`
- [ ] Test rendering, user interactions, and state changes
- [ ] `npm run test` passes
- [ ] Verify in browser using dev-browser skill

---

#### US-037: Add Frontend Tests for Source Components
**Description:** As a developer, I need source component tests so that data source management is verified.

**Acceptance Criteria:**
- [ ] Create `frontend/src/components/sources/__tests__/ConnectedSourcesList.test.tsx`
- [ ] Create `frontend/src/components/sources/__tests__/GoogleServicesModal.test.tsx`
- [ ] Create `frontend/src/components/sources/__tests__/LinkedInImportModal.test.tsx`
- [ ] Create `frontend/src/components/sources/__tests__/ManualNotesModal.test.tsx`
- [ ] Create `frontend/src/components/sources/__tests__/SourceCard.test.tsx`
- [ ] Create `frontend/src/components/sources/__tests__/DisconnectConfirmDialog.test.tsx`
- [ ] Test modal open/close, form submission, API calls
- [ ] `npm run test` passes
- [ ] Verify in browser using dev-browser skill

---

#### US-038: Add Frontend Tests for Prompt Components
**Description:** As a developer, I need prompt component tests so that progressive capture UI is verified.

**Acceptance Criteria:**
- [ ] Create `frontend/src/components/prompts/__tests__/PromptCard.test.tsx`
- [ ] Create `frontend/src/components/prompts/__tests__/PromptQueue.test.tsx`
- [ ] Test prompt display, respond, skip, and dismiss actions
- [ ] `npm run test` passes
- [ ] Verify in browser using dev-browser skill

---

#### US-039: Add Frontend Tests for Page Components
**Description:** As a developer, I need page component tests so that main application pages are verified.

**Acceptance Criteria:**
- [ ] Create `frontend/src/pages/__tests__/memory.test.tsx`
- [ ] Create `frontend/src/pages/__tests__/home.test.tsx`
- [ ] Create `frontend/src/pages/__tests__/chat.test.tsx`
- [ ] Create `frontend/src/pages/__tests__/dashboard.test.tsx`
- [ ] Create `frontend/src/pages/__tests__/landing.test.tsx`
- [ ] Create `frontend/src/pages/__tests__/onboarding.test.tsx`
- [ ] Create `frontend/src/pages/__tests__/sources.test.tsx`
- [ ] Test page rendering with mocked API responses
- [ ] `npm run test` passes
- [ ] Verify in browser using dev-browser skill

---

#### US-040: Update Test Directory Structure in README
**Description:** As a developer, I need accurate test documentation so that I know where to find and add tests.

**Acceptance Criteria:**
- [ ] Update README.md project structure to include:
  - `tests/extractors/`
  - `tests/integrations/`
  - `tests/query/`
  - `tests/test_services/`
- [ ] Verify listed directories match actual structure

---

#### US-041: Document Services Module Completely
**Description:** As a developer, I need services documentation so that I understand background processing.

**Acceptance Criteria:**
- [ ] Add documentation for `background_sync.py` to CLAUDE.md
- [ ] Add documentation for `confidence.py` to CLAUDE.md
- [ ] Add documentation for `prompt_queue.py` to CLAUDE.md
- [ ] Add documentation for `sync/` subdirectory to CLAUDE.md

---

#### US-042: Document Workers Module
**Description:** As a developer, I need workers documentation so that I understand background task execution.

**Acceptance Criteria:**
- [ ] Add "Workers" section to CLAUDE.md
- [ ] Document `base.py` - base worker class
- [ ] Document `scheduler.py` - task scheduling
- [ ] Document `tasks/` subdirectory - task implementations
- [ ] Explain worker lifecycle and execution model

---

#### US-043: Document Missing Environment Variables
**Description:** As a developer, I need complete env var documentation so that I can configure the application correctly.

**Acceptance Criteria:**
- [ ] Add `LLM_PROVIDER` documentation to CLAUDE.md
- [ ] Add Ollama configuration options (`OLLAMA_HOST`, `OLLAMA_MODEL`, `OLLAMA_EMBEDDING_MODEL`)
- [ ] Add `APP_ENV`, `DEBUG`, `LOG_LEVEL` to environment section
- [ ] Ensure all settings in `backend/config/settings.py` are documented

---

#### US-044: Split Large Frontend Components
**Description:** As a developer, I need smaller frontend components so that the code is more maintainable.

**Acceptance Criteria:**
- [ ] Split `SourceIcons.tsx` (364 lines) into individual icon files in `components/sources/icons/`
- [ ] Consider extracting step components from `onboarding.tsx` (338 lines)
- [ ] Each component file should be under 300 lines
- [ ] `npm run typecheck` passes
- [ ] `npm run test` passes

---

#### US-045: Add Missing Environment Variables to .env.example
**Description:** As a developer, I need complete .env.example so that I can set up the project correctly.

**Acceptance Criteria:**
- [ ] Add `ENABLE_BACKGROUND_WORKERS=true` with comment
- [ ] Add `CORS_ORIGINS_PRODUCTION=[]` with comment explaining production override
- [ ] Add S3 settings placeholders with TODO comment
- [ ] Remove or document `VITE_API_URL` if unused

---

---

## Functional Requirements

### Security
- FR-1: The system must not store credentials in version control
- FR-2: The system must use restrictive CORS defaults with explicit production overrides
- FR-3: The system must log warnings when wildcard CORS patterns are used in production

### Architecture
- FR-4: The system must use a single memory abstraction (MemoryService)
- FR-5: The system must use batch operations for list queries to avoid N+1 patterns
- FR-6: All API endpoints must use repository pattern for data access
- FR-7: Background tasks must track state for recovery after restart
- FR-8: No source file should exceed 400 lines

### API Design
- FR-9: All resource identifiers must use UUID type
- FR-10: All list endpoints must use page-based pagination with `PaginatedResponse` wrapper
- FR-11: All endpoints must use noun-based naming (no verbs in paths)
- FR-12: All error responses must use consistent `{ error, message, details }` format

### Code Quality
- FR-13: All logging must use structlog for structured log output
- FR-14: All exceptions must catch specific exception types, not bare `Exception`
- FR-15: All public functions must have return type hints

### Test Coverage
- FR-16: Backend test coverage must include all API endpoints
- FR-17: Backend test coverage must include all storage providers
- FR-18: Frontend test coverage must include all page components
- FR-19: Frontend test coverage must include all feature components (onboarding, sources, prompts)

### Documentation
- FR-20: CLAUDE.md must document all backend modules
- FR-21: CLAUDE.md must document all API endpoints
- FR-22: All environment variables in settings.py must be documented

---

## Non-Goals (Out of Scope)

- Redis-based rate limiting (deferred to production scaling phase)
- HATEOAS/hypermedia links in API responses (nice-to-have, not required)
- E2E testing with Playwright (separate initiative)
- API versioning strategy (current v1 is sufficient)
- OpenAPI schema auto-generation improvements
- Performance benchmarking beyond N+1 fix validation
- Low priority issues from the audit (23 items)

---

## Technical Considerations

### Dependencies
- File splitting (US-005 through US-012) should be done before other refactoring to reduce merge conflicts
- Pagination standardization (US-017) affects frontend API client - coordinate changes
- MemoryService consolidation (US-003) should complete before batch operations (US-004)

### Breaking Changes
- Facts endpoint ID type change (US-002) is a breaking change - document in API changelog
- Pagination format changes (US-017) require frontend updates - deploy together
- Endpoint renames (US-018) require frontend updates - deploy together

### Testing Strategy
- Run `uv run pytest` after each backend change
- Run `npm run typecheck && npm run test` after each frontend change
- Verify no regressions in existing functionality

### Migration Path
1. Security fixes first (US-001, US-016)
2. Architecture consolidation (US-003, US-004)
3. File splitting in dependency order
4. API standardization with frontend coordination
5. Test coverage additions
6. Documentation updates last

---

## Success Metrics

- Overall health score improves from 72/100 to 90+/100
- Zero critical issues remaining
- Zero high priority issues remaining
- All 47 API endpoints documented
- Backend test coverage >85%
- Frontend test coverage >80%
- No files >400 lines
- All logging uses structlog
- All list endpoints use consistent pagination

---

## Open Questions

1. Should deprecated `MemoryCoordinator` be removed entirely or kept for one release cycle?
2. What is the timeline for rotating the exposed Supabase credentials?
3. Should we add API versioning headers for the breaking changes?
4. Is there a preferred order for the 12 file splits, or can they be parallelized?
