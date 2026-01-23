# Orchestration State Schema

This document defines the JSON schema for `state/orchestration.json`, which persists the orchestration state between phases for resume capability.

## Schema Definition

```json
{
  "schema_version": "string (required)",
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
  "total_iterations": "integer (required)",
  "max_total_iterations": "integer (required)",
  "feature_branch": "string | null",
  "started_at": "string (ISO 8601 datetime, required)",
  "updated_at": "string (ISO 8601 datetime, required)",
  "completed_at": "string | null (ISO 8601 datetime)",
  "error": "string | null"
}
```

## Field Descriptions

### Core Fields

| Field                  | Type    | Description                                                   |
| ---------------------- | ------- | ------------------------------------------------------------- |
| `schema_version`       | string  | Schema version for forward compatibility (e.g., "1.0")        |
| `input_file`           | string  | Path to the original input file (feature idea)                |
| `current_phase`        | string  | The phase currently being executed or last executed           |
| `phase_status`         | object  | Status of each phase (see Phase Status Values)                |
| `review_cycle`         | integer | Current code review cycle (0-based, incremented each review)  |
| `qa_cycle`             | integer | Current QA cycle (0-based, incremented each QA run)           |
| `max_review_cycles`    | integer | Maximum allowed review cycles before proceeding with warnings |
| `max_qa_cycles`        | integer | Maximum allowed QA cycles before proceeding with warnings     |
| `skip_simplify`        | boolean | Whether to skip Phase 3 (code simplification)                 |
| `skip_qa`              | boolean | Whether to skip Phase 5 (QA assessment)                       |
| `feature_branch`       | string  | The git branch created for this feature (set after Phase 1)   |
| `total_iterations`     | integer | Total iterations across all remediation cycles (0-based)      |
| `max_total_iterations` | integer | Maximum total iterations allowed before forced completion     |

### Timestamp Fields

| Field          | Type   | Description                                                       |
| -------------- | ------ | ----------------------------------------------------------------- |
| `started_at`   | string | ISO 8601 datetime when orchestration started                      |
| `updated_at`   | string | ISO 8601 datetime of last state update                            |
| `completed_at` | string | ISO 8601 datetime when orchestration completed (null if not done) |

### Error Handling

| Field   | Type   | Description                                              |
| ------- | ------ | -------------------------------------------------------- |
| `error` | string | Error message if orchestration failed (null if no error) |

### Lock File

The orchestrator uses a lock file at `state/.orchestration.lock` to prevent concurrent execution:

| Aspect        | Description                                                    |
| ------------- | -------------------------------------------------------------- |
| **Location**  | `state/.orchestration.lock`                                    |
| **Purpose**   | Prevents multiple instances from running simultaneously        |
| **Mechanism** | Uses `flock` with exclusive lock (file descriptor 9)           |
| **Timeout**   | 5 seconds (configurable via `LOCK_TIMEOUT`)                    |
| **Contents**  | PID of the process holding the lock (for stale lock detection) |

## Phase Status Values

Each phase in `phase_status` can have one of these values:

| Status                    | Description                                                  |
| ------------------------- | ------------------------------------------------------------ |
| `pending`                 | Phase has not started yet                                    |
| `running`                 | Phase is currently executing                                 |
| `completed`               | Phase finished successfully                                  |
| `failed`                  | Phase failed with an error                                   |
| `skipped`                 | Phase was skipped (due to flag or unavailable dependency)    |
| `needs_remediation`       | Phase completed but requires returning to Phase 2            |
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

---

## Parseable Output Block Schema

Each phase produces machine-parseable output blocks that the orchestrator uses to determine next actions. These blocks have **unique prefixes** to avoid ambiguity when parsing.

### Block Format

All blocks follow this structure:

```
---{PHASE}_RESULT_START---
FIELD1=value1
FIELD2=value2
...
---{PHASE}_RESULT_END---
```

### Phase 4: Code Review Result Block

**Block delimiters:** `---PHASE4_RESULT_START---` / `---PHASE4_RESULT_END---`

| Field                       | Type    | Description                                                                  |
| --------------------------- | ------- | ---------------------------------------------------------------------------- |
| `REVIEW_STATUS`             | enum    | `PASSED`, `BLOCKING`, or `MAX_CYCLES_REACHED`                                |
| `REVIEW_FILE`               | string  | Path to the full review document                                             |
| `CRITICAL_COUNT`            | integer | Number of critical issues found                                              |
| `HIGH_COUNT`                | integer | Number of high-severity issues found                                         |
| `MEDIUM_COUNT`              | integer | Number of medium-severity issues found                                       |
| `LOW_COUNT`                 | integer | Number of low-severity issues found                                          |
| `REVIEW_REMEDIATION_NEEDED` | boolean | `true` if remediation loop needed, `false` otherwise                         |
| `REMEDIATION_PRD`           | string  | Path to generated remediation PRD (only when REVIEW_REMEDIATION_NEEDED=true) |
| `WARNING`                   | string  | Warning message (only when REVIEW_STATUS=MAX_CYCLES_REACHED)                 |

**Example - Passed:**

```
---PHASE4_RESULT_START---
REVIEW_STATUS=PASSED
REVIEW_FILE=tmp/code-reviews/feature-branch-review.md
CRITICAL_COUNT=0
HIGH_COUNT=0
MEDIUM_COUNT=0
LOW_COUNT=2
REVIEW_REMEDIATION_NEEDED=false
---PHASE4_RESULT_END---
```

**Example - Needs Remediation:**

```
---PHASE4_RESULT_START---
REVIEW_STATUS=BLOCKING
REVIEW_FILE=tmp/code-reviews/feature-branch-review.md
CRITICAL_COUNT=1
HIGH_COUNT=2
MEDIUM_COUNT=0
LOW_COUNT=1
REVIEW_REMEDIATION_NEEDED=true
REMEDIATION_PRD=state/remediation-prd.json
---PHASE4_RESULT_END---
```

### Phase 5: QA Assessment Result Block

**Block delimiters:** `---PHASE5_RESULT_START---` / `---PHASE5_RESULT_END---`

| Field                   | Type    | Description                                                              |
| ----------------------- | ------- | ------------------------------------------------------------------------ |
| `QA_STATUS`             | enum    | `COMPLETE`, `FAILED`, `SKIPPED`, or `MAX_CYCLES_REACHED`                 |
| `FEATURE_TYPE`          | enum    | `UI`, `API`, `Backend`, `Infrastructure`, `Documentation`, `Other`       |
| `VERIFICATION_METHOD`   | enum    | `Browser`, `API`, `Test`, `Manual`, `None`                               |
| `CHECKS_PASSED`         | integer | Number of acceptance criteria that passed                                |
| `CHECKS_FAILED`         | integer | Number of acceptance criteria that failed                                |
| `ISSUES_FOUND`          | string  | Description of issues (only when QA_STATUS=FAILED)                       |
| `QA_REMEDIATION_NEEDED` | boolean | `true` if remediation loop needed, `false` otherwise                     |
| `REMEDIATION_PRD`       | string  | Path to generated remediation PRD (only when QA_REMEDIATION_NEEDED=true) |
| `SCREENSHOTS`           | string  | Path to evidence screenshots or `N/A`                                    |
| `REASON`                | string  | Reason for skipping (only when QA_STATUS=SKIPPED)                        |
| `WARNING`               | string  | Warning message (only when QA_STATUS=MAX_CYCLES_REACHED)                 |
| `READY_FOR_PR`          | boolean | `true` if feature is ready for pull request                              |

**Example - Complete:**

```
---PHASE5_RESULT_START---
QA_STATUS=COMPLETE
FEATURE_TYPE=UI
VERIFICATION_METHOD=Browser
CHECKS_PASSED=5
CHECKS_FAILED=0
SCREENSHOTS=tmp/qa-evidence.png
QA_REMEDIATION_NEEDED=false
READY_FOR_PR=true
---PHASE5_RESULT_END---
```

**Example - Failed (Needs Remediation):**

```
---PHASE5_RESULT_START---
QA_STATUS=FAILED
FEATURE_TYPE=API
VERIFICATION_METHOD=API
CHECKS_PASSED=3
CHECKS_FAILED=2
ISSUES_FOUND=Endpoint returns 500 on invalid input
QA_REMEDIATION_NEEDED=true
REMEDIATION_PRD=state/qa-remediation-prd.json
---PHASE5_RESULT_END---
```

### Orchestrator Parsing Logic

The orchestrator uses specific grep patterns to detect remediation needs:

**Phase 4 Detection:**

- Pattern: `grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"`
- Checks for blocking issues using structured parseable output fields
- Uses precise patterns to avoid false positives:
  - `BLOCKING=true` - explicit blocking flag from code review
  - `REVIEW_REMEDIATION_NEEDED=true` - explicit remediation signal
  - `CRITICAL_COUNT=[1-9]` or `HIGH_COUNT=[1-9]` - non-zero count of blocking severity findings
- Note: MEDIUM_COUNT is intentionally NOT included - only CRITICAL and HIGH trigger remediation
- Note: Does NOT match bare words like "CRITICAL" to prevent false positives from code comments or documentation

**Phase 5 Detection:**

- Pattern: `grep -qE "(QA_STATUS=FAILED|QA_REMEDIATION_NEEDED=true)"`
- Triggers remediation loop when either pattern matches

### Field Naming Conventions

To avoid ambiguity when grepping output:

| Phase            | Remediation Field           | Prefix    |
| ---------------- | --------------------------- | --------- |
| Phase 4 (Review) | `REVIEW_REMEDIATION_NEEDED` | `REVIEW_` |
| Phase 5 (QA)     | `QA_REMEDIATION_NEEDED`     | `QA_`     |

**Important:** Always use phase-specific prefixes. Do NOT use generic `REMEDIATION_NEEDED` as it causes ambiguity when parsing combined outputs.

### Finding ID Prefixes

When generating remediation PRDs, use distinct ID prefixes to track findings across phases:

| Source                  | ID Prefix | Meaning                   | Example              |
| ----------------------- | --------- | ------------------------- | -------------------- |
| Code Review (Phase 4)   | `REV-`    | REView finding            | `REV-001`, `REV-002` |
| QA Assessment (Phase 5) | `QA-`     | Quality Assurance finding | `QA-001`, `QA-002`   |

**Why distinct prefixes matter:**

- Prevents ID collisions when both review and QA findings exist in the same workflow
- Allows tracing any finding back to its origin phase
- Makes parsing logs and reports unambiguous
- Supports combined reporting across multiple remediation cycles

This ensures findings can be traced back to their origin throughout the remediation workflow.
