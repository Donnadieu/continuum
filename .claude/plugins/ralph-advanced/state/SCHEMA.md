# Orchestration State Schema

This document defines the JSON schema for `state/orchestration.json`, which persists the orchestration state between phases for resume capability.

## Schema Definition

```json
{
  "input_file": "string (required)",
  "current_phase": "string (required)",
  "phase_status": {
    "prd": "string (required)",
    "implement": "string (required)",
    "simplify": "string (required)",
    "review": "string (required)",
    "qa": "string (required)"
  },
  "review_cycle": "integer (required)",
  "qa_cycle": "integer (required)",
  "max_review_cycles": "integer (required)",
  "max_qa_cycles": "integer (required)",
  "skip_simplify": "boolean (required)",
  "skip_qa": "boolean (required)",
  "feature_branch": "string | null",
  "started_at": "string (ISO 8601 datetime, required)",
  "updated_at": "string (ISO 8601 datetime, required)",
  "completed_at": "string | null (ISO 8601 datetime)",
  "error": "string | null"
}
```

## Field Descriptions

### Core Fields

| Field | Type | Description |
|-------|------|-------------|
| `input_file` | string | Path to the original input file (feature idea) |
| `current_phase` | string | The phase currently being executed or last executed |
| `phase_status` | object | Status of each phase (see Phase Status Values) |
| `review_cycle` | integer | Current code review cycle (0-based, incremented each review) |
| `qa_cycle` | integer | Current QA cycle (0-based, incremented each QA run) |
| `max_review_cycles` | integer | Maximum allowed review cycles before proceeding with warnings |
| `max_qa_cycles` | integer | Maximum allowed QA cycles before proceeding with warnings |
| `skip_simplify` | boolean | Whether to skip Phase 3 (code simplification) |
| `skip_qa` | boolean | Whether to skip Phase 5 (QA assessment) |
| `feature_branch` | string | The git branch created for this feature (set after Phase 1) |

### Timestamp Fields

| Field | Type | Description |
|-------|------|-------------|
| `started_at` | string | ISO 8601 datetime when orchestration started |
| `updated_at` | string | ISO 8601 datetime of last state update |
| `completed_at` | string | ISO 8601 datetime when orchestration completed (null if not done) |

### Error Handling

| Field | Type | Description |
|-------|------|-------------|
| `error` | string | Error message if orchestration failed (null if no error) |

## Phase Status Values

Each phase in `phase_status` can have one of these values:

| Status | Description |
|--------|-------------|
| `pending` | Phase has not started yet |
| `running` | Phase is currently executing |
| `completed` | Phase finished successfully |
| `failed` | Phase failed with an error |
| `skipped` | Phase was skipped (due to flag or unavailable dependency) |
| `needs_remediation` | Phase completed but requires returning to Phase 2 |
| `completed_with_warnings` | Phase completed but with warnings (e.g., max cycles reached) |

## Current Phase Values

The `current_phase` field can be one of:

- `prd` - Phase 1: PRD Generation
- `implement` - Phase 2: Implementation
- `simplify` - Phase 3: Code Simplification
- `review` - Phase 4: Code Review
- `qa` - Phase 5: QA Assessment
- `completed` - All phases finished

## Example State File

### Fresh Start

```json
{
    "input_file": "features/user-auth.md",
    "current_phase": "prd",
    "phase_status": {
        "prd": "pending",
        "implement": "pending",
        "simplify": "pending",
        "review": "pending",
        "qa": "pending"
    },
    "review_cycle": 0,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": null,
    "started_at": "2026-01-21T15:00:00Z",
    "updated_at": "2026-01-21T15:00:00Z",
    "completed_at": null,
    "error": null
}
```

### Mid-Workflow (Review Cycle 2)

```json
{
    "input_file": "features/user-auth.md",
    "current_phase": "review",
    "phase_status": {
        "prd": "completed",
        "implement": "completed",
        "simplify": "completed",
        "review": "running",
        "qa": "pending"
    },
    "review_cycle": 2,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "ralph/user-auth",
    "started_at": "2026-01-21T15:00:00Z",
    "updated_at": "2026-01-21T15:45:00Z",
    "completed_at": null,
    "error": null
}
```

### Completed Successfully

```json
{
    "input_file": "features/user-auth.md",
    "current_phase": "completed",
    "phase_status": {
        "prd": "completed",
        "implement": "completed",
        "simplify": "completed",
        "review": "completed",
        "qa": "completed"
    },
    "review_cycle": 1,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "ralph/user-auth",
    "started_at": "2026-01-21T15:00:00Z",
    "updated_at": "2026-01-21T16:30:00Z",
    "completed_at": "2026-01-21T16:30:00Z",
    "error": null
}
```

### Failed State

```json
{
    "input_file": "features/user-auth.md",
    "current_phase": "implement",
    "phase_status": {
        "prd": "completed",
        "implement": "failed",
        "simplify": "pending",
        "review": "pending",
        "qa": "pending"
    },
    "review_cycle": 0,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "ralph/user-auth",
    "started_at": "2026-01-21T15:00:00Z",
    "updated_at": "2026-01-21T15:20:00Z",
    "completed_at": null,
    "error": "Phase implement failed with exit code 1"
}
```

## Resume Behavior

When `--resume` is used, the orchestrator:

1. Loads the existing state file
2. Validates JSON syntax (resets if corrupted)
3. Determines resume point based on `current_phase` and `phase_status`:
   - If `current_phase` is `completed`: Reports already complete, exits
   - If `phase_status[current_phase]` is `running` or `failed`: Retries that phase
   - If `phase_status[current_phase]` is `needs_remediation`: Goes to Phase 2
   - If `phase_status[current_phase]` is `completed`: Advances to next phase
4. Restores configuration (skip flags, max cycles) from state
5. Continues orchestration from the determined point

## State Validation

The orchestrator validates state on load:

1. **JSON syntax**: Must be valid JSON
2. **Required fields**: All fields must be present
3. **Phase values**: `current_phase` must be a valid phase name or "completed"
4. **Status values**: Each phase status must be a valid status string
5. **Numeric bounds**: Cycle counts must be non-negative integers

If validation fails, the orchestrator:
1. Logs a warning about corrupted state
2. Backs up the corrupted file to `state/orchestration.json.corrupted`
3. Resets state (requires re-running without `--resume`)
