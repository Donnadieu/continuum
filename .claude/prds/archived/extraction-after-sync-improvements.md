---
name: extraction-after-sync-improvements
description: Address technical debt and improvements identified in automatic extraction after sync code review
status: backlog
priority: high
created: 2026-01-11T19:04:32Z
updated: 2026-01-11T19:04:32Z
source: code-review
branch: ralph/automatic-extraction-after-sync
---

# Extraction After Sync - Technical Improvements PRD

## Overview

This PRD captures the HIGH and MEDIUM priority issues identified during the comprehensive code review of the "Automatic Extraction After Sync" feature. These improvements address concurrency, error handling, code quality, and test coverage gaps.

## Background

The automatic extraction feature triggers entity extraction (PersonExtractor, RelationshipExtractor, etc.) after sync operations complete. While functional, the implementation has several areas requiring improvement before production readiness.

**Review Reference:** `tmp/code-reviews/ralph-automatic-extraction-after-sync-review.md`

---

## HIGH Priority Issues (6)

### H1: Race Condition on Concurrent Syncs

**Location:** `backend/services/sync/__init__.py`

**Problem:** No mutex/lock on data source. If user triggers manual sync while periodic sync is running:
- Both syncs fetch from Google API simultaneously
- Sync_cursor updates may collide
- Duplicate PersonRecords may be created during extraction

**Acceptance Criteria:**
- [ ] Add sync status check before starting sync operation
- [ ] Return early with appropriate error if sync already in progress
- [ ] Add database-level locking or optimistic concurrency control
- [ ] Add test for concurrent sync scenario

**Suggested Implementation:**
```python
if data_source.sync_status == SyncStatus.SYNCING.value:
    logger.warning("Sync already in progress, skipping")
    return SyncResult(success=False, error="Sync in progress")
```

---

### H2: Synchronous Extraction in Async Context

**Location:** `backend/services/sync/__init__.py:199-221`

**Problem:** When `worker=None`, `run_extraction()` executes synchronously. PersonExtractor makes LLM calls (2-30 seconds per item), causing:
- Blocking behavior during sync
- Memory pressure for large syncs (thousands of emails)
- Potential API timeout for manual sync via HTTP

**Acceptance Criteria:**
- [ ] Always use worker queue for extraction (no direct execution mode in production)
- [ ] Return immediately after queueing extraction tasks
- [ ] Add extraction status tracking (separate from sync status)
- [ ] Consider adding extraction status endpoint for polling

---

### H3: Import Inside Try Block Causes Misleading Errors

**Location:** `backend/services/sync/__init__.py:202`

**Problem:** `from backend.workers.tasks.sync import run_extraction` is inside the exception handler block. If this import fails, the exception is caught and logged as "Extraction failed" which is misleading for debugging.

**Acceptance Criteria:**
- [ ] Move import to top of file with other imports
- [ ] Ensure import errors are surfaced clearly at module load time

---

### H4: Task Registry Lookup Returns None Silently

**Location:** `backend/workers/tasks/sync.py:112-128`

**Problem:** When `task_registry.get("sync.process_extraction")` returns `None`, code logs a warning and continues. This could indicate serious misconfiguration that should fail loudly in development.

**Acceptance Criteria:**
- [ ] Add environment-based assertion for missing handlers (fail in development)
- [ ] Log at ERROR level, not WARNING
- [ ] Add startup validation that required tasks are registered
- [ ] Add test verifying task registration

---

### H5: Imports Inside Function Causes Repeated Lookups

**Location:** `backend/workers/tasks/sync.py:72, 310+`

**Problem:** Imports inside `run_extraction` and `process_extraction` functions cause repeated module lookups on every call. While avoiding circular imports, this is inefficient for hot paths.

**Acceptance Criteria:**
- [ ] Audit imports in hot path functions
- [ ] Move imports to module level where possible
- [ ] Document any imports that must remain inside functions (circular dependency reasons)
- [ ] Add comment explaining why if import must stay inside function

---

### H6: Incomplete Registry-to-Extractor Mapping

**Location:** `backend/config/extraction_registry.yaml`, `backend/workers/tasks/sync.py`

**Problem:** The YAML registry declares extractors (`FactExtractor`, `EventExtractor`) but `process_extraction` hardcodes only `PersonExtractor` and `RelationshipExtractor`. The registry check only validates presence, doesn't affect execution.

**Acceptance Criteria:**
- [ ] Implement dynamic extractor loading based on registry configuration
- [ ] Create extractor class mapping (name -> class)
- [ ] Instantiate and run all extractors listed in registry for source type
- [ ] Add tests verifying all registered extractors are called
- [ ] Update registry comments to reflect actual behavior

**Suggested Implementation:**
```python
EXTRACTOR_MAP = {
    "PersonExtractor": PersonExtractor,
    "RelationshipExtractor": RelationshipExtractor,
    "FactExtractor": FactExtractor,
    "EventExtractor": EventExtractor,
}

extractors = get_extractors_for_source(source_type)
for extractor_name in extractors:
    extractor_class = EXTRACTOR_MAP.get(extractor_name)
    if extractor_class:
        await extractor_class(...).extract_and_store(...)
```

---

## MEDIUM Priority Issues (10)

### M1: File Handling Without Encoding

**Location:** `backend/config/__init__.py:48`

**Problem:** `open(EXTRACTION_REGISTRY_PATH)` should specify `encoding='utf-8'` for cross-platform consistency.

**Acceptance Criteria:**
- [ ] Add `encoding='utf-8'` to file open call
- [ ] Audit other file opens in codebase for consistency

---

### M2: Duplicated Raw Item Construction (DRY Violation)

**Location:** `backend/services/sync/gmail_sync.py:92-102, 150-160`

**Problem:** Same raw_item dictionary construction is duplicated for incremental and full sync. Pattern repeated across all sync modules (gmail, calendar, contacts).

**Acceptance Criteria:**
- [ ] Extract raw_item construction to helper function per module
- [ ] Create shared base function or mixin for common fields (`source_type`, `source_integration`)
- [ ] Reduce duplication across sync modules

---

### M3: String-Based Exception Detection

**Location:** `backend/services/sync/gmail_sync.py:104-109`, `backend/services/sync/calendar_sync.py:121`

**Problem:** Checks like `"notFound" in str(e)` or `"410" in str(e)` are fragile and may break if error messages change.

**Acceptance Criteria:**
- [ ] Replace string checks with proper exception type checking
- [ ] Use Google API library exception classes where available
- [ ] Add explicit exception types for known error conditions
- [ ] Document expected exceptions in docstrings

---

### M4: Fire-and-Forget Error Handling for Extraction

**Location:** `backend/services/sync/__init__.py:213-221`

**Problem:** Failed extractions are logged but not recoverable:
- No retry mechanism for transient failures
- No extraction state tracking
- No visibility for users that extraction failed

**Acceptance Criteria:**
- [ ] Add extraction job tracking (consider `ExtractionJob` table or status field)
- [ ] Implement retry mechanism for transient failures (network, rate limits)
- [ ] Add ability to re-run failed extractions
- [ ] Surface extraction status to users (API endpoint or UI indicator)

---

### M5: Data Duplication in raw_items

**Location:** Multiple sync modules

**Problem:** Raw items hold copies of data that already exists in storage, causing:
- Redundant memory usage during sync
- Potential inconsistency between raw_items and stored JSON
- Memory pressure for large syncs

**Acceptance Criteria:**
- [ ] Evaluate passing artifact IDs instead of full data
- [ ] Read from storage in extraction phase if needed
- [ ] Document trade-offs if current approach is kept intentionally

---

### M6: LRU Cache Without File Change Detection

**Location:** `backend/config/__init__.py:28-62`

**Problem:** No mechanism to automatically invalidate cache when `extraction_registry.yaml` file changes. Requires server restart for config changes.

**Acceptance Criteria:**
- [ ] Add file modification time check within cached function
- [ ] OR document that cache must be manually cleared after YAML changes
- [ ] Consider using `clear_extraction_registry_cache()` in development/testing

---

### M7: Recursive Call on Error Loses Raw Items

**Location:** `backend/services/sync/calendar_sync.py:120-124`

**Problem:** When sync token is invalid, recursive call to `sync_calendar` with `None` cursor loses any raw_items from partial sync before error.

**Acceptance Criteria:**
- [ ] Preserve raw_items collected before error
- [ ] Merge raw_items from retry with existing items
- [ ] Add test for partial sync followed by token expiration

---

### M8: Test Isolation - Task Registry Pollution

**Location:** `tests/test_services/test_extraction_flow.py`

**Problem:** Tests call `register_sync_tasks()` which mutates global state, potentially causing test order dependencies.

**Acceptance Criteria:**
- [ ] Add fixture to save/restore task_registry state
- [ ] OR reset task_registry after tests that modify it
- [ ] Ensure tests can run in any order without affecting each other

---

### M9: Missing Test Coverage for Worker Mode

**Location:** `backend/workers/tasks/sync.py`, `tests/test_services/test_extraction_flow.py`

**Problem:** `run_extraction` with `worker` parameter (async queue mode) is not tested. Only direct execution mode is covered.

**Acceptance Criteria:**
- [ ] Add test for `run_extraction` with mock worker
- [ ] Verify `worker.submit()` is called with correct arguments
- [ ] Test error handling in worker mode

---

### M10: Type Annotation Inconsistency

**Location:** `backend/services/sync/__init__.py:159`

**Problem:** `raw_items: List[dict]` uses old-style `List` (from typing module) while rest of codebase uses modern `list[dict]` syntax.

**Acceptance Criteria:**
- [ ] Update to modern type hint syntax: `list[dict[str, Any]]`
- [ ] Run type checker to verify no regressions
- [ ] Consider adding ruff rule to enforce modern syntax

---

## Implementation Plan

### Phase 1: Critical Fixes (Before Merge)
1. H3: Move import to top of file
2. M1: Add file encoding
3. H1: Add basic sync locking

### Phase 2: Stability Improvements
4. H2: Make extraction truly async
5. H4: Fail fast on missing task handlers
6. M4: Add extraction state tracking
7. M7: Preserve raw_items on retry

### Phase 3: Code Quality
8. H5: Move imports to module level
9. H6: Implement registry-driven extraction
10. M2: Extract raw_item helpers (DRY)
11. M3: Replace string exception detection
12. M10: Fix type annotations

### Phase 4: Test Coverage
13. M8: Add test isolation fixtures
14. M9: Add worker mode tests

### Phase 5: Optimization (Optional)
15. M5: Evaluate data duplication trade-offs
16. M6: Add config hot-reload (nice to have)

---

## Success Metrics

- All HIGH priority issues resolved
- Test coverage for extraction flow > 80%
- No race conditions in concurrent sync scenarios
- Extraction errors are recoverable/retryable
- Registry configuration actually drives extractor execution

---

## Related Documents

- Code Review: `tmp/code-reviews/ralph-automatic-extraction-after-sync-review.md`
- Diff: `tmp/git-diffs/ralph-automatic-extraction-after-sync-diff.txt`
- Branch: `ralph/automatic-extraction-after-sync`
