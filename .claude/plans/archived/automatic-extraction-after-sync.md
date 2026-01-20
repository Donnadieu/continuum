# Automatic Extraction After Sync

## Goal

Connect the sync pipeline to the extraction pipeline so that:
1. **On first connect**: Sync runs → Extraction runs automatically
2. **Every 24 hours**: Periodic sync runs → Extraction runs on new data
3. **Future-proof**: New data sources automatically get extraction via registry

## Current State

### What Works
- **Sync pipeline** fetches Gmail/Calendar/Contacts and writes to Storage
- **Extractors exist** (PersonExtractor, RelationshipExtractor, EventExtractor, FactExtractor)
- **24-hour periodic sync** is scheduled in `main.py` lifespan

### The Gap
Sync writes raw data to Storage but **never triggers extraction**. The raw data sits unused.

## Architecture: Registry-Based Extraction

Use a **configuration file** for the extractor registry:

**File:** `backend/config/extraction_registry.yaml`
```yaml
# Extractor Registry - maps source types to extractors
# Adding new sources = add entry here

extractors:
  google_gmail:
    - PersonExtractor
    - RelationshipExtractor
    - FactExtractor
  google_calendar:
    - PersonExtractor
    - EventExtractor
  google_contacts:
    - PersonExtractor
  linkedin_import:
    - PersonExtractor
    - RelationshipExtractor
  manual_notes:
    - FactExtractor
```

**Benefits:**
- Adding new sources = 1 line in config file
- Different extractors per source type
- No code changes to add sources
- Runtime configurable

## Implementation

### Step 1: Create Extraction Registry Config

**File:** `backend/config/extraction_registry.yaml`

### Step 2: Modify Sync Functions to Return Raw Items

**Files:** `gmail_sync.py`, `calendar_sync.py`, `contacts_sync.py`

Change return type from `tuple[int, Optional[str]]` to `tuple[int, Optional[str], list[dict]]`

### Step 3: Add Registry Loader and Extraction Runner to SyncWorker

**File:** `backend/services/sync/__init__.py`

- Load registry from YAML config
- Add `_run_extraction()` method
- Run extraction asynchronously (background task) after sync completes
- Log warnings on failure, continue with other items
- Failed items retried on next sync cycle

### Step 4: Call Extraction After Successful Sync

In `_sync_source()`, after successful sync, spawn background extraction task.

## Files to Modify

| File | Change |
|------|--------|
| `backend/config/extraction_registry.yaml` | NEW - extractor registry config |
| `backend/services/sync/__init__.py` | Load registry, add `_run_extraction()`, call after sync |
| `backend/services/sync/gmail_sync.py` | Return `raw_items` list |
| `backend/services/sync/calendar_sync.py` | Return `raw_items` list |
| `backend/services/sync/contacts_sync.py` | Return `raw_items` list |

## Key Decisions

- **Error handling**: Log warning + continue, retry on next sync
- **Execution**: Asynchronous (background)
- **Observability**: Basic logging
- **Registry**: YAML configuration file

## Data Flow

```
First Connect / 24-hour Sync:
┌──────────────────┐    ┌─────────────────┐    ┌──────────────────┐
│ External API     │ → │ Sync Worker     │ → │ Storage          │
│ (Gmail/Cal/etc)  │    │ (fetch + store) │    │ (raw data JSON)  │
└──────────────────┘    └────────┬────────┘    └──────────────────┘
                                 │
                                 ↓ (async background task)
                        ┌────────────────────┐
                        │ extraction_registry.yaml │
                        │ source → [extractors] │
                        └────────┬───────────┘
                                 │
                    ┌────────────┴────────────┐
                    ↓                         ↓
           ┌──────────────┐          ┌──────────────┐
           │ Storage      │          │ Neo4j        │
           │ (canonical)  │          │ (indexed)    │
           └──────────────┘          └──────────────┘
```

## Testing

1. Connect Google account → verify extraction runs (check logs)
2. Manually trigger sync → verify extraction runs
3. Ask chat "Who is [name from email]?" → should return person info
4. Add new source to YAML → verify extraction works
