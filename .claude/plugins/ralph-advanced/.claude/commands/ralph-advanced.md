---
description: Start Ralph Advanced workflow orchestrator
---

Run the Ralph Advanced workflow for: $ARGUMENTS

# Ralph Advanced - Workflow Orchestrator

Chains Ralph Simple, Code Simplifier, and Code Review into an automated development pipeline.

---

## Usage

```
/ralph-advanced <input-file>
/ralph-advanced path/to/feature-idea.md
/ralph-advanced --skip-simplify feature.md
/ralph-advanced --resume
```

If no argument is provided, show usage instructions.

---

## Behavior

### If no argument provided

Display usage instructions:

```
Ralph Advanced - Workflow Orchestrator

Usage: /ralph-advanced <input-file>

Options (pass via argument string):
  --max-iterations N         Maximum iterations per phase (default: 50)
  --max-review-cycles N      Maximum code review cycles (default: 5)
  --max-qa-cycles N          Maximum QA cycles (default: 3)
  --max-total-iterations N   Maximum total iterations across remediation (default: 20)
  --skip-simplify            Skip Phase 3 (Code Simplifier)
  --skip-qa                  Skip Phase 5 (QA Assessment)
  --skip-permissions         Skip permission checks (requires confirmation)
  --resume                   Resume from last saved state

Phases:
  1. PRD         - Convert input to prd.json via interactive questions
  2. Implement   - Run Ralph Simple loop to implement user stories
  3. Simplify    - Run code-simplifier plugin (optional)
  4. Review      - Run 4-agent code review with remediation loop
  5. QA          - Run QA assessment and verification

Example:
  /ralph-advanced feature-idea.md
  /ralph-advanced --skip-simplify --max-review-cycles 3 feature.md
  /ralph-advanced --resume
```

Do NOT proceed without an input file (unless using `--resume`).

---

### If argument provided

Invoke the ralph-advanced.sh script via bash:

```bash
bash .claude/plugins/ralph-advanced/ralph-advanced.sh $ARGUMENTS
```

The script handles:

- Parsing CLI options (--max-iterations, --max-review-cycles, --skip-simplify, --skip-qa, --resume)
- Running each phase in a fresh Claude session
- State persistence for resume capability
- Remediation loops when code review finds issues

---

## Input File Format

The input file should be a markdown file describing the feature idea. It can be:

- A brief description of what you want to build
- A detailed PRD (Product Requirements Document)
- Bullet points of features and requirements

Example input file (`feature-idea.md`):

```markdown
# User Notification System

I want to add a notification system to the app:

- Users should receive in-app notifications
- Bell icon in header shows unread count
- Clicking bell opens dropdown with recent notifications
- Mark individual or all as read
- Persist notifications in database
```

---

## Workflow Phases

### Phase 1: PRD

Converts your input into structured user stories via interactive questions.
Output: `state/prd.json`

### Phase 2: Implement

Runs Ralph Simple loop to implement each user story.
Commits after each completed story.

### Phase 3: Simplify (optional)

Runs code-simplifier plugin if available.
Skipped automatically if plugin not installed.
Use `--skip-simplify` to skip explicitly.

### Phase 4: Review

Runs 4-agent parallel code review.
If CRITICAL/HIGH issues found, generates remediation PRD and loops back to Phase 2.
Maximum cycles controlled by `--max-review-cycles` (default: 5).

### Phase 5: QA (optional)

Runs QA assessment and browser verification for UI changes.
If issues found, loops back to Phase 2.
Use `--skip-qa` to skip explicitly.

---

## State Management

State is persisted to `state/orchestration.json` relative to the plugin directory.

**Default location:** `.claude/plugins/ralph-advanced/state/orchestration.json`

Override with `RALPH_STATE_DIR` environment variable for custom state location.

Use `--resume` to continue from where you left off if the workflow was interrupted.

---

## Prerequisites

- Claude Code installed and configured
- Git repository initialized
- Optional: code-simplifier plugin for Phase 3
