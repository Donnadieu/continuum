# PRD: Ralph Advanced Plugin Security and Quality Fixes

## Introduction

The ralph-advanced plugin underwent a comprehensive 4-agent code review that identified 4 Critical, 19 High, and 38 Medium priority issues across security, compatibility, stability, testing, and documentation. This PRD addresses all Critical, High, and Medium issues to make the plugin production-ready for standard Claude Code environments.

Key areas of concern:
- **Security**: Command injection vulnerabilities and unsafe permission bypasses
- **Compatibility**: Hardcoded Amp-specific paths that break standard Claude Code
- **Stability**: Race conditions, missing iteration caps, and inconsistent state tracking
- **Testing**: Incomplete isolation, missing coverage, and unsafe test patterns
- **Documentation**: Inaccurate diagrams, undocumented features, and parsing mismatches

## Goals

- Eliminate all command injection and code execution vulnerabilities
- Make `--dangerously-skip-permissions` opt-in with clear documentation of risks
- Remove all Amp-specific paths for standard Claude Code compatibility
- Prevent state corruption through file locking and iteration caps
- Achieve comprehensive test coverage with proper isolation and timeouts
- Ensure all documentation accurately reflects actual implementation

## User Stories

### US-001: Make Permission Bypass Opt-In
**Description:** As a plugin user, I want dangerous permission bypasses to be opt-in so that I don't accidentally run with elevated privileges.

**Acceptance Criteria:**
- [ ] Add `--skip-permissions` CLI flag (default: false)
- [ ] Remove hardcoded `--dangerously-skip-permissions` from all 6 locations in `ralph-advanced.sh` (lines 482, 512, 551, 581, 615, 657)
- [ ] When `--skip-permissions` is NOT set, use `--allowedTools` with phase-specific tool lists
- [ ] Document security implications in README.md with clear warning
- [ ] Add confirmation prompt when `--skip-permissions` is used
- [ ] Tests pass with default (safe) configuration

### US-002: Fix Command Injection in get_json_field
**Description:** As a developer, I need the `get_json_field` function to be safe from injection so that malicious filenames cannot execute code.

**Acceptance Criteria:**
- [ ] Refactor `ralph-simple/ralph.sh` line 76 to use heredoc with argument passing
- [ ] Replace `python3 -c "import json; print(json.load(open('$file'))..."` pattern
- [ ] New implementation passes file path via `sys.argv` not string interpolation
- [ ] Add test case with filename containing Python metacharacters
- [ ] Existing functionality unchanged for normal inputs

### US-003: Fix Shell Variable Injection in Test Heredocs
**Description:** As a developer, I need test files to use safe heredoc patterns so that paths with special characters don't cause code execution.

**Acceptance Criteria:**
- [ ] Convert all `python3 << EOF` with variable interpolation to single-quoted `'EOF'`
- [ ] Pass variables via `sys.argv` instead of shell interpolation
- [ ] Fix affected locations: lines 240-249, 307-320, and all similar patterns in `tests/run-tests.sh`
- [ ] Add test with path containing quotes, backticks, and dollar signs
- [ ] All existing tests still pass

### US-004: Add Strict Shell Options to ralph-simple
**Description:** As a developer, I need ralph-simple to fail fast on errors so that unset variables and pipeline failures are caught.

**Acceptance Criteria:**
- [ ] Change `set -e` to `set -euo pipefail` in `ralph-simple/ralph.sh`
- [ ] Fix any unset variable references that break with `-u`
- [ ] Ensure all pipelines handle failures correctly
- [ ] Add trap for cleanup on error
- [ ] Tests pass with strict options enabled

### US-005: Remove Amp-Specific Path from Phase 3
**Description:** As a Claude Code user, I need Phase 3 to work without Amp-specific paths so the plugin runs in standard environments.

**Acceptance Criteria:**
- [ ] Remove `$HOME/.config/amp/plugins/code-simplifier` reference from `prompts/phase3-simplify.md` line 28
- [ ] Replace with standard Claude Code skill invocation pattern
- [ ] Document how to configure custom simplifier path if needed
- [ ] Phase 3 executes successfully in standard Claude Code
- [ ] Add environment detection fallback if path doesn't exist

### US-006: Remove Amp-Specific Path from Phase 5
**Description:** As a Claude Code user, I need Phase 5 QA to work without Amp-specific paths so browser verification runs correctly.

**Acceptance Criteria:**
- [ ] Remove `$HOME/.config/amp/skills/dev-browser/server.sh` reference from `prompts/phase5-qa.md` lines 71-72
- [ ] Replace with standard Claude Code dev-browser skill invocation
- [ ] Make browser verification conditional on skill availability
- [ ] Phase 5 executes successfully in standard Claude Code
- [ ] Document browser skill requirements clearly

### US-007: Add File Locking for State Management
**Description:** As a user running multiple instances, I need state file operations to be atomic so concurrent runs don't corrupt state.

**Acceptance Criteria:**
- [ ] Implement `flock` wrapper for all state file reads in `ralph-advanced.sh`
- [ ] Implement `flock` wrapper for all state file writes
- [ ] Add lock timeout (5 seconds) with clear error message
- [ ] Detect and report when another instance is running
- [ ] Add test for concurrent access prevention

### US-008: Add Total Iteration Cap
**Description:** As a user, I need a maximum iteration limit across all remediation cycles so the workflow cannot loop indefinitely.

**Acceptance Criteria:**
- [ ] Add `--max-total-iterations` CLI flag (default: 20)
- [ ] Track total iterations across review and QA cycles combined
- [ ] Exit with clear error when cap reached
- [ ] Include iteration count in state file
- [ ] Document the cap and how to adjust it

### US-009: Fix QA Cycle Tracking
**Description:** As a developer, I need `qa_cycle` to increment correctly so cycle limits work properly.

**Acceptance Criteria:**
- [ ] Add `qa_cycle` increment in `run_phase_5_qa()` function
- [ ] Match the pattern used in `run_phase_4_review()` for `review_cycle`
- [ ] Verify cycle count persists correctly in state file
- [ ] Add test verifying qa_cycle increments each iteration

### US-010: Fix QA Output Parsing Mismatch
**Description:** As a developer, I need the orchestrator to correctly detect QA failures so remediation triggers properly.

**Acceptance Criteria:**
- [ ] Update orchestrator grep pattern from `QA_FAIL|NEEDS_FIX` to include `QA_STATUS=FAILED`
- [ ] OR update Phase 5 prompt to output `QA_FAIL` instead of `QA_STATUS=FAILED`
- [ ] Document the expected output format in both locations
- [ ] Add test verifying QA failure detection works
- [ ] Verify remediation cycle triggers on QA failure

### US-011: Fix Exit Code Capture Pattern
**Description:** As a developer, I need exit codes captured correctly so phase success/failure is properly detected.

**Acceptance Criteria:**
- [ ] Fix exit code capture at `ralph-advanced.sh` lines 482-483
- [ ] Ensure `$?` is captured before any other command runs
- [ ] Add explicit return code handling for each phase
- [ ] Test that exit code 0, 1, and 2 are handled correctly

### US-012: Fix Temp Filename Predictability
**Description:** As a security-conscious user, I need temp filenames to be unpredictable so they cannot be targeted by attackers.

**Acceptance Criteria:**
- [ ] Replace predictable temp filename fallback at line 45
- [ ] Use `mktemp` with template for all temp files
- [ ] Ensure temp directory has secure permissions (700)
- [ ] Clean up temp files in trap handler

### US-013: Add Phase 2 Prompt Fallback
**Description:** As a user, I need Phase 2 to handle missing prompt files gracefully so the workflow doesn't silently skip implementation.

**Acceptance Criteria:**
- [ ] Add explicit check for `phase2-implement.md` existence
- [ ] Provide clear error message if prompt file missing
- [ ] Optionally: provide inline default prompt as fallback
- [ ] Add test verifying behavior when prompt file missing

### US-014: Add Branch Name Validation
**Description:** As a user, I need branch names from prd.json validated so invalid names don't cause git failures.

**Acceptance Criteria:**
- [ ] Validate branch name extracted from prd.json
- [ ] Check for invalid git branch characters
- [ ] Sanitize or reject invalid names with clear error
- [ ] Add test with invalid branch name in prd.json

### US-015: Handle Orphaned Temp Files on SIGKILL
**Description:** As a user, I need temp file cleanup to be robust so disk space isn't consumed by orphaned files.

**Acceptance Criteria:**
- [ ] Add startup check for orphaned temp files from previous runs
- [ ] Clean up files older than 24 hours automatically
- [ ] Log when orphaned files are cleaned
- [ ] Document manual cleanup procedure

### US-016: Fix Test Isolation
**Description:** As a developer, I need tests to not modify real plugin state so test failures don't corrupt production data.

**Acceptance Criteria:**
- [ ] Create isolated test directory for all state files
- [ ] Never read/write to `$PLUGIN_DIR/state/orchestration.json` during tests
- [ ] Use `mktemp -d` for test state directory
- [ ] Clean up test directories even on test failure
- [ ] Add trap handler for test cleanup

### US-017: Add Tests for Core Functions
**Description:** As a developer, I need direct tests for `get_state()` and `update_state()` so core functionality is verified.

**Acceptance Criteria:**
- [ ] Add unit test for `get_state()` with valid state file
- [ ] Add unit test for `get_state()` with missing state file
- [ ] Add unit test for `update_state()` with various field types
- [ ] Test atomic write behavior (temp file + mv)
- [ ] Test error handling for corrupted JSON

### US-018: Add Phase 2 Prompt Existence Test
**Description:** As a developer, I need a test verifying `phase2-implement.md` exists so the fallback code path is covered.

**Acceptance Criteria:**
- [ ] Add test asserting `prompts/phase2-implement.md` exists
- [ ] Add test for fallback behavior when file missing
- [ ] Include in plugin structure validation tests

### US-019: Fix rm -rf Safety in Tests
**Description:** As a developer, I need `rm -rf` commands in tests to be safe so unset variables don't cause catastrophic deletion.

**Acceptance Criteria:**
- [ ] Replace `rm -rf "$TMP_DIR"/*` with safer pattern
- [ ] Add explicit check that TMP_DIR is set and non-empty
- [ ] Use `[[ -n "$TMP_DIR" ]] && rm -rf "$TMP_DIR"/*` pattern
- [ ] Add test verifying safety check works

### US-020: Add Test Timeouts
**Description:** As a developer, I need test timeouts so hanging tests don't block CI indefinitely.

**Acceptance Criteria:**
- [ ] Add `timeout` wrapper to test execution
- [ ] Default timeout: 60 seconds per test
- [ ] Configurable via environment variable
- [ ] Clear error message when timeout reached
- [ ] Kill child processes on timeout

### US-021: Add Edge Case Test Fixtures
**Description:** As a developer, I need test fixtures with edge cases so unusual inputs are handled correctly.

**Acceptance Criteria:**
- [ ] Add fixture with special characters in paths
- [ ] Add fixture with very long branch names
- [ ] Add fixture with unicode in PRD content
- [ ] Add fixture with empty/minimal prd.json
- [ ] Add fixture with maximum cycles reached

### US-022: Refactor Hardcoded Test Data
**Description:** As a developer, I need test data centralized so changes don't require updates in multiple places.

**Acceptance Criteria:**
- [ ] Create `tests/fixtures/` directory
- [ ] Move all hardcoded JSON to fixture files
- [ ] Create helper function to load fixtures
- [ ] Update all tests to use fixture loader
- [ ] Document fixture format and usage

### US-023: Fix README File Structure Diagram
**Description:** As a user, I need the README to show accurate file structure so I can navigate the plugin correctly.

**Acceptance Criteria:**
- [ ] Update file structure diagram to match actual layout
- [ ] Add missing `--max-qa-cycles` to CLI options table
- [ ] Verify all listed paths exist
- [ ] Add any missing files/directories

### US-024: Fix AGENTS.md Code Review Path
**Description:** As a developer, I need AGENTS.md to show correct output paths so I know where to find review files.

**Acceptance Criteria:**
- [ ] Change `tmp/code-reviews/review-{N}.md` to `${safe_branch_name}-review.md`
- [ ] Document the branch name sanitization logic
- [ ] Add example output path

### US-025: Document Promise Tag Format
**Description:** As a user, I need the `<promise>COMPLETE</promise>` tag documented so I understand how to signal completion.

**Acceptance Criteria:**
- [ ] Add section to README explaining the promise tag
- [ ] Document in `ralph-simple/prompt.md` inline
- [ ] Explain when and why to use it
- [ ] Show example usage

### US-026: Document Tool Availability
**Description:** As a user, I need to know which tools are required so I don't encounter unexpected failures.

**Acceptance Criteria:**
- [ ] Document `AskUserQuestion` tool requirement in Phase 1
- [ ] List all required Claude Code tools per phase
- [ ] Note which tools are optional vs required
- [ ] Add compatibility section to README

### US-027: Set Environment Variables for Cycle Tracking
**Description:** As a developer, I need cycle environment variables set so prompts can access them.

**Acceptance Criteria:**
- [ ] Export `RALPH_REVIEW_CYCLE` before Phase 4
- [ ] Export `RALPH_QA_CYCLE` before Phase 5
- [ ] Read values from state file
- [ ] Document environment variables in README
- [ ] Add test verifying env vars are set

### US-028: Fix Phase 2 Reference in Phase 1 Prompt
**Description:** As a user, I need Phase 1 to correctly reference Phase 2 so the workflow is clear.

**Acceptance Criteria:**
- [ ] Add Phase 2 file reference to `prompts/phase1-prd.md`
- [ ] Ensure transition instructions are clear
- [ ] Verify phase handoff documentation is consistent

### US-029: Document PRD Backup and Restoration
**Description:** As a user, I need to understand how PRD backups work so I can recover from mistakes.

**Acceptance Criteria:**
- [ ] Document where original PRD is backed up
- [ ] Document how to restore from backup
- [ ] Add restoration command to README
- [ ] Verify backup actually occurs in code

### US-030: Fix Parseable Block Field Duplication
**Description:** As a developer, I need parseable output blocks to have unique fields so parsing is unambiguous.

**Acceptance Criteria:**
- [ ] Audit all parseable blocks for duplicate `REMEDIATION_NEEDED` fields
- [ ] Ensure each block has unique field names
- [ ] Document the parseable block schema
- [ ] Add validation for block format in tests

### US-031: Fix ID Prefix Collision
**Description:** As a developer, I need finding IDs to be unique so they can be tracked across phases.

**Acceptance Criteria:**
- [ ] Use distinct prefixes: `REV-001` for review, `QA-001` for QA
- [ ] OR use phase prefix: `P4-001`, `P5-001`
- [ ] Document ID format in relevant prompts
- [ ] Ensure IDs are unique across entire workflow

### US-032: Fix State File Location Documentation
**Description:** As a user, I need consistent documentation of state file location so I can debug issues.

**Acceptance Criteria:**
- [ ] Audit all docs for state file path references
- [ ] Standardize on single path format
- [ ] Update README, AGENTS.md, and prompts
- [ ] Add state file location to --help output

### US-033: Document Environment Variable Fallbacks
**Description:** As a user, I need to know what happens when env vars are missing so I can configure correctly.

**Acceptance Criteria:**
- [ ] Document all environment variables used
- [ ] Specify default values for each
- [ ] Document behavior when unset
- [ ] Add to README configuration section

### US-034: Fix Error Message Escaping
**Description:** As a developer, I need error messages to escape user content so log injection is prevented.

**Acceptance Criteria:**
- [ ] Fix unescaped content in error message at line 494
- [ ] Review all `log_error` calls for escaping
- [ ] Use printf with format string instead of echo
- [ ] Add test with malicious content in error path

### US-035: Fix Grep Pattern False Positives
**Description:** As a developer, I need severity detection grep patterns to be precise so false positives don't trigger wrong behavior.

**Acceptance Criteria:**
- [ ] Review grep patterns for severity detection
- [ ] Use word boundaries or anchors where appropriate
- [ ] Test with content that could cause false positives
- [ ] Document expected patterns in comments

### US-036: Scope Exported Environment Variables
**Description:** As a developer, I need environment variables scoped to prevent leakage to child processes that don't need them.

**Acceptance Criteria:**
- [ ] Audit all `export` statements
- [ ] Use subshells for temporary exports where possible
- [ ] Unset variables after use where appropriate
- [ ] Document intentionally exported variables

## Functional Requirements

### Security
- FR-1: The `--dangerously-skip-permissions` flag must be opt-in via `--skip-permissions` CLI argument
- FR-2: When `--skip-permissions` is not set, Claude sessions must use `--allowedTools` with phase-specific tool lists
- FR-3: All Python invocations must use heredoc with `sys.argv` argument passing, never string interpolation
- FR-4: All shell scripts must use `set -euo pipefail` for strict error handling
- FR-5: All temp files must use `mktemp` with secure permissions

### Compatibility
- FR-6: The plugin must not reference any Amp-specific paths
- FR-7: All skill invocations must use standard Claude Code patterns
- FR-8: Browser verification must be conditional on skill availability

### Stability
- FR-9: State file operations must use `flock` for atomic read/write
- FR-10: Total iterations across all cycles must be capped (default: 20)
- FR-11: Both `review_cycle` and `qa_cycle` must increment correctly
- FR-12: Exit codes must be captured immediately after command execution

### Testing
- FR-13: Tests must not modify files outside the test directory
- FR-14: All tests must have a timeout (default: 60 seconds)
- FR-15: Core functions `get_state()` and `update_state()` must have direct unit tests
- FR-16: Test fixtures must cover edge cases (special chars, unicode, long names)

### Documentation
- FR-17: README file structure must match actual implementation
- FR-18: All parseable output formats must be documented
- FR-19: All environment variables must be documented with defaults
- FR-20: All required tools per phase must be listed

## Non-Goals

- No new features - this is purely fixing existing issues
- No changes to the overall workflow architecture
- No changes to the phase structure or ordering
- No migration path for existing Amp users - they must update configs
- No backward compatibility with older state file formats
- No graphical UI or web interface

## Technical Considerations

### File Locking Implementation
```bash
exec 200>"$STATE_FILE.lock"
flock -w 5 200 || { echo "Could not acquire lock"; exit 1; }
# ... read/write state ...
flock -u 200
```

### Safe Python Heredoc Pattern
```bash
python3 - "$file" "$field" << 'EOF'
import sys, json
file_path, field = sys.argv[1], sys.argv[2]
print(json.load(open(file_path)).get(field, ''))
EOF
```

### Phase-Specific Tool Lists
- Phase 1 (PRD): `Read, Write, Glob, Grep, Bash, Task`
- Phase 2 (Implement): `Read, Write, Edit, Glob, Grep, Bash, Task`
- Phase 3 (Simplify): `Read, Write, Edit, Glob, Grep`
- Phase 4 (Review): `Read, Glob, Grep, Task`
- Phase 5 (QA): `Read, Glob, Grep, Bash, WebFetch`

### Dependencies
- `flock` command (part of util-linux, available on most systems)
- `mktemp` command (POSIX standard)
- `timeout` command (GNU coreutils)

## Success Metrics

- Zero security vulnerabilities in static analysis
- All tests pass in standard Claude Code environment (no Amp)
- No state corruption after 100 concurrent test runs
- 100% of Critical and High issues resolved
- 100% of Medium issues resolved
- Test coverage for all core functions

## Open Questions

1. Should we provide a migration script for existing Amp users?
2. What should the default tool allowlist be for each phase?
3. Should the iteration cap be configurable per-phase or global only?
4. Should we add a `--dry-run` mode for testing without execution?
