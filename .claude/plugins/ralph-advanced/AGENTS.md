# Ralph Advanced Agent Architecture

## Overview

Ralph Advanced is a workflow orchestrator that chains multiple tools into an automated development pipeline. It takes a feature idea as input and produces a fully implemented, reviewed, and QA-verified branch ready for PR.

## Architecture

```
                    ┌─────────────────┐
                    │  Input Feature  │
                    │   (markdown)    │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │   Phase 1: PRD  │
                    │ (unlimited Q&A) │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │  Phase 2: Impl  │
                    │  (Ralph Simple) │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │  Phase 3: Simpl │ (optional)
                    │ (code-simplifier)│
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │  Phase 4: QA    │ (optional)
                    │(browser/API test)│
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │  Phase 5: Review│
                    │(4-agent parallel)│
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │ Phase 6: Confirm│
                    │(user decisions) │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │    Complete     │
                    │  (PR ready)     │
                    └─────────────────┘
```

## Agents

### Phase 1: PRD Agent
- **Skill**: `/prd` (unlimited questions)
- **Purpose**: Convert feature idea into structured user stories
- **Output**: `state/prd.json`
- **Key Behavior**: Asks as many clarifying questions as needed until requirements are fully understood

### Phase 2: Implementation Agent (Ralph Simple)
- **Script**: `ralph-simple/ralph.sh`
- **Purpose**: Implement user stories iteratively
- **Key Behaviors**:
  - Works through stories by priority
  - Commits after each completed story
  - Updates AGENTS.md with discovered patterns (compound-engineering)
  - Re-enters existing branch on remediation loops (no new branch creation)

### Phase 3: Simplification Agent (Optional)
- **Plugin**: code-simplifier
- **Purpose**: Simplify code without changing behavior
- **Key Behaviors**:
  - Runs only if code-simplifier plugin is installed
  - Reverts if tests fail after simplification
  - Skipped via `--skip-simplify` flag

### Phase 4: QA Agent (Optional)
- **Skill**: `/dev-browser` (for UI features)
- **Purpose**: Verify feature works as expected
- **Key Behaviors**:
  - Assesses feature type (UI, API, Backend, Infrastructure, Documentation)
  - Runs appropriate verification (browser, curl, pytest, manual)
  - Skips gracefully if feature is not QA-able
  - Saves findings to `state/qa-findings.json` for Phase 6

### Phase 5: Code Review Agent
- **Command**: `/code-review`
- **Purpose**: 4-agent parallel code review
- **Agents**:
  - Backend API Specialist
  - Backend Infrastructure Specialist
  - Frontend Specialist
  - Architecture Specialist
- **Output**: `tmp/code-reviews/${safe_branch_name}-review.md`
  - Branch name sanitized: slashes (`/`) replaced with dashes (`-`)
  - Example: `ralph/my-feature` → `ralph-my-feature-review.md`
  - Auto-increments with `-{N}` suffix if file exists
- **Key Behavior**: Saves findings to `state/review-findings.json` for Phase 6

### Phase 6: Confirmation Agent
- **Prompt**: `prompts/phase6-confirm.md`
- **Purpose**: Present QA and Review findings to user for decision-making
- **Key Behaviors**:
  - Reads findings from `${RALPH_STATE_DIR}/qa-findings.json` and `${RALPH_STATE_DIR}/review-findings.json`
  - Uses AskUserQuestion tool to present each finding with options: Fix Now, Skip, Defer
  - Groups findings by severity for efficient batch decisions when many findings exist
  - Generates `targeted-fix-prd.json` for user-confirmed fixes only
  - Runs single implementation pass (no remediation loops) for confirmed fixes
  - Saves deferred findings to `${RALPH_STATE_DIR}/deferred-findings.json` for future reference
  - Workflow always completes after Phase 6 regardless of outcome
- **User Decision Options**:
  - **Fix Now**: Include in targeted fix PRD for immediate remediation
  - **Skip**: Acknowledge but don't fix (acceptable as-is)
  - **Defer**: Track for later, don't fix in this workflow
- **Output**: `state/targeted-fix-prd.json` (if fixes confirmed), `state/deferred-findings.json` (if any deferred)

## State Machine

```
PHASES = ["prd", "implement", "simplify", "qa", "review", "confirm"]

PHASE_STATUS:
  - pending    → not started
  - running    → currently executing
  - completed  → finished successfully
  - failed     → error occurred
  - skipped    → intentionally bypassed
  - completed_with_findings → findings passed to Phase 6 for user decision
  - completed_with_warnings → max cycles reached
```

## Key Files

| File | Purpose |
|------|---------|
| `ralph-advanced.sh` | Main orchestration script |
| `state/orchestration.json` | Persistent state for resume |
| `state/prd.json` | Generated PRD from Phase 1 |
| `prompts/phase*.md` | Phase-specific Claude prompts |
| `ralph-simple/ralph.sh` | Bundled implementation loop |
| `ralph-simple/prompt.md` | Implementation agent instructions |

## Commands

| Command | Description |
|---------|-------------|
| `/ralph-advanced <file>` | Start workflow with input file |
| `/commit` | Automated commit (no prompts, no co-author) |
| `/code-review` | 4-agent parallel code review |

## Skills

| Skill | Purpose |
|-------|---------|
| `/prd` | PRD generation with unlimited questions |
| `/compound-engineering` | AGENTS.md update methodology |
| `/dev-browser` | Browser automation for QA |

## Patterns

### Return Codes
- `0` = Success
- `1` = Failure

### Machine-Parseable Output
All phases output structured blocks for orchestrator parsing:
```
---PHASE_RESULT_START---
STATUS=PASSED|FAILED|SKIPPED
...
---PHASE_RESULT_END---
```

### Environment Variables
- `RALPH_STATE_DIR` - Custom state directory (default: `$PLUGIN_DIR/state`). Contains orchestration.json and PRD files.
- `RALPH_SIMPLE_PATH` - Path to ralph-simple script (default: `$PLUGIN_DIR/ralph-simple/ralph.sh`). Override for non-standard installations.
- `RALPH_PRD_FILE` - Path to prd.json for Phase 2
- `RALPH_CONTINUE_MODE` - Set to "true" for remediation re-entry
- `RALPH_PROGRESS_FILE` - Path to progress.txt
- `RALPH_REVIEW_CYCLE` - Current review cycle count (read-only, set by orchestrator)
- `RALPH_MAX_REVIEW_CYCLES` - Maximum review cycles allowed (read-only, set by orchestrator)
- `RALPH_QA_CYCLE` - Current QA cycle count (read-only, set by orchestrator)
- `RALPH_MAX_QA_CYCLES` - Maximum QA cycles allowed (read-only, set by orchestrator)
- `RALPH_TEST_TIMEOUT` - Test timeout in seconds (default: 60)
- `RALPH_LOCK_TIMEOUT` - Timeout in seconds for acquiring state file lock (default: 5). Increase for slow/NFS filesystems.
- `RALPH_ORPHAN_MAX_AGE_SECONDS` - Maximum age in seconds before orphaned lock files are cleaned up (default: 86400 = 24 hours).
- `CLAUDE_TIMEOUT` - Timeout in seconds for Claude CLI commands (default: 3600 = 1 hour). Increase for complex features.
- `TMPDIR` - Respected for temp directory parent location (defaults to /tmp)

### Secure Temp Files
The orchestrator uses secure temporary files to prevent symlink attacks:
- Creates `RALPH_TEMP_DIR` using `mktemp -d` with XXXXXXXXXX template
- All temp files created within secure directory using `create_secure_temp_file()`
- Directory permissions set to 700 (owner-only access)
- Cleanup handled by trap handler on EXIT
- Never use predictable patterns like `$$` (process ID) in temp filenames

### Branch Naming
- Feature branches: `ralph/{feature-slug}`
- Created in Phase 1, reused in remediation loops

### Branch Name Sanitization
When used in file paths, branch names are sanitized:
- Slashes (`/`) are replaced with dashes (`-`) using `tr '/' '-'`
- Example: `ralph/my-feature` → `ralph-my-feature`
- Used for diff and review file naming: `${safe_branch_name}-diff.txt`, `${safe_branch_name}-review.md`

### Commit Messages
Format: `feat: [Story ID] - [Story Title]`
- No co-author attribution
- Auto-push to ralph/* branches

## Testing

### Test Suite Location
- `tests/run-tests.sh` - Main test runner

### Running Tests

```bash
# Run all tests
./tests/run-tests.sh

# Run specific test suite
./tests/run-tests.sh state-management
./tests/run-tests.sh cli-flags
./tests/run-tests.sh phase-prompts
./tests/run-tests.sh resume
./tests/run-tests.sh prerequisites
./tests/run-tests.sh skip-flags
./tests/run-tests.sh remediation-loop
./tests/run-tests.sh plugin-structure
```

### Test Coverage

| Test Suite | Description |
|------------|-------------|
| `plugin-structure` | Verifies plugin manifest, scripts, commands, skills, documentation |
| `state-management` | Tests state initialization, updates, validation, corrupted state handling |
| `cli-flags` | Tests --help, --max-iterations, --skip-simplify, --skip-qa, --resume flags |
| `phase-prompts` | Verifies all phase prompt files exist and contain required content |
| `resume` | Tests resume from completed, running, failed, completed_with_findings states |
| `prerequisites` | Tests git, python3 availability and state directory access |
| `skip-flags` | Tests --skip-simplify and --skip-qa behavior |
| `remediation-loop` | Tests review cycle increment, max cycles, and remediation flow |
| `file-locking` | Tests flock-based state file locking for concurrent access prevention |
| `total-iteration-cap` | Tests MAX_TOTAL_ITERATIONS cap across all remediation cycles |
| `qa-cycle-tracking` | Tests qa_cycle increment and max_qa_cycles handling |
| `qa-output-parsing` | Tests orchestrator grep patterns match Phase 5 output format |
| `exit-code-capture` | Tests proper exit code capture patterns in run_phase() |
| `temp-filename-security` | Tests secure temp file creation with unpredictable names |
| `test-timeouts` | Tests test timeout functionality with configurable duration |

### Test Fixtures
- `tests/fixtures/sample-input.md` - Sample feature request input
- `tests/fixtures/sample-prd.json` - Example PRD format
