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
              ┌──────────────▼──────────────┐
              │                              │
              │  ┌─────────────────────┐     │
              │  │  Phase 2: Implement │◄────┘ (remediation loop)
              │  │  (Ralph Simple)     │
              │  └──────────┬──────────┘
              │             │
              │  ┌──────────▼──────────┐
              │  │  Phase 3: Simplify  │ (optional)
              │  │  (code-simplifier)  │
              │  └──────────┬──────────┘
              │             │
              │  ┌──────────▼──────────┐
    ◄─────────┤  │  Phase 4: Review    │
    if issues │  │  (4-agent parallel) │
              │  └──────────┬──────────┘
              │             │
              │  ┌──────────▼──────────┐
    ◄─────────┤  │  Phase 5: QA        │ (optional)
    if issues │  │  (browser/API test) │
              │  └──────────┬──────────┘
              │             │
              └─────────────┘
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

### Phase 4: Code Review Agent
- **Command**: `/code-review`
- **Purpose**: 4-agent parallel code review
- **Agents**:
  - Backend API Specialist
  - Backend Infrastructure Specialist
  - Frontend Specialist
  - Architecture Specialist
- **Output**: `tmp/code-reviews/review-{N}.md`
- **Key Behavior**: Generates remediation PRD for CRITICAL/HIGH/MEDIUM findings

### Phase 5: QA Agent (Optional)
- **Skill**: `/dev-browser` (for UI features)
- **Purpose**: Verify feature works as expected
- **Key Behaviors**:
  - Assesses feature type (UI, API, Backend, Infrastructure, Documentation)
  - Runs appropriate verification (browser, curl, pytest, manual)
  - Skips gracefully if feature is not QA-able
  - Generates remediation PRD for failures

### Remediation Agent
- **Prompt**: `prompts/remediation-prd.md`
- **Purpose**: Convert review/QA findings into user stories
- **Key Behavior**: Maps severity to priority (CRITICAL=1, HIGH=2, MEDIUM=3)

## State Machine

```
PHASES = ["prd", "implement", "simplify", "review", "qa"]

PHASE_STATUS:
  - pending    → not started
  - running    → currently executing
  - completed  → finished successfully
  - failed     → error occurred
  - skipped    → intentionally bypassed
  - needs_remediation → loop back to Phase 2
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
- `2` = Needs remediation (triggers loop back to Phase 2)

### Machine-Parseable Output
All phases output structured blocks for orchestrator parsing:
```
---PHASE_RESULT_START---
STATUS=PASSED|FAILED|SKIPPED
...
---PHASE_RESULT_END---
```

### Environment Variables
- `RALPH_PRD_FILE` - Path to prd.json for Phase 2
- `RALPH_CONTINUE_MODE` - Set to "true" for remediation re-entry
- `RALPH_PROGRESS_FILE` - Path to progress.txt
- `RALPH_REVIEW_CYCLE` - Current review cycle count
- `RALPH_MAX_REVIEW_CYCLES` - Maximum review cycles allowed

### Branch Naming
- Feature branches: `ralph/{feature-slug}`
- Created in Phase 1, reused in remediation loops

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
| `resume` | Tests resume from completed, running, failed, needs_remediation states |
| `prerequisites` | Tests git, python3 availability and state directory access |
| `skip-flags` | Tests --skip-simplify and --skip-qa behavior |
| `remediation-loop` | Tests review cycle increment, max cycles, and remediation flow |

### Test Fixtures
- `tests/fixtures/sample-input.md` - Sample feature request input
- `tests/fixtures/sample-prd.json` - Example PRD format
