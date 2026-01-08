# Codebase Remediation - Remaining Work

## Status Summary

| Review | Total | Fixed | Partial | Remaining |
|--------|-------|-------|---------|-----------|
| Architecture | 8 | 3 | 3 | 2 |
| API Design | 7 | 2 | 1 | 4 |
| Backend Quality | 9 | 3 | 2 | 4 |
| Frontend Quality | 6 | 1 | 1 | 4 |
| Infrastructure | 5 | 1 | 1 | 3 |
| Security | 7 | 2 | 1 | 4 |
| Test Coverage | 8 | 4 | 1 | 3 |
| Documentation | 8 | 0 | 0 | 8 |
| **TOTAL** | **58** | **16 (28%)** | **10 (17%)** | **32 (55%)** |

## Critical/High Priority Remaining Issues

### CRITICAL - Security
1. `backend/config.py:67` - encryption_key crashes app if not set (no validation message)
2. `backend/config.py:73` - CORS allows wildcard `*.replit.dev` patterns
3. `backend/db/models/data_source.py` - Verify credentials_encrypted uses Fernet

### CRITICAL - Documentation (All 8 unaddressed)
1. `README.md` - Wrong directory structure (`src/continuum/` → `backend/`)
2. `README.md` - Wrong startup command (`continuum.main:app` → `backend.main:app`)
3. `README.md` - Wrong migration path
4. `CLAUDE.md` - Outdated API endpoints list
5. `README.md` - Wrong frontend stack ("Next.js" → "Vite")
6. Missing module docs for `backend/memory/`, `backend/graph/`, `backend/storage/`

### HIGH - API Design
1. Error response format inconsistent (`detail` vs `message`)
2. Optional request body handling in sync endpoint

### HIGH - Backend Quality
1. `backend/services/sync_worker.py` - 675 lines, needs splitting
2. `SyncResult` class should be `@dataclass`
3. Inconsistent error handling patterns

### HIGH - Frontend Quality
1. `chat-interface.tsx`, `citation-panel.tsx` - Missing aria-labels
2. No ErrorBoundary wrapper
3. No loading skeleton UI
4. No frontend component tests

## Implementation Plan (All 32 Issues)

### Stream A: Documentation (8 issues)

#### 1. Fix README.md
- Update project structure from `src/continuum/` to `backend/`
- Fix startup command: `uv run uvicorn backend.main:app --reload`
- Fix migration path: `supabase/migrations/`
- Update frontend tech: "React + Vite" not "Next.js"
- Update roadmap/progress section

#### 2. Fix CLAUDE.md
- Update API endpoints list to match actual routes
- Add documentation for new modules

#### 3. Add module READMEs
- `backend/memory/schemas/README.md` - Document JSON-LD canonical records
- `backend/graph/README.md` - Document Neo4j integration
- `backend/storage/README.md` - Document storage abstraction

---

### Stream B: Security (3 issues)

#### 1. `backend/config.py`
- Add validation for `encryption_key` with helpful error message
- Remove wildcard CORS patterns (`*.replit.dev`, `*.repl.co`)

#### 2. `backend/db/models/data_source.py`
- Verify/add Fernet encryption for `credentials_encrypted` field
- Add encryption helper methods if missing

---

### Stream C: API Design (4 issues)

#### 1. Standardize error responses
- Create `backend/api/v1/schemas/errors.py` with standard `ErrorResponse`
- Update all endpoints to use consistent `detail` field

#### 2. Fix sync endpoint
- Make `SyncTriggerRequest` body optional in `backend/api/v1/sync.py`

#### 3. Add HATEOAS links (optional/low priority)
- Add `_links` field to response schemas

---

### Stream D: Frontend Quality (4 issues)

#### 1. Accessibility
- `frontend/src/components/chat-interface.tsx` - Add aria-labels
- `frontend/src/components/citation-panel.tsx` - Add aria-labels

#### 2. Error handling
- Create `frontend/src/components/error-boundary.tsx`
- Wrap chat interface with ErrorBoundary

#### 3. Loading states
- Add loading skeleton UI to chat interface

#### 4. Component organization
- Move chat components to `frontend/src/components/chat/`

---

### Stream E: Backend Quality (9 issues)

#### 1. Split sync_worker.py (675 lines)
Create separate modules:
- `backend/services/sync/gmail_sync.py`
- `backend/services/sync/calendar_sync.py`
- `backend/services/sync/contacts_sync.py`
- `backend/services/sync/__init__.py` (exports SyncWorker)

#### 2. Refactor SyncResult
- Convert to `@dataclass` or Pydantic model
- Location: `backend/services/sync/models.py`

#### 3. Extract inline Pydantic models
- Move `GmailMessage`, `CalendarEvent`, `Contact` to `backend/api/v1/schemas/sync.py`

#### 4. Standardize error handling
- Create `backend/core/exceptions.py` with custom exception hierarchy
- Update services to use consistent patterns

#### 5. Add missing service layer
- `backend/services/entity_service.py`
- `backend/services/chat_service.py`
- `backend/services/evidence_service.py`

---

### Stream F: Test Coverage (3 issues)

#### 1. Frontend tests
- `frontend/src/components/chat-interface.test.tsx`
- `frontend/src/components/citation-panel.test.tsx`

#### 2. Google auth tests
- `tests/test_integrations/test_google_auth.py`

#### 3. Sync worker tests
- Verify/expand `tests/test_services/test_sync_worker.py`

---

### Stream G: Infrastructure (3 issues)

#### 1. Config validation
- Add startup validation for required env vars with clear messages

#### 2. Migration dependencies
- Verify `update_updated_at()` function exists before trigger creation

---

## Execution Strategy

Run streams in parallel where possible:
- **Parallel Group 1**: A (docs), B (security), D (frontend)
- **Parallel Group 2**: C (API), F (tests)
- **Sequential**: E (backend refactoring - depends on others), G (infra)

## Verification

After all changes:
1. `uv run pytest` - All tests pass
2. `uv run ruff check backend` - No linting errors
3. `uv run mypy backend` - No type errors
4. `docker compose up -d` - App starts without errors
5. Manual smoke test of chat interface
