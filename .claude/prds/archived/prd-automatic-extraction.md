# PRD: Automatic Extraction After Sync

## Introduction

Connect the sync pipeline to the extraction pipeline so that when data is synced from external sources (Gmail, Calendar, Contacts, LinkedIn, etc.), entity extraction runs automatically. This enables the chat feature to answer questions about people, relationships, and facts from the user's connected data sources.

Currently, sync writes raw data to Storage but never triggers extraction. The raw data sits unused and the chat cannot answer questions about the user's contacts or communications.

## Goals

- Automatically extract entities (people, relationships, facts, events) after each sync
- Support both initial sync (first connect) and periodic sync (every 24 hours)
- Use a registry-based architecture so new data sources automatically get extraction
- Run extraction asynchronously to not block sync completion
- Handle extraction failures gracefully (log + continue, retry on next sync)

## User Stories

### US-001: Create Extraction Registry Configuration
**Description:** As a developer, I need a configuration file that maps data source types to their extractors so I can easily add new sources without code changes.

**Acceptance Criteria:**
- [ ] Create `backend/config/extraction_registry.yaml` with YAML schema
- [ ] Registry maps source types (google_gmail, google_calendar, etc.) to extractor classes
- [ ] Include all existing sources: google_gmail, google_calendar, google_contacts, linkedin_import, manual_notes
- [ ] Add registry loader function in sync module
- [ ] `uv run pytest` passes
- [ ] `uv run mypy backend` passes

### US-002: Modify Gmail Sync to Return Raw Items
**Description:** As a developer, I need the Gmail sync function to return raw item data so extractors can process it.

**Acceptance Criteria:**
- [ ] Change `sync_gmail()` return type to `tuple[int, Optional[str], list[dict]]`
- [ ] Collect raw items with fields: id, snippet, subject, from, to, date, source_type, source_integration
- [ ] Return raw_items alongside items_synced and cursor
- [ ] Existing sync behavior unchanged
- [ ] `uv run pytest` passes

### US-003: Modify Calendar Sync to Return Raw Items
**Description:** As a developer, I need the Calendar sync function to return raw item data so extractors can process it.

**Acceptance Criteria:**
- [ ] Change `sync_calendar()` return type to `tuple[int, Optional[str], list[dict]]`
- [ ] Collect raw items with fields: id, content, title, attendees, start, end, source_type, source_integration
- [ ] Return raw_items alongside items_synced and cursor
- [ ] Existing sync behavior unchanged
- [ ] `uv run pytest` passes

### US-004: Modify Contacts Sync to Return Raw Items
**Description:** As a developer, I need the Contacts sync function to return raw item data so extractors can process it.

**Acceptance Criteria:**
- [ ] Change `sync_contacts()` return type to `tuple[int, Optional[str], list[dict]]`
- [ ] Collect raw items with fields: id, name, email, emails, phones, organization, title, source_type, source_integration
- [ ] Return raw_items alongside items_synced and cursor
- [ ] Existing sync behavior unchanged
- [ ] `uv run pytest` passes

### US-005: Add Extraction Runner to SyncWorker
**Description:** As a developer, I need the SyncWorker to run extractors after successful sync so entities are automatically extracted.

**Acceptance Criteria:**
- [ ] Add `_run_extraction()` method to SyncWorker class
- [ ] Method loads extractors from registry config
- [ ] Method runs each registered extractor on raw items
- [ ] Method logs warnings on failure and continues with other items
- [ ] Method returns count of successfully extracted items
- [ ] `uv run pytest` passes

### US-006: Trigger Extraction After Sync
**Description:** As a developer, I need sync to trigger extraction after successfully syncing data so the pipeline is connected.

**Acceptance Criteria:**
- [ ] Update `_sync_source()` to receive raw_items from sync functions
- [ ] Call `_run_extraction()` as background task after successful sync
- [ ] Log extraction completion with item count
- [ ] Sync completes immediately (doesn't wait for extraction)
- [ ] Failed extraction doesn't affect sync status
- [ ] `uv run pytest` passes

### US-007: Verify End-to-End Extraction Flow
**Description:** As a user, I want my synced data to be extractable so the chat can answer questions about my contacts.

**Acceptance Criteria:**
- [ ] Connect Google account triggers sync + extraction
- [ ] Logs show "Extraction completed" with item count
- [ ] PersonRecords created in Storage for email senders/recipients
- [ ] Neo4j indexed with extracted entities (if configured)
- [ ] Manual sync trigger also runs extraction

## Functional Requirements

- FR-1: Create `backend/config/extraction_registry.yaml` mapping source types to extractor classes
- FR-2: Load extraction registry from YAML config at SyncWorker initialization
- FR-3: Modify `sync_gmail()` to return `tuple[int, Optional[str], list[dict]]`
- FR-4: Modify `sync_calendar()` to return `tuple[int, Optional[str], list[dict]]`
- FR-5: Modify `sync_contacts()` to return `tuple[int, Optional[str], list[dict]]`
- FR-6: Add `_run_extraction()` method to SyncWorker that runs registered extractors
- FR-7: Call extraction as background task after each successful sync in `_sync_source()`
- FR-8: Log extraction failures as warnings and continue processing other items
- FR-9: Failed items are retried on next sync cycle (no separate retry queue)

## Non-Goals

- No extraction status in UI (basic logging only)
- No dedicated extraction API endpoints
- No real-time extraction progress tracking
- No separate retry queue for failed extractions
- No extraction metrics/analytics dashboard

## Technical Considerations

- **Registry Format**: YAML file for easy editing without code changes
- **Async Execution**: Extraction runs as background task, sync returns immediately
- **Error Handling**: Log + continue pattern, failed items retried on next sync
- **Extractor Interface**: All extractors must implement `extract_and_store(user_id, raw_data, source_id)`
- **Dependencies**: PersonExtractor, RelationshipExtractor, EventExtractor, FactExtractor already exist

## Success Metrics

- Sync completion time not significantly increased (< 10% overhead for triggering background task)
- Extraction runs automatically after every sync (100% trigger rate)
- Chat can answer "Who is [name]?" for people in synced emails
- Adding new source type requires only YAML config change

## Open Questions

- None - all questions resolved during planning
