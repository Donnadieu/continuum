# PRD: Ralph Advanced Plugin

## Introduction

Ralph Advanced is a workflow orchestrator that chains existing tools (Ralph Simple, Code Simplifier, Code Review) into an automated development pipeline. It takes a feature idea as input and produces a fully implemented, reviewed, and QA-verified branch ready for PR.

**Core Principle:** Don't reinvent the wheel. Ralph Simple already works - we just connect it with other tools in sequence and make 2 small tweaks (use `/commit` command, mention compound-engineering).

**Attribution:** Builds on Ralph Wiggum Technique (Geoffrey Huntley), Ralph Simple, Ralph Orchestrator (Mikey O'Brien), and official Anthropic Code Simplifier plugin.

## Goals

- Automate the full development workflow: PRD → Implementation → Simplification → Review → QA
- Maintain fresh Claude context between phases (avoid context bloat)
- Stay on the same git branch (`ralph/{feature}`) throughout all phases
- Enable unlimited PRD questions for thorough requirements gathering
- Auto-remediate code review findings by feeding them back as mini-PRDs
- Make code-simplifier optional (warn and continue if unavailable)

## User Stories

### US-001: Plugin Directory Structure and Manifest
**Description:** As a plugin author, I need the correct directory structure and manifest so Claude Code recognizes ralph-advanced as a valid plugin.

**Acceptance Criteria:**
- [ ] Create `.claude/plugins/ralph-advanced/` directory
- [ ] Create `.claude-plugin/plugin.json` with name, version, description
- [ ] Create `state/` directory with `.gitkeep`
- [ ] Plugin is recognized by Claude Code when added

---

### US-002: Main Orchestration Script
**Description:** As a user, I want a bash script that orchestrates all 5 phases so I can run the full workflow with one command.

**Acceptance Criteria:**
- [ ] Create `ralph-advanced.sh` with phase state machine
- [ ] Support CLI options: `--max-iterations`, `--max-review-cycles`, `--skip-simplify`, `--skip-qa`, `--resume`
- [ ] Implement `check_prerequisites()` - warn if code-simplifier unavailable (don't fail)
- [ ] Implement state persistence to `state/orchestration.json`
- [ ] Each phase runs in fresh Claude session via `claude --dangerously-skip-permissions`
- [ ] Script is executable (`chmod +x`)

---

### US-003: Main Entry Point Command
**Description:** As a user, I want to run `/ralph-advanced` to start the workflow from within Claude Code.

**Acceptance Criteria:**
- [ ] Create `commands/ralph-advanced.md`
- [ ] Command accepts input file path as argument
- [ ] Command invokes `ralph-advanced.sh` via bash
- [ ] Provides usage instructions if no argument given

---

### US-004: Modified Commit Command
**Description:** As a developer, I need automated commits without user prompts and without co-author attribution for clean commit history.

**Acceptance Criteria:**
- [ ] Create `commands/commit.md`
- [ ] Commit message format: title ≤50 chars, body wrapped at 72
- [ ] NO co-author line (no "Co-Authored-By: Claude")
- [ ] Skip confirmation prompt - commit automatically
- [ ] Use HEREDOC format for multi-line messages
- [ ] Pushing allowed on `ralph/*` branches

---

### US-005: Code Review Command Integration
**Description:** As a user, I want the 4-agent parallel code review integrated into the workflow.

**Acceptance Criteria:**
- [ ] Create `commands/code-review.md` (or reference existing `/code-review`)
- [ ] Review outputs to `tmp/code-reviews/` directory
- [ ] Findings categorized by severity: CRITICAL, HIGH, MEDIUM, LOW
- [ ] Command returns parseable output for Phase 4 prompt

---

### US-006: PRD Skill with Unlimited Questions
**Description:** As a user, I want the PRD phase to ask as many questions as needed until requirements are fully understood.

**Acceptance Criteria:**
- [ ] Create `skills/prd/SKILL.md`
- [ ] Remove "3-5 questions" recommendation - allow unlimited
- [ ] Use AskUserQuestion tool with one question at a time
- [ ] Accept free-form answers (not just multiple choice)
- [ ] Output: `state/prd.json` with user stories

---

### US-007: Compound Engineering Skill
**Description:** As a developer, I want the compound-engineering methodology integrated for AGENTS.md updates.

**Acceptance Criteria:**
- [ ] Create `skills/compound-engineering/SKILL.md`
- [ ] Include Plan → Work → Review → Compound loop
- [ ] Explicit instruction to update AGENTS.md after implementation
- [ ] Reference existing compound-engineering skill patterns

---

### US-008: Dev Browser Skill for QA
**Description:** As a QA process, I need browser automation capability to verify UI changes.

**Acceptance Criteria:**
- [ ] Create `skills/dev-browser/SKILL.md`
- [ ] Support navigation, screenshots, element interaction
- [ ] Integrate with Phase 5 QA assessment
- [ ] Handle cases where feature is not UI-based (skip gracefully)

---

### US-009: Bundle Modified Ralph Simple
**Description:** As the plugin, I need a bundled copy of Ralph Simple with 2 specific modifications.

**Acceptance Criteria:**
- [ ] Create `ralph-simple/` directory with bundled files
- [ ] Include `ralph.sh` (loop script)
- [ ] Include `prompt.md` with 2 modifications:
  - Use `/commit` command (no prompt, no co-author)
  - Mention compound-engineering for AGENTS.md updates
- [ ] Include `progress.txt` template
- [ ] When re-entering after code review, continue on existing branch (don't create new)

---

### US-010: Phase 1 PRD Prompt
**Description:** As Phase 1, I need instructions for converting input to prd.json.

**Acceptance Criteria:**
- [ ] Create `prompts/phase1-prd.md`
- [ ] Invoke PRD skill with unlimited questions
- [ ] Create branch `ralph/{feature}`
- [ ] Output `state/prd.json` in Ralph Simple format
- [ ] Include user story structure with acceptance criteria

---

### US-011: Phase 3 Simplify Prompt
**Description:** As Phase 3, I need instructions for invoking the code-simplifier plugin.

**Acceptance Criteria:**
- [ ] Create `prompts/phase3-simplify.md`
- [ ] Check if code-simplifier is available
- [ ] If unavailable: log warning and skip (don't fail)
- [ ] If available: invoke plugin, run tests, commit via `/commit`
- [ ] If simplification breaks tests: revert and skip

---

### US-012: Phase 4 Review Prompt
**Description:** As Phase 4, I need instructions for running code review and handling findings.

**Acceptance Criteria:**
- [ ] Create `prompts/phase4-review.md`
- [ ] Run `/code-review` command
- [ ] Parse findings by severity (CRITICAL/HIGH/MEDIUM/LOW)
- [ ] If CRITICAL/HIGH/MEDIUM found: generate remediation PRD, loop back to Phase 2
- [ ] Track review cycle count (max 5)
- [ ] If max cycles reached: proceed with warning

---

### US-013: Phase 5 QA Prompt
**Description:** As Phase 5, I need instructions for QA assessment and verification.

**Acceptance Criteria:**
- [ ] Create `prompts/phase5-qa.md`
- [ ] Assess if feature is QAable: UI changes? User-facing behavior?
- [ ] If QAable: run verification (dev-browser, API tests)
- [ ] If findings: convert to PRD, loop back to Phase 2
- [ ] If not QAable or passes: mark COMPLETE

---

### US-014: Remediation PRD Prompt
**Description:** As the review process, I need to convert code review findings into user stories for remediation.

**Acceptance Criteria:**
- [ ] Create `prompts/remediation-prd.md`
- [ ] Parse CRITICAL/HIGH/MEDIUM findings from review output
- [ ] Generate mini-PRD with findings as user stories
- [ ] Set priority based on severity (CRITICAL=1, HIGH=2, MEDIUM=3)
- [ ] Format compatible with Ralph Simple's prd.json

---

### US-015: Documentation
**Description:** As a user, I need clear documentation on how to use the plugin and its prerequisites.

**Acceptance Criteria:**
- [ ] Create `AGENTS.md` with plugin architecture and agent definitions
- [ ] Create `README.md` with:
  - Installation instructions
  - Prerequisites (code-simplifier@claude-plugins-official - optional)
  - Usage examples
  - CLI options reference
  - Workflow diagram
- [ ] Create `prd.json.example` with sample format

---

### US-016: State Management
**Description:** As the orchestrator, I need to persist state between phases for resume capability.

**Acceptance Criteria:**
- [ ] Create `state/orchestration.json` schema
- [ ] Track: current_phase, phase_status, review_cycle, timestamps
- [ ] Implement `--resume` flag to continue from last state
- [ ] Handle corrupted state gracefully (reset and warn)

---

### US-017: End-to-End Testing
**Description:** As a plugin author, I need to verify the complete workflow works correctly.

**Acceptance Criteria:**
- [ ] Test Phase 1: PRD creation with multiple questions
- [ ] Test Phase 2: Implementation loop completes stories
- [ ] Test Phase 3: Code simplifier runs (or skips if unavailable)
- [ ] Test Phase 4: Code review with remediation loop
- [ ] Test Phase 5: QA assessment (UI and non-UI features)
- [ ] Test `--skip-simplify` flag
- [ ] Test `--skip-qa` flag
- [ ] Test `--resume` flag

---

## Functional Requirements

- FR-1: Plugin must be installable via Claude Code plugin system
- FR-2: `/ralph-advanced <input.md>` must start the workflow
- FR-3: Each phase must run in a fresh Claude context
- FR-4: All phases must stay on the same `ralph/{feature}` branch
- FR-5: PRD phase must support unlimited clarifying questions
- FR-6: Commits must have no co-author attribution and no user prompt
- FR-7: Code-simplifier unavailability must warn, not fail
- FR-8: Code review findings must loop back as mini-PRD (max 5 cycles)
- FR-9: QA phase must auto-detect if feature is QAable
- FR-10: State must persist to allow `--resume` after interruption
- FR-11: Safety limits: max 5 review cycles, 4-hour phase timeout

## Non-Goals

- No reimplementation of Ralph Simple loop logic
- No reimplementation of Code Simplifier functionality
- No multi-branch parallel work (single branch throughout)
- No integration with external CI/CD systems
- No web UI or dashboard
- No automatic PR creation (branch ready, user creates PR)

## Technical Considerations

- **Bash over Python**: Simpler, no dependencies, works everywhere
- **Fresh contexts**: Use `claude --dangerously-skip-permissions --print` per phase
- **State persistence**: JSON files in `state/` directory
- **External plugin**: code-simplifier cannot be replicated - it's official Anthropic code
- **Branch handling**: Ralph Simple creates branch; all phases continue on it

## Design Considerations

- Phase prompts should be self-contained (no assumptions about prior context)
- Error messages should guide user to fix issues (not just fail)
- Progress should be visible (echo current phase, iteration count)
- Logs should be preserved for debugging (`state/logs/`)

## Success Metrics

- User can go from idea → PR-ready branch in one command
- Zero manual intervention required during normal flow
- Code review findings automatically addressed in ≤5 cycles
- Plugin works without code-simplifier (graceful degradation)

## Open Questions

- Should we support `--dry-run` to preview what would happen?
- Should Phase 2 iteration limit be configurable or truly unlimited?
- Should we add `--verbose` flag for debugging?
