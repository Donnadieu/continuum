# PRD: Ralph Advanced Audit Remediation

## Introduction

Remediate all 82 issues identified in the ralph-advanced plugin audit report dated 2026-01-25. The audit found 1 Critical, 13 High, 22 Medium, 38 Low, and 8 Info issues across Architecture, Security, Bash Quality, Test Coverage, Documentation, Configuration, Integration, and Prompt Quality categories.

The plugin's overall health score is 7.5/10, with most issues stemming from documentation drift after the Schema 1.0 to 2.0 migration. This remediation follows a documentation-first approach, aligning all docs with Schema 2.0 reality before addressing code issues. Schema 1.0 remnants will be removed without backward compatibility concerns.

### Critical Design Principle: Fail Loudly, No Fallbacks

The ralph-advanced workflow must **fail loudly** when required dependencies are missing rather than silently skipping phases. This ensures:
- Users know immediately when their environment is misconfigured
- No silent degradation of the workflow quality
- Clear expectations about what plugins/skills are required

**Each phase runs in a fresh context window** to prevent context pollution between phases.

## Goals

- Achieve 0 Critical and 0 High severity issues
- Resolve all 22 Medium severity issues
- Address all 38 Low and 8 Info issues for comprehensive quality
- Align all documentation with Schema 2.0 architecture
- Standardize file paths and environment variable references
- Improve validation and error handling
- Add missing test fixtures

## User Stories

---

### Phase 0: Workflow Execution Model Changes

#### US-000: Enforce Fail-Loudly Behavior for Missing Dependencies
**Description:** As a plugin user, I need the workflow to fail immediately when required plugins/skills are missing so I know my environment is misconfigured.

**Acceptance Criteria:**
- [ ] Phase 3 (Simplify) FAILS with clear error if code-simplifier plugin is not found
- [ ] Phase 4 (QA) FAILS with clear error if dev-browser skill is not found AND feature is UI-based
- [ ] Phase 5 (Review) FAILS with clear error if /code-review skill is not available
- [ ] Phase 6 (Confirm) FAILS with clear error if AskUserQuestion tool is not available
- [ ] All failure messages include: which dependency is missing, how to install it, and that the workflow cannot continue
- [ ] No fallback behaviors - "skip gracefully" patterns must be removed

**Audit References:** I-M1, I-M3, P-M3, P-M4

#### US-001A: Remove Fallback from Phase 3 Prompt
**Description:** As a user, I need Phase 3 to fail loudly when code-simplifier is missing so I don't get a silently degraded workflow.

**Acceptance Criteria:**
- [ ] Remove lines 10-11 in `prompts/phase3-simplify.md`: "If unavailable: log warning and skip (do NOT fail)"
- [ ] Remove line 58 fallback: "⚠️ code-simplifier plugin not found. Skipping Phase 3."
- [ ] Remove line 241: "Never fail the workflow - If simplification doesn't work, skip gracefully"
- [ ] Replace with: "If code-simplifier is NOT available, output ERROR block and EXIT with failure"
- [ ] Add new output block: `SIMPLIFY_STATUS=FAILED` with `REASON=plugin_not_available`
- [ ] Remove `SIMPLIFY_STATUS=SKIPPED` with `REASON=plugin_not_available` option

**Audit References:** I-M1, P-M3

#### US-001B: Remove Fallback from Phase 4 Prompt
**Description:** As a user, I need Phase 4 to fail loudly when dev-browser is missing for UI features so I don't get incomplete QA.

**Acceptance Criteria:**
- [ ] Remove lines 97-100 in `prompts/phase4-qa.md`: fallback logging for missing dev-browser
- [ ] Remove line 101: "Proceed with non-browser verification methods"
- [ ] For UI features: If dev-browser is NOT available, output ERROR block and EXIT with failure
- [ ] Add new output block: `QA_STATUS=FAILED` with `REASON=dev_browser_not_available`
- [ ] Non-UI features (API, Backend) can still proceed without dev-browser
- [ ] Error message must include: "dev-browser skill required for UI verification. Install at .claude/skills/dev-browser or set RALPH_DEV_BROWSER_PATH"

**Audit References:** I-M1, I-M3

#### US-001C: Add Dependency Check to Phase 5 Prompt
**Description:** As a user, I need Phase 5 to verify /code-review skill exists before attempting to run it.

**Acceptance Criteria:**
- [ ] Add upfront check in `prompts/phase5-review.md` before Step 1 to verify /code-review skill exists
- [ ] If /code-review is NOT available, output ERROR block and EXIT with failure
- [ ] Add new output block: `REVIEW_STATUS=FAILED` with `REASON=code_review_skill_not_available`
- [ ] Error message must include: "code-review skill required. Ensure skill is registered in Claude Code settings."

**Audit References:** I-M3, P-M3

#### US-001D: Add Dependency Check to Phase 6 Prompt
**Description:** As a user, I need Phase 6 to verify AskUserQuestion tool exists before attempting to use it.

**Acceptance Criteria:**
- [ ] Add upfront check in `prompts/phase6-confirm.md` before Step 2 to verify AskUserQuestion tool is available
- [ ] If AskUserQuestion is NOT available, output ERROR block and EXIT with failure
- [ ] Add new output block: `CONFIRM_STATUS=FAILED` with `REASON=ask_user_tool_not_available`
- [ ] Error message must include: "AskUserQuestion tool required for user confirmation. This is a core Claude Code tool - ensure you're running in interactive mode."

**Audit References:** P-M4

#### US-001E: Enforce Tests Must Pass in Phases 2, 3, 4
**Description:** As a user, I need all phases that run tests to require them to pass, with no exceptions for "pre-existing failures".

**Acceptance Criteria:**
- [ ] Phase 2 (`prompts/phase2-implement.md`): Verify lines 102-103 require ALL tests to pass before committing
- [ ] Phase 3 (`prompts/phase3-simplify.md`): Verify tests must pass after simplification (already present, confirm not weakened)
- [ ] Phase 4 (`prompts/phase4-qa.md`): Verify lines 184-199 enforces "ALL tests must pass - no exceptions"
- [ ] Add explicit language: "If tests fail, this phase FAILS. Do not proceed. Do not mark as 'pre-existing'."
- [ ] Breaking changes must be addressed before phase completion, not deferred

**Audit References:** P-M2

---

### Phase 1: Critical Issue Resolution

#### US-001: Fix State File Path References in Prompts
**Description:** As a plugin user, I need consistent state file paths so that LLM-generated files are written to the correct location.

**Acceptance Criteria:**
- [ ] `prompts/phase4-qa.md` uses `${RALPH_STATE_DIR}` or documents working directory expectation
- [ ] `prompts/phase5-review.md` uses consistent path references
- [ ] `prompts/phase6-confirm.md` uses consistent path references
- [ ] All prompts reference PRD at `.claude/plugins/ralph-advanced/ralph-simple/prd.json` consistently
- [ ] Verify orchestrator can locate all state files after prompt execution

**Audit References:** Critical #1

---

### Phase 2: Documentation Alignment (Schema 2.0)

#### US-002: Update AGENTS.md Phase Order Diagram
**Description:** As an agent consulting documentation, I need the correct phase execution order so I understand the workflow.

**Acceptance Criteria:**
- [ ] Update lines 16-46 to show correct order: prd → implement → simplify → qa → review → confirm
- [ ] Update lines 74-96 to match new phase order
- [ ] Remove all remediation loop arrows from architecture diagram
- [ ] Phase 4 is QA, Phase 5 is Review (not reversed)
- [ ] Add Phase 6 (Confirm) to the diagram

**Audit References:** A-H1, P-H1

#### US-003: Remove Schema 1.0 Status References
**Description:** As an agent, I need accurate status values so I don't attempt obsolete operations.

**Acceptance Criteria:**
- [ ] Remove `needs_remediation` status from AGENTS.md line 113
- [ ] Replace with `completed_with_findings` status
- [ ] Add `completed_with_findings` to PHASE_STATUS list (D-M3)
- [ ] Remove return code 2 references from AGENTS.md line 149 (D-H1)
- [ ] Remove Remediation Agent section from AGENTS.md lines 98-101 (D-H4)
- [ ] Replace with Phase 6 Confirmation Agent description

**Audit References:** A-H2, P-H4, D-H1, D-H4, D-M3

#### US-004: Update README.md CLI Options
**Description:** As a user, I need complete CLI documentation so I can discover all available options.

**Acceptance Criteria:**
- [ ] Add `--max-review-cycles` to CLI options table (lines 83-90)
- [ ] Add `--max-qa-cycles` to CLI options table
- [ ] Add `--max-total-iterations` to CLI options table
- [ ] Update `RALPH_CONTINUE_MODE` description or mark deprecated (D-M2)

**Audit References:** D-H2, D-M2

#### US-005: Complete Environment Variables Documentation
**Description:** As a developer, I need all environment variables documented so I can configure the plugin correctly.

**Acceptance Criteria:**
- [ ] Add `RALPH_ORPHAN_MAX_AGE_SECONDS` to AGENTS.md lines 161-171
- [ ] Add `RALPH_LOCK_TIMEOUT` to environment variables section
- [ ] Add `CLAUDE_TIMEOUT` to environment variables section
- [ ] Document `RALPH_SIMPLE_PATH` (new, for I-H1 fix)

**Audit References:** D-H3, D-M1

#### US-006: Clarify SCHEMA.md Version Description
**Description:** As a developer, I need clear schema documentation so I understand the version differences.

**Acceptance Criteria:**
- [ ] Update lines 11-15 to clearly state "QA before Review" change
- [ ] Standardize phase numbering to 1-indexed throughout (A-M2, lines 120-128)
- [ ] Document the `<promise>COMPLETE</promise>` exception for Phase 2 output format (P-H2)

**Audit References:** D-M4, A-M2, P-H2

#### US-007: Fix PRD Path in AGENTS.md
**Description:** As an agent, I need the correct PRD path so I can locate the specification file.

**Acceptance Criteria:**
- [ ] Update line 54 from `state/prd.json` to correct path
- [ ] Verify path matches actual file location in plugin structure

**Audit References:** P-M1

---

### Phase 3: Prompt Quality Fixes

#### US-008: Fix Contradictory MEDIUM Severity Instructions
**Description:** As an LLM processing prompts, I need consistent instructions so I produce correct output.

**Acceptance Criteria:**
- [ ] Update `prompts/remediation-prd.md` lines 58-65 to remove MEDIUM from inclusion table
- [ ] Align line 324 text with table (both should exclude MEDIUM)
- [ ] Verify no other contradictory instructions exist in file

**Audit References:** P-H3

#### US-009: Clarify QA Phase Test Requirements
**Description:** As an agent running QA, I need clear semantics for test pass requirements.

**Acceptance Criteria:**
- [ ] Update `prompts/phase4-qa.md` lines 184-199 to clarify "ALL tests must pass" vs allowing FINDINGS
- [ ] Define when FINDINGS status is appropriate despite test requirements
- [ ] Document the distinction between test failures and findings

**Audit References:** P-M2

#### US-010: Document Required Dependencies in AGENTS.md
**Description:** As a plugin user, I need clear documentation of all required dependencies so I can ensure my environment is properly configured before running the workflow.

**Acceptance Criteria:**
- [ ] Add "Required Dependencies" section to AGENTS.md listing all plugins/skills needed
- [ ] Document: code-simplifier plugin (Phase 3)
- [ ] Document: dev-browser skill (Phase 4 for UI features)
- [ ] Document: code-review skill (Phase 5)
- [ ] Document: AskUserQuestion tool availability (Phase 6)
- [ ] Include installation instructions or links for each dependency
- [ ] Note which phases will FAIL if dependencies are missing

**Audit References:** P-M3, P-M4, I-M1, I-M3

---

### Phase 4: Code Quality Fixes

#### US-011: Make Ralph Simple Path Configurable
**Description:** As a developer with non-standard installation, I need configurable paths so the plugin works in my environment.

**Acceptance Criteria:**
- [ ] Add `RALPH_SIMPLE_PATH` environment variable support
- [ ] Update `ralph-advanced.sh` line 1164 to use `${RALPH_SIMPLE_PATH:-$SCRIPT_DIR/ralph-simple/ralph.sh}`
- [ ] Document the new variable in README.md and AGENTS.md

**Audit References:** I-H1

#### US-012: Fix Bash Quality Issues in Test Runner
**Description:** As a developer reading tests, I need clear code patterns so I understand the logic.

**Acceptance Criteria:**
- [ ] Update `tests/run-tests.sh` line 219: change `wait "$test_pid" || exit_code=$?` to `wait "$test_pid"; exit_code=$?`
- [ ] Update line 103: change regex from `^[0-9]+$` to `^[1-9][0-9]*$` to reject zero
- [ ] Add comment at line 180 documenting intentional subshell counter behavior (B-M3)

**Audit References:** B-H1, B-H2, B-M3

#### US-013: Fix Security Issues in Script Execution
**Description:** As a security-conscious user, I need safe code patterns so injection attacks are prevented.

**Acceptance Criteria:**
- [ ] Update `ralph-advanced.sh` line 1033 to use heredoc with sys.argv instead of inline interpolation
- [ ] Update `tests/run-tests.sh` line 4447 to source script in subshell instead of eval with grep
- [ ] Verify no other Python inline interpolation patterns exist

**Audit References:** S-M1, S-M2

#### US-014: Remove Vestigial Code
**Description:** As a maintainer, I need clean code without unused artifacts so the codebase is maintainable.

**Acceptance Criteria:**
- [ ] Remove or implement `total_iterations` field at `ralph-advanced.sh` lines 738, 741
- [ ] If removing, update any JSON schema references
- [ ] If implementing, add proper iteration tracking logic

**Audit References:** A-M1

#### US-015: Fix Tool and Prompt Consistency
**Description:** As a plugin user, I need consistent tool references so prompts match available capabilities.

**Acceptance Criteria:**
- [ ] Update `ralph-advanced.sh` line 223: either add WebFetch examples to prompt or remove from PHASE_4_TOOLS
- [ ] Verify all PHASE_*_TOOLS arrays match their corresponding prompts
- [ ] Update `ralph-advanced.sh` lines 1324, 1376 to parse full RESULT block structure (I-M2)

**Audit References:** A-M3, I-M2

#### US-016: Add Signal Handling to Ralph Simple
**Description:** As a user interrupting execution, I need proper signal handling so cleanup occurs correctly.

**Acceptance Criteria:**
- [ ] Add separate INT trap handler to `ralph-simple/ralph.sh` line 35
- [ ] Add separate TERM trap handler
- [ ] Verify cleanup functions are called for both signals

**Audit References:** B-M1

#### US-017: Fix Variable Quoting in Arithmetic Context
**Description:** As a maintainer, I need consistent quoting patterns for code quality.

**Acceptance Criteria:**
- [ ] Add quotes to variables in arithmetic context at `ralph-advanced.sh` line 100
- [ ] Audit for other unquoted arithmetic contexts and fix

**Audit References:** B-M2

---

### Phase 5: Test Coverage Improvements

#### US-018: Add Missing Test Fixtures
**Description:** As a test developer, I need complete fixtures so all states can be tested.

**Acceptance Criteria:**
- [ ] Create `tests/fixtures/state-failed-phase.json` with failed status
- [ ] Create `tests/fixtures/state-skipped-phase.json` with skipped status
- [ ] Update `fixtures/README.md` to document all fixtures (if exists)
- [ ] Verify new fixtures are used in relevant test cases

**Audit References:** T-M1, T-M2

---

### Phase 6: Configuration Improvements

#### US-019: Add Runtime Validation
**Description:** As a user, I need validation of configuration so errors are caught early.

**Acceptance Criteria:**
- [ ] Add Python json module availability check or document requirement (C-M1)
- [ ] Add CLAUDE_TIMEOUT integer validation
- [ ] Add upper bounds validation on iteration limits (--max-review-cycles, etc.)
- [ ] Move skill availability checks to orchestrator startup (I-M1)

**Audit References:** C-M1, I-M1

---

### Phase 7: Low Priority and Info Items

#### US-020: Address Remaining Low Severity Issues
**Description:** As a maintainer, I need all known issues resolved for comprehensive quality.

**Acceptance Criteria:**
- [ ] Review and address all 38 Low severity items from audit
- [ ] Document any items intentionally not fixed with rationale
- [ ] Verify no regressions introduced

**Audit References:** All Low severity items (Architecture: 3, Security: 4, Bash Quality: 6, Test Coverage: 4, Documentation: 4, Configuration: 7, Integration: 6, Prompt Quality: 4)

#### US-021: Address Info Level Items
**Description:** As a maintainer, I want informational improvements applied where beneficial.

**Acceptance Criteria:**
- [ ] Review all 8 Info items from audit (Security: 4, Test Coverage: 4)
- [ ] Apply improvements where they add value
- [ ] Document any items skipped with rationale

**Audit References:** All Info items

---

## Functional Requirements

### Workflow Execution Requirements (Fail-Loudly)
- FR-0: Each phase MUST run in a fresh context window (no context pollution between phases)
- FR-0A: Phase 3 MUST fail with error if code-simplifier plugin is not available
- FR-0B: Phase 4 MUST fail with error if dev-browser skill is not available for UI features
- FR-0C: Phase 5 MUST fail with error if /code-review skill is not available
- FR-0D: Phase 6 MUST fail with error if AskUserQuestion tool is not available
- FR-0E: Tests MUST pass in Phases 2, 3, and 4 - no exceptions for "pre-existing failures"
- FR-0F: Breaking changes MUST be addressed before phase completion, not deferred
- FR-0G: All failure messages MUST include: what's missing, how to install it, that workflow cannot continue

### Documentation Requirements
- FR-1: All documentation must reflect Schema 2.0 phase order (prd → implement → simplify → qa → review → confirm)
- FR-2: All status values must be Schema 2.0 compliant (remove `needs_remediation`, add `completed_with_findings`)
- FR-3: All file paths in prompts must use `${RALPH_STATE_DIR}` or document working directory
- FR-4: All environment variables must be documented in AGENTS.md
- FR-5: All CLI options must be documented in README.md
- FR-5A: All required dependencies must be documented in AGENTS.md with installation instructions

### Code Requirements
- FR-6: Ralph Simple path must be configurable via `RALPH_SIMPLE_PATH` environment variable
- FR-7: All Python execution must use heredoc with sys.argv pattern (no inline interpolation)
- FR-8: All trap handlers must have signal-specific handling for INT and TERM
- FR-9: All timeout validations must reject zero and negative values
- FR-10: All RESULT block parsing must handle full block structure

### Test Requirements
- FR-11: Test fixtures must exist for all phase statuses (including failed, skipped)
- FR-12: Test runner must use clear exit code capture patterns

### Validation Requirements
- FR-13: Dependency availability must be validated at phase startup (not orchestrator startup)
- FR-14: Iteration limits must have upper bounds validation
- FR-15: Required runtime dependencies (Python json module) must be validated

## Non-Goals

- Backward compatibility with Schema 1.0 configurations
- Migration tooling for Schema 1.0 to 2.0
- New feature development beyond audit remediation
- Performance optimization (unless identified in audit)
- UI/UX changes (CLI-only plugin)
- Expanding test coverage beyond missing fixtures
- **Graceful degradation / fallback behaviors** - Missing dependencies MUST fail loudly
- **Silent skipping of phases** - Every phase must complete successfully or fail explicitly
- **Deferring test failures** - Tests must pass before phase completion

## Technical Considerations

- **File Locations:**
  - Main orchestrator: `.claude/plugins/ralph-advanced/ralph-advanced.sh`
  - Ralph simple: `.claude/plugins/ralph-advanced/ralph-simple/ralph.sh`
  - Prompts: `.claude/plugins/ralph-advanced/prompts/`
  - Tests: `.claude/plugins/ralph-advanced/tests/`
  - Documentation: `.claude/plugins/ralph-advanced/*.md`

- **Dependencies:**
  - Bash 3.2+ (macOS compatible)
  - Python 3.x with json module
  - Claude CLI with skill support

- **Breaking Changes Expected:**
  - Removal of `needs_remediation` status
  - Removal of remediation loop functionality
  - Path reference changes in prompts

## Success Metrics

- 0 Critical issues remaining (down from 1)
- 0 High issues remaining (down from 13)
- 0 Medium issues remaining (down from 22)
- 0 Low issues remaining (down from 38)
- 0 Info issues remaining (down from 8)
- All user stories pass manual verification checklist
- No regressions in existing test suite

## Verification Checklist

### Fail-Loudly Verification (Priority 1)
- [ ] Phase 3 fails with clear error when code-simplifier is missing
- [ ] Phase 4 fails with clear error when dev-browser is missing (for UI features)
- [ ] Phase 5 fails with clear error when /code-review is missing
- [ ] Phase 6 fails with clear error when AskUserQuestion is unavailable
- [ ] No "skip gracefully" or fallback language remains in prompts
- [ ] All error messages include: what's missing, how to install, workflow cannot continue
- [ ] Test: Remove code-simplifier → Phase 3 fails (not skips)
- [ ] Test: Remove dev-browser → Phase 4 fails for UI feature (not skips)

### Test Enforcement Verification
- [ ] Phase 2 requires all tests to pass before committing
- [ ] Phase 3 requires all tests to pass after simplification
- [ ] Phase 4 requires all tests to pass ("no pre-existing failures" language present)
- [ ] No language allowing deferred test failures in any prompt

### Critical Issue Verification
- [ ] State file paths are consistent across all prompts
- [ ] Orchestrator successfully locates state files after LLM execution

### Documentation Verification
- [ ] AGENTS.md phase order matches code execution order
- [ ] AGENTS.md contains no Schema 1.0 references
- [ ] AGENTS.md documents all required dependencies with installation instructions
- [ ] README.md documents all CLI options
- [ ] All environment variables documented
- [ ] SCHEMA.md clearly describes version 2.0 changes

### Code Quality Verification
- [ ] No Python inline interpolation patterns exist
- [ ] All trap handlers are signal-specific
- [ ] Exit code capture patterns are clear
- [ ] Validation rejects invalid inputs (zero timeout, etc.)

### Test Verification
- [ ] All fixture files exist
- [ ] Test suite passes without regressions

### Integration Verification
- [ ] Dependency availability checked at phase startup
- [ ] RESULT block parsing handles edge cases
- [ ] Ralph Simple path is configurable

## Open Questions

- Should the low-severity items be tracked individually or addressed opportunistically during related fixes?
- Should deprecated environment variables (like RALPH_CONTINUE_MODE) be removed entirely or kept with warnings?
- For Phase 4, should non-UI features (API, Backend) be allowed to proceed without dev-browser, or should dev-browser be required for ALL features?
- Should the orchestrator validate ALL dependencies upfront before Phase 1, or validate per-phase as currently designed?
