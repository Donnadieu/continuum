# Orchestration State Schema

This document defines the JSON schema for `state/orchestration.json`, which persists the orchestration state between phases for resume capability.

## Schema Version

**Current Version:** 3.0

### Version History

| Version | Description |
|---------|-------------|
| 1.0 | Initial schema with 5 phases (prd, implement, simplify, review, qa) |
| 2.0 | Added confirm phase, linear execution (no remediation loops), qa before review order |
| 3.0 | Added remediation loops with attempt tracking, accepted risks, and user manual fixes |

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
    "qa": "string (required)",
    "review": "string (required)",
    "confirm": "string (required)"
  },
  "review_cycle": "integer (required)",
  "qa_cycle": "integer (required)",
  "confirm_cycle": "integer (required)",
  "max_review_cycles": "integer (required)",
  "max_qa_cycles": "integer (required)",
  "skip_simplify": "boolean (required)",
  "skip_qa": "boolean (required)",
  "feature_branch": "string | null",
  "confirmed_findings": "array (required)",
  "qa_findings_file": "string | null",
  "review_findings_file": "string | null",
  "qa_remediation_attempt": "integer (required, default 0)",
  "review_remediation_attempt": "integer (required, default 0)",
  "max_qa_remediations": "integer (required, default 1)",
  "max_review_remediations": "integer (required, default 1)",
  "qa_findings_resolved": "integer (required, default 0)",
  "qa_findings_total": "integer (required, default 0)",
  "review_findings_resolved": "integer (required, default 0)",
  "review_findings_total": "integer (required, default 0)",
  "accepted_risks": "array (required, default [])",
  "user_manual_fixes": "array (required, default [])",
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
| `schema_version`       | string  | Schema version for forward compatibility (currently "2.0")    |
| `input_file`           | string  | Path to the original input file (feature idea)                |
| `current_phase`        | string  | The phase currently being executed or last executed           |
| `phase_status`         | object  | Status of each phase (see Phase Status Values)                |
| `review_cycle`         | integer | Current code review cycle (0-based, incremented each review)  |
| `qa_cycle`             | integer | Current QA cycle (0-based, incremented each QA run)           |
| `confirm_cycle`        | integer | Current user confirmation cycle (0-based, incremented each confirm phase run) |
| `max_review_cycles`    | integer | Maximum allowed review cycles before proceeding with warnings |
| `max_qa_cycles`        | integer | Maximum allowed QA cycles before proceeding with warnings     |
| `skip_simplify`        | boolean | Whether to skip Phase 3 (code simplification)                 |
| `skip_qa`              | boolean | Whether to skip Phase 4 (QA assessment)                       |
| `feature_branch`       | string  | The git branch created for this feature (set after Phase 1)   |

### Schema 2.0 Fields

| Field                 | Type    | Description                                                                 |
| --------------------- | ------- | --------------------------------------------------------------------------- |
| `confirmed_findings`  | array   | Array of user decisions from Phase 6 (fix/skip/defer for each finding)      |
| `qa_findings_file`    | string  | Path to QA findings JSON file (e.g., "state/qa-findings.json") or null      |
| `review_findings_file`| string  | Path to Review findings JSON file (e.g., "state/review-findings.json") or null |

### Schema 3.0 Fields (Remediation Tracking)

| Field                       | Type    | Default | Description                                                          |
| --------------------------- | ------- | ------- | -------------------------------------------------------------------- |
| `qa_remediation_attempt`    | integer | 0       | Current QA remediation attempt counter (incremented each fix loop)   |
| `review_remediation_attempt`| integer | 0       | Current Review remediation attempt counter (incremented each fix loop)|
| `max_qa_remediations`       | integer | 1       | Maximum QA remediation attempts before passing to Phase 6            |
| `max_review_remediations`   | integer | 1       | Maximum Review remediation attempts before passing to Phase 6        |
| `qa_findings_resolved`      | integer | 0       | Number of QA findings auto-resolved in remediation loops             |
| `qa_findings_total`         | integer | 0       | Total number of QA findings detected                                 |
| `review_findings_resolved`  | integer | 0       | Number of Review findings auto-resolved in remediation loops         |
| `review_findings_total`     | integer | 0       | Total number of Review findings detected                             |
| `accepted_risks`            | array   | []      | Array of findings accepted as known risks by user in Phase 6         |
| `user_manual_fixes`         | array   | []      | Array of findings fixed via user-provided instructions in Phase 6    |

**accepted_risks array item structure:**

```json
{
  "id": "string (finding ID, e.g., QA-001)",
  "severity": "string (CRITICAL|HIGH|MEDIUM|LOW)",
  "title": "string (finding title)",
  "reason": "string (why user accepted this risk)",
  "accepted_at": "string (ISO 8601 datetime)"
}
```

**user_manual_fixes array item structure:**

```json
{
  "id": "string (finding ID, e.g., REV-002)",
  "severity": "string (CRITICAL|HIGH|MEDIUM|LOW)",
  "title": "string (finding title)",
  "instructions": "string (user-provided fix instructions)",
  "fixed_at": "string (ISO 8601 datetime)"
}
```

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
| `completed_with_findings` | Phase found issues that will be addressed in Phase 6         |
| `failed`                  | Phase failed with an error                                   |
| `skipped`                 | Phase was skipped (due to flag or unavailable dependency)    |
| `completed_with_warnings` | Phase completed but with warnings (e.g., max cycles reached) |

**Note:** In schema 2.0, `needs_remediation` is no longer used. Phases that find issues use `completed_with_findings` and pass findings to Phase 6 (User Confirmation) for user decision.

## Current Phase Values

The `current_phase` field can be one of (in execution order):

- `prd` - Phase 1: PRD Generation
- `implement` - Phase 2: Implementation
- `simplify` - Phase 3: Code Simplification
- `qa` - Phase 4: QA Assessment
- `review` - Phase 5: Code Review
- `confirm` - Phase 6: User Confirmation
- `completed` - All phases finished

**Schema 2.0 Phase Order:** QA runs before Review (Phase 4 before Phase 5). This allows automated testing to occur before human-oriented code review.

## Example State File

### Fresh Start

```json
{
  "schema_version": "3.0",
  "input_file": "features/user-auth.md",
  "current_phase": "prd",
  "phase_status": {
    "prd": "pending",
    "implement": "pending",
    "simplify": "pending",
    "qa": "pending",
    "review": "pending",
    "confirm": "pending"
  },
  "review_cycle": 0,
  "qa_cycle": 0,
  "confirm_cycle": 0,
  "max_review_cycles": 5,
  "max_qa_cycles": 3,
  "skip_simplify": false,
  "skip_qa": false,
  "feature_branch": null,
  "confirmed_findings": [],
  "qa_findings_file": null,
  "review_findings_file": null,
  "qa_remediation_attempt": 0,
  "review_remediation_attempt": 0,
  "max_qa_remediations": 1,
  "max_review_remediations": 1,
  "qa_findings_resolved": 0,
  "qa_findings_total": 0,
  "review_findings_resolved": 0,
  "review_findings_total": 0,
  "accepted_risks": [],
  "user_manual_fixes": [],
  "started_at": "2026-01-21T15:00:00Z",
  "updated_at": "2026-01-21T15:00:00Z",
  "completed_at": null,
  "error": null
}
```

### Mid-Workflow (QA Found Issues, Remediation Attempted)

```json
{
  "schema_version": "3.0",
  "input_file": "features/user-auth.md",
  "current_phase": "review",
  "phase_status": {
    "prd": "completed",
    "implement": "completed",
    "simplify": "completed",
    "qa": "completed_with_findings",
    "review": "running",
    "confirm": "pending"
  },
  "review_cycle": 0,
  "qa_cycle": 1,
  "confirm_cycle": 0,
  "max_review_cycles": 5,
  "max_qa_cycles": 3,
  "skip_simplify": false,
  "skip_qa": false,
  "feature_branch": "ralph/user-auth",
  "confirmed_findings": [],
  "qa_findings_file": "state/qa-findings.json",
  "review_findings_file": null,
  "qa_remediation_attempt": 1,
  "review_remediation_attempt": 0,
  "max_qa_remediations": 1,
  "max_review_remediations": 1,
  "qa_findings_resolved": 2,
  "qa_findings_total": 3,
  "review_findings_resolved": 0,
  "review_findings_total": 0,
  "accepted_risks": [],
  "user_manual_fixes": [],
  "started_at": "2026-01-21T15:00:00Z",
  "updated_at": "2026-01-21T15:45:00Z",
  "completed_at": null,
  "error": null
}
```

### User Confirmation Phase (With Findings and Accepted Risks)

```json
{
  "schema_version": "3.0",
  "input_file": "features/user-auth.md",
  "current_phase": "confirm",
  "phase_status": {
    "prd": "completed",
    "implement": "completed",
    "simplify": "completed",
    "qa": "completed_with_findings",
    "review": "completed_with_findings",
    "confirm": "running"
  },
  "review_cycle": 1,
  "qa_cycle": 1,
  "confirm_cycle": 1,
  "max_review_cycles": 5,
  "max_qa_cycles": 3,
  "skip_simplify": false,
  "skip_qa": false,
  "feature_branch": "ralph/user-auth",
  "confirmed_findings": [
    {"id": "QA-001", "decision": "fix", "severity": "HIGH", "title": "Login button not visible on mobile"},
    {"id": "REV-001", "decision": "skip", "severity": "MEDIUM", "title": "Add comments to auth module"}
  ],
  "qa_findings_file": "state/qa-findings.json",
  "review_findings_file": "state/review-findings.json",
  "qa_remediation_attempt": 1,
  "review_remediation_attempt": 1,
  "max_qa_remediations": 1,
  "max_review_remediations": 1,
  "qa_findings_resolved": 2,
  "qa_findings_total": 3,
  "review_findings_resolved": 1,
  "review_findings_total": 3,
  "accepted_risks": [
    {"id": "REV-003", "severity": "LOW", "title": "Variable naming could be improved", "reason": "User accepted as known risk", "accepted_at": "2026-01-21T16:00:00Z"}
  ],
  "user_manual_fixes": [],
  "started_at": "2026-01-21T15:00:00Z",
  "updated_at": "2026-01-21T16:00:00Z",
  "completed_at": null,
  "error": null
}
```

### Completed Successfully

```json
{
  "schema_version": "3.0",
  "input_file": "features/user-auth.md",
  "current_phase": "completed",
  "phase_status": {
    "prd": "completed",
    "implement": "completed",
    "simplify": "completed",
    "qa": "completed",
    "review": "completed",
    "confirm": "completed"
  },
  "review_cycle": 1,
  "qa_cycle": 1,
  "confirm_cycle": 1,
  "max_review_cycles": 5,
  "max_qa_cycles": 3,
  "skip_simplify": false,
  "skip_qa": false,
  "feature_branch": "ralph/user-auth",
  "confirmed_findings": [],
  "qa_findings_file": null,
  "review_findings_file": null,
  "qa_remediation_attempt": 1,
  "review_remediation_attempt": 1,
  "max_qa_remediations": 1,
  "max_review_remediations": 1,
  "qa_findings_resolved": 2,
  "qa_findings_total": 2,
  "review_findings_resolved": 1,
  "review_findings_total": 1,
  "accepted_risks": [],
  "user_manual_fixes": [],
  "started_at": "2026-01-21T15:00:00Z",
  "updated_at": "2026-01-21T16:30:00Z",
  "completed_at": "2026-01-21T16:30:00Z",
  "error": null
}
```

### Failed State

```json
{
  "schema_version": "3.0",
  "input_file": "features/user-auth.md",
  "current_phase": "implement",
  "phase_status": {
    "prd": "completed",
    "implement": "failed",
    "simplify": "pending",
    "qa": "pending",
    "review": "pending",
    "confirm": "pending"
  },
  "review_cycle": 0,
  "qa_cycle": 0,
  "confirm_cycle": 0,
  "max_review_cycles": 5,
  "max_qa_cycles": 3,
  "skip_simplify": false,
  "skip_qa": false,
  "feature_branch": "ralph/user-auth",
  "confirmed_findings": [],
  "qa_findings_file": null,
  "review_findings_file": null,
  "qa_remediation_attempt": 0,
  "review_remediation_attempt": 0,
  "max_qa_remediations": 1,
  "max_review_remediations": 1,
  "qa_findings_resolved": 0,
  "qa_findings_total": 0,
  "review_findings_resolved": 0,
  "review_findings_total": 0,
  "accepted_risks": [],
  "user_manual_fixes": [],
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
3. Validates schema version compatibility (major version must match expected)
4. Determines resume point based on `current_phase` and `phase_status`:
   - If `current_phase` is `completed`: Reports already complete, exits
   - If `phase_status[current_phase]` is `running` or `failed`: Retries that phase
   - If `phase_status[current_phase]` is `completed` or `completed_with_findings`: Advances to next phase
5. Restores configuration (skip flags, max cycles) from state
6. Continues orchestration from the determined point

**Note:** In schema 2.0, phases with findings proceed to the next phase (rather than looping back). User confirmation for all findings happens in Phase 6 (confirm).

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

### Phase 4: QA Assessment Result Block

**Block delimiters:** `---PHASE4_RESULT_START---` / `---PHASE4_RESULT_END---`

| Field                 | Type    | Description                                                                |
| --------------------- | ------- | -------------------------------------------------------------------------- |
| `QA_STATUS`           | enum    | `COMPLETE`, `FINDINGS`, or `SKIPPED`                                       |
| `FEATURE_TYPE`        | enum    | `UI`, `API`, `Backend`, `Infrastructure`, `Documentation`, `Other`         |
| `VERIFICATION_METHOD` | enum    | `Browser`, `API`, `Test`, `Manual`, `None`                                 |
| `CHECKS_PASSED`       | integer | Number of acceptance criteria that passed                                  |
| `CHECKS_FAILED`       | integer | Number of acceptance criteria that failed                                  |
| `ISSUES_FOUND`        | string  | Description of issues (only when QA_STATUS=FINDINGS)                       |
| `FINDINGS_FILE`       | string  | Path to findings JSON file (only when QA_STATUS=FINDINGS)                  |
| `SCREENSHOTS`         | string  | Path to evidence screenshots or `N/A`                                      |
| `REASON`              | string  | Reason for skipping (only when QA_STATUS=SKIPPED)                          |

**Example - Complete (No Issues):**

```
---PHASE4_RESULT_START---
QA_STATUS=COMPLETE
FEATURE_TYPE=UI
VERIFICATION_METHOD=Browser
CHECKS_PASSED=5
CHECKS_FAILED=0
SCREENSHOTS=tmp/qa-evidence.png
---PHASE4_RESULT_END---
```

**Example - Findings Found:**

```
---PHASE4_RESULT_START---
QA_STATUS=FINDINGS
FEATURE_TYPE=API
VERIFICATION_METHOD=API
CHECKS_PASSED=3
CHECKS_FAILED=2
ISSUES_FOUND=Endpoint returns 500 on invalid input
FINDINGS_FILE=state/qa-findings.json
---PHASE4_RESULT_END---
```

### Phase 5: Code Review Result Block

**Block delimiters:** `---PHASE5_RESULT_START---` / `---PHASE5_RESULT_END---`

| Field           | Type    | Description                                               |
| --------------- | ------- | --------------------------------------------------------- |
| `REVIEW_STATUS` | enum    | `CLEAN` or `FINDINGS`                                     |
| `REVIEW_FILE`   | string  | Path to the full review document                          |
| `CRITICAL_COUNT`| integer | Number of critical issues found                           |
| `HIGH_COUNT`    | integer | Number of high-severity issues found                      |
| `MEDIUM_COUNT`  | integer | Number of medium-severity issues found                    |
| `LOW_COUNT`     | integer | Number of low-severity issues found                       |
| `FINDINGS_FILE` | string  | Path to findings JSON file (only when REVIEW_STATUS=FINDINGS) |

**Example - Clean (No Issues):**

```
---PHASE5_RESULT_START---
REVIEW_STATUS=CLEAN
REVIEW_FILE=tmp/code-reviews/feature-branch-review.md
CRITICAL_COUNT=0
HIGH_COUNT=0
MEDIUM_COUNT=0
LOW_COUNT=2
---PHASE5_RESULT_END---
```

**Example - Findings Found:**

```
---PHASE5_RESULT_START---
REVIEW_STATUS=FINDINGS
REVIEW_FILE=tmp/code-reviews/feature-branch-review.md
CRITICAL_COUNT=1
HIGH_COUNT=2
MEDIUM_COUNT=0
LOW_COUNT=1
FINDINGS_FILE=state/review-findings.json
---PHASE5_RESULT_END---
```

### Phase 6: User Confirmation Result Block

**Block delimiters:** `---PHASE6_RESULT_START---` / `---PHASE6_RESULT_END---`

| Field            | Type    | Description                                                   |
| ---------------- | ------- | ------------------------------------------------------------- |
| `CONFIRM_STATUS` | enum    | `COMPLETE`, `FIXES_APPLIED`, `ALL_SKIPPED`, or `ALL_DEFERRED` |
| `FIXES_COUNT`    | integer | Number of findings user chose to fix                          |
| `SKIPPED_COUNT`  | integer | Number of findings user chose to skip                         |
| `DEFERRED_COUNT` | integer | Number of findings user chose to defer                        |
| `TARGETED_PRD`   | string  | Path to targeted fix PRD (only when FIXES_COUNT > 0)          |

**Example - Complete (No Findings):**

```
---PHASE6_RESULT_START---
CONFIRM_STATUS=COMPLETE
FIXES_COUNT=0
SKIPPED_COUNT=0
DEFERRED_COUNT=0
---PHASE6_RESULT_END---
```

**Example - Fixes Applied:**

```
---PHASE6_RESULT_START---
CONFIRM_STATUS=FIXES_APPLIED
FIXES_COUNT=2
SKIPPED_COUNT=1
DEFERRED_COUNT=0
TARGETED_PRD=state/targeted-fix-prd.json
---PHASE6_RESULT_END---
```

### Orchestrator Parsing Logic

In schema 2.0, phases detect findings but do NOT trigger remediation loops. Instead, findings are saved to state files and processed in Phase 6.

**Phase 4 (QA) Detection:**

- Pattern: `grep -qE "QA_STATUS=FINDINGS"`
- If matched: saves path to `qa_findings_file` in state, marks phase as `completed_with_findings`
- Proceeds to Phase 5 (Review) regardless

**Phase 5 (Review) Detection:**

- Pattern: `grep -qE "REVIEW_STATUS=FINDINGS"`
- If matched: saves path to `review_findings_file` in state, marks phase as `completed_with_findings`
- Proceeds to Phase 6 (Confirm) regardless

**Phase 6 (Confirm) Detection:**

- Reads findings from `qa_findings_file` and `review_findings_file` in state
- Presents each finding to user via `AskUserQuestion`
- Records decisions in `confirmed_findings` array
- Generates `targeted-fix-prd.json` with user-approved fixes only
- Runs single implementation pass if any fixes confirmed
- Workflow completes after Phase 6 (no looping)

### Field Naming Conventions

| Phase               | Findings Field       | Status Field      | Phase Number |
| ------------------- | -------------------- | ----------------- | ------------ |
| Phase 4 (QA)        | `FINDINGS_FILE`      | `QA_STATUS`       | 4            |
| Phase 5 (Review)    | `FINDINGS_FILE`      | `REVIEW_STATUS`   | 5            |
| Phase 6 (Confirm)   | `TARGETED_PRD`       | `CONFIRM_STATUS`  | 6            |

### Finding ID Prefixes

When collecting findings, use distinct ID prefixes to track findings across phases:

| Source                  | ID Prefix | Meaning                   | Example              |
| ----------------------- | --------- | ------------------------- | -------------------- |
| QA Assessment (Phase 4) | `QA-`     | Quality Assurance finding | `QA-001`, `QA-002`   |
| Code Review (Phase 5)   | `REV-`    | REView finding            | `REV-001`, `REV-002` |

**Why distinct prefixes matter:**

- Prevents ID collisions when both QA and review findings exist
- Allows tracing any finding back to its origin phase
- Makes parsing logs and reports unambiguous
- Supports user decision tracking in Phase 6

This ensures findings can be traced back to their origin throughout the confirmation workflow.
