# Ralph Advanced

Workflow orchestrator that chains existing tools (Ralph Simple, Code Simplifier, Code Review) into an automated development pipeline. Takes a feature idea as input and produces a fully implemented, reviewed, and QA-verified branch ready for PR.

## Installation

The plugin is already installed at `.claude/plugins/ralph-advanced/`.

To use the workflow, simply run:

```bash
/ralph-advanced feature-idea.md
```

## Prerequisites

### Required

- **Claude Code** - CLI must be installed and configured
- **Git** - Repository must be initialized

### Optional

- **code-simplifier** - For Phase 3 code simplification
  - Install: `code-simplifier@claude-plugins-official`
  - If not installed, Phase 3 is automatically skipped with a warning

## Usage

### Basic Usage

```bash
# Start workflow with a feature idea file
/ralph-advanced feature-idea.md

# Resume an interrupted workflow
/ralph-advanced --resume

# Skip optional phases
/ralph-advanced --skip-simplify --skip-qa feature.md
```

### Input File Format

Create a markdown file describing your feature. It can be brief or detailed:

```markdown
# User Notification System

I want to add a notification system to the app:

- Users should receive in-app notifications
- Bell icon in header shows unread count
- Clicking bell opens dropdown with recent notifications
- Mark individual or all as read
- Persist notifications in database
```

Or provide detailed specifications:

```markdown
# Feature: Dark Mode Toggle

## Description

Add a dark mode toggle to the application settings.

## Requirements

- Toggle in settings page
- Persist preference in localStorage
- System preference detection
- Smooth transition animation

## Technical Notes

- Use CSS custom properties for theming
- Existing Tailwind dark: classes should work
```

## CLI Options

| Option                    | Default | Description                                                            |
| ------------------------- | ------- | ---------------------------------------------------------------------- |
| `--max-iterations N`      | 50      | Maximum iterations per implementation phase                            |
| `--max-review-cycles N`   | 5       | Maximum review cycles in Phase 5 before stopping                       |
| `--max-qa-cycles N`       | 3       | Maximum QA cycles in Phase 4 before stopping                           |
| `--max-total-iterations N`| 20      | Maximum total workflow iterations across all phases                    |
| `--skip-simplify`         | false   | Skip Phase 3 (Code Simplifier)                                         |
| `--skip-qa`               | false   | Skip Phase 4 (QA Assessment)                                           |
| `--skip-permissions`      | false   | ⚠️ **DANGEROUS**: Bypass all permission checks (requires confirmation) |
| `--resume`                | false   | Resume from last saved state                                           |
| `-h, --help`              | -       | Show help message                                                      |

### Examples

```bash
# Full workflow with defaults
/ralph-advanced feature-idea.md

# Faster workflow (skip optional phases)
/ralph-advanced --skip-simplify --skip-qa feature.md

# Resume after interruption
/ralph-advanced --resume

# ⚠️ Bypass permissions (requires confirmation - use with caution!)
/ralph-advanced --skip-permissions feature.md
```

## Security

### Permission Model

By default, Ralph Advanced runs with **restricted permissions**. Each phase has access to only the minimum tools required:

| Phase               | Allowed Tools                                        |
| ------------------- | ---------------------------------------------------- |
| Phase 1 (PRD)       | Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion |
| Phase 2 (Implement) | Read, Write, Edit, Glob, Grep, Bash, Task            |
| Phase 3 (Simplify)  | Read, Write, Edit, Glob, Grep, Bash                  |
| Phase 4 (QA)        | Read, Write, Edit, Glob, Grep, Bash, WebFetch        |
| Phase 5 (Review)    | Read, Write, Edit, Glob, Grep, Bash, Task            |
| Phase 6 (Confirm)   | Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion |

This ensures Claude cannot perform unexpected operations outside each phase's scope.

### ⚠️ The `--skip-permissions` Flag

The `--skip-permissions` flag bypasses ALL permission restrictions. When enabled:

- Claude can execute **ANY shell command** without confirmation
- Claude can modify **ANY file** on your system
- Claude can make **network requests** without approval
- Claude has **full access** to all available tools

**Only use `--skip-permissions` if:**

1. You fully understand the security implications
2. You completely trust the input file content
3. You're running in an isolated/sandboxed environment
4. You need tools that are blocked by the phase restrictions

**A confirmation prompt will appear when using this flag.** You must explicitly confirm to proceed.

### Best Practices

1. **Review input files** before running the workflow
2. **Use default (restricted) mode** for untrusted inputs
3. **Run in containers/VMs** when using `--skip-permissions`
4. **Back up important data** before running automated workflows

## Workflow Phases

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│  ┌─────────┐    ┌───────────┐    ┌──────────┐    ┌──────────┐    ┌───────┐ │
│  │ Phase 1 │───▶│  Phase 2  │───▶│ Phase 3  │───▶│ Phase 4  │───▶│Phase 5│ │
│  │   PRD   │    │ Implement │    │ Simplify │    │    QA    │    │Review │ │
│  └─────────┘    └───────────┘    └──────────┘    └──────────┘    └───────┘ │
│                                                                       │     │
│                                                                       ▼     │
│                                                                 ┌─────────┐ │
│                                                                 │ Phase 6 │ │
│                                                                 │ Confirm │ │
│                                                                 └─────────┘ │
│                                                                       │     │
│                                                   ┌───────────────────┘     │
│                                                   │                         │
│                                                   ▼                         │
│                                            ┌────────────┐                   │
│                                            │  Complete  │                   │
│                                            │ (PR Ready) │                   │
│                                            └────────────┘                   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

Linear Flow (Schema 2.0): No automatic remediation loops.
Findings from QA and Review are collected and presented in Phase 6 for user confirmation.
```

### Phase 1: PRD Generation

Converts your input into structured user stories via interactive questions.

- Uses `/prd` skill with unlimited question capability
- Creates feature branch: `ralph/{feature-slug}`
- Output: `state/prd.json`

### Phase 2: Implementation

Implements each user story using Ralph Simple loop.

- Works through stories by priority
- Commits after each completed story
- Updates AGENTS.md with discovered patterns

### Phase 3: Code Simplification (Optional)

Simplifies code without changing behavior.

- Requires code-simplifier plugin (or uses inline simplification prompt)
- Automatically skipped if plugin not installed
- Reverts if tests fail after simplification
- Custom plugin path: Set `RALPH_CODE_SIMPLIFIER_PATH` environment variable

### Phase 4: QA Assessment (Optional)

Verifies feature works as expected.

- Determines if feature is QA-able (UI, API, Backend, etc.)
- Uses dev-browser skill for UI verification (when available)
- Falls back to API testing, test execution, or manual verification
- Skips gracefully when dev-browser not installed or feature is non-QA-able
- Custom dev-browser path: Set `RALPH_DEV_BROWSER_PATH` environment variable
- **Findings saved to state** for Phase 6 confirmation (no automatic remediation)

### Phase 5: Code Review

Runs 4-agent parallel code review.

- Agents: Backend API, Backend Infra, Frontend, Architecture
- Findings categorized: CRITICAL, HIGH, MEDIUM, LOW
- **Findings saved to state** for Phase 6 confirmation (no automatic remediation)

### Phase 6: User Confirmation

Presents findings from QA and Review phases for user decision.

- Uses `AskUserQuestion` to present each finding
- User can choose to: **Fix**, **Skip**, or **Defer** each finding
- Confirmed fixes are bundled into a targeted-fix PRD
- Single implementation pass for confirmed fixes only
- Deferred findings saved for future attention
- **Linear flow**: No automatic remediation loops

## Configuration

### Environment Variables

| Variable                     | Default             | Description                                                               |
| ---------------------------- | ------------------- | ------------------------------------------------------------------------- |
| `RALPH_STATE_DIR`            | `$PLUGIN_DIR/state` | Custom state directory. Contains orchestration.json and PRD files.        |
| `RALPH_CODE_SIMPLIFIER_PATH` | (none)              | Custom path to code-simplifier plugin. Checked before standard locations. |
| `RALPH_DEV_BROWSER_PATH`     | (none)              | Custom path to dev-browser skill. Checked before standard locations.      |
| `RALPH_TEST_TIMEOUT`         | `60`                | Test timeout in seconds for test execution.                               |

### Scoped Environment Variables (Export Lifecycle)

Some environment variables are **scoped** to specific phases to prevent environment pollution:

1. **Exported** before `run_claude_capture` is called
2. **Available** to the Claude subprocess during phase execution
3. **Unset** immediately after `run_claude_capture` completes

This scoping ensures:

- Variables don't leak to other phases or subprocesses
- Parent shell environment remains clean
- Each phase has fresh, isolated environment variables
- No accidental cross-phase contamination

**Intentionally Exported Variables:**

| Variable                | Scope        | Purpose                                                |
| ----------------------- | ------------ | ------------------------------------------------------ |
| `CODE_REVIEW_PARSEABLE` | Phase 5 only | Request structured output from `/code-review` skill    |

### Custom Plugin Paths

If your plugins/skills are installed in non-standard locations, set the environment variables:

```bash
# For code-simplifier (Phase 3)
export RALPH_CODE_SIMPLIFIER_PATH="/path/to/your/code-simplifier"

# For dev-browser (Phase 5 QA)
export RALPH_DEV_BROWSER_PATH="/path/to/your/dev-browser"

/ralph-advanced feature-idea.md
```

**code-simplifier paths** (checked in order):

1. `$RALPH_CODE_SIMPLIFIER_PATH` (if set)
2. `.claude/plugins/code-simplifier` (project-level)
3. `$HOME/.claude/plugins/code-simplifier` (user-level)
4. `$HOME/.claude/plugins/cache/claude-plugins-official/code-simplifier/1.0.0` (plugin cache)
5. `.claude/skills/code-simplifier` (project skills)
6. `$HOME/.claude/skills/code-simplifier` (user skills)

**dev-browser paths** (checked in order):

1. `$RALPH_DEV_BROWSER_PATH` (if set)
2. `.claude/skills/dev-browser` (project skills)
3. `$HOME/.claude/skills/dev-browser` (user skills)
4. `.claude/plugins/dev-browser` (project plugins)
5. `$HOME/.claude/plugins/dev-browser` (user plugins)

### Environment Variable Fallbacks

This section documents the complete behavior when environment variables are missing or unset.

#### User-Configurable Variables

| Variable                     | Default             | Behavior When Unset                                                                                                  |
| ---------------------------- | ------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `RALPH_STATE_DIR`            | `$PLUGIN_DIR/state` | Uses plugin's state directory. State files created there.                                                            |
| `RALPH_CODE_SIMPLIFIER_PATH` | (none)              | Checks standard paths in order. If none found, Phase 3 is skipped with warning.                                      |
| `RALPH_DEV_BROWSER_PATH`     | (none)              | Checks standard paths in order. If none found, browser verification is skipped with fallback to manual verification. |
| `RALPH_TEST_TIMEOUT`         | `60`                | Tests run with 60-second timeout. Hanging tests killed after 60s + 5s grace period.                                  |
| `TMPDIR`                     | `/tmp`              | System temp directory used for secure temp files. Ralph respects this Unix standard.                                 |

#### Read-Only Variables (Auto-Set by Orchestrator)

These variables are automatically exported by the orchestrator. Do NOT set them manually.

| Variable                | Set Before | Value Source | Behavior When Read Without Export    |
| ----------------------- | ---------- | ------------ | ------------------------------------ |
| `CODE_REVIEW_PARSEABLE` | Phase 5    | Literal      | Undefined. Code review uses default. |

#### Internal Variables (Not User-Configurable)

These variables are set internally by Ralph and should NOT be modified:

| Variable              | Purpose                                        | Behavior                                                                                 |
| --------------------- | ---------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `RALPH_TEMP_DIR`      | Secure temp directory created with `mktemp -d` | Auto-created on first use. Permissions set to 700. Cleaned up on exit.                   |
| `RALPH_PRD_FILE`      | PRD file path passed to Phase 2                | Exported before calling ralph-simple. Defaults to `state/prd.json`.                      |
| `RALPH_CONTINUE_MODE` | Remediation mode flag                          | Set to `"true"` when re-entering Phase 2 after code review. Prevents branch re-creation. |
| `RALPH_PROGRESS_FILE` | Progress file path passed to Phase 2           | Exported before calling ralph-simple. Defaults to `state/progress.txt`.                  |

#### Fallback Examples

**RALPH_STATE_DIR unset (normal operation):**

```bash
# State files created in plugin directory
.claude/plugins/ralph-advanced/state/orchestration.json
.claude/plugins/ralph-advanced/state/prd.json
```

**RALPH_STATE_DIR set (custom location):**

```bash
export RALPH_STATE_DIR="/tmp/my-test-state"
# State files created in custom directory
/tmp/my-test-state/orchestration.json
/tmp/my-test-state/prd.json
```

**RALPH_CODE_SIMPLIFIER_PATH unset (normal operation):**

```bash
# Phase 3 checks these paths in order:
# 1. .claude/plugins/code-simplifier       <- project level
# 2. $HOME/.claude/plugins/code-simplifier <- user level
# 3. $HOME/.claude/plugins/cache/claude-plugins-official/code-simplifier/1.0.0  <- plugin cache
# 4. .claude/skills/code-simplifier        <- project skills
# 5. $HOME/.claude/skills/code-simplifier  <- user skills
# If none found: "Phase 3 skipped (code-simplifier unavailable)"
```

**TMPDIR unset (normal operation):**

```bash
# Temp files created in /tmp
/tmp/ralph-advanced.ABC123XYZ/
```

**TMPDIR set (custom temp location):**

```bash
export TMPDIR="/var/tmp"
# Temp files created in custom temp directory
/var/tmp/ralph-advanced.ABC123XYZ/
```

#### Error Handling for Missing Variables

The orchestrator handles missing environment variables gracefully:

1. **User-configurable variables**: Use documented defaults
2. **Read-only variables**: Prompts should check state file as fallback
3. **Internal variables**: Auto-initialized when needed

No error is raised for missing optional environment variables. The workflow continues with default behavior.

## State Management

### State File Location

State is persisted to `$PLUGIN_DIR/state/orchestration.json` where `$PLUGIN_DIR` is `.claude/plugins/ralph-advanced/`.

**Default location:** `.claude/plugins/ralph-advanced/state/orchestration.json`

To use a custom state directory:

```bash
export RALPH_STATE_DIR=/path/to/custom/state
/ralph-advanced feature.md
```

### State File Contents (Schema 2.0)

```json
{
  "schema_version": "2.0",
  "input_file": "feature-idea.md",
  "current_phase": "review",
  "phase_status": {
    "prd": "completed",
    "implement": "completed",
    "simplify": "skipped",
    "qa": "completed_with_findings",
    "review": "running",
    "confirm": "pending"
  },
  "review_cycle": 1,
  "qa_cycle": 1,
  "confirm_cycle": 0,
  "confirmed_findings": [],
  "qa_findings_file": "state/qa-findings.json",
  "review_findings_file": null,
  "started_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T11:45:00Z"
}
```

**Schema 2.0 Notes:**

- `phase_status.confirm` tracks the Phase 6 User Confirmation status
- `completed_with_findings` indicates a phase completed but has findings for Phase 6
- `confirmed_findings` stores user decisions (fix, skip, defer) from Phase 6
- `qa_findings_file` and `review_findings_file` track finding file locations
- **Linear flow**: No automatic remediation loops. All findings go to Phase 6 for user confirmation.

Use `--resume` to continue from where you left off if the workflow is interrupted.

## Output

On successful completion:

- Feature branch `ralph/{feature-slug}` ready for PR
- All user stories implemented and committed
- Code reviewed and remediated
- QA verified (for UI features)

## File Structure

```
.claude/plugins/ralph-advanced/
├── .claude/
│   ├── commands/
│   │   ├── ralph-advanced.md  # Main entry point (skill trigger)
│   │   ├── commit.md          # Automated commit helper
│   │   └── code-review.md     # 4-agent code review trigger
│   └── skills/
│       ├── prd/               # PRD generation skill
│       │   └── SKILL.md
│       ├── compound-engineering/  # AGENTS.md update skill
│       │   └── SKILL.md
│       └── dev-browser/       # Browser QA skill
│           └── SKILL.md
├── .claude-plugin/
│   └── plugin.json            # Plugin manifest
├── prompts/
│   ├── phase1-prd.md         # PRD generation prompt
│   ├── phase2-implement.md   # Implementation prompt
│   ├── phase3-simplify.md    # Simplification prompt
│   ├── phase4-qa.md          # QA assessment prompt (Schema 2.0: QA is Phase 4)
│   ├── phase5-review.md      # Code review prompt (Schema 2.0: Review is Phase 5)
│   ├── phase6-confirm.md     # User confirmation prompt (Schema 2.0)
│   └── remediation-prd.md    # Finding → Story conversion (for Phase 6)
├── ralph-simple/
│   ├── ralph.sh              # Implementation loop script
│   ├── prompt.md             # Implementation instructions
│   └── progress.txt.template # Progress log template
├── state/
│   ├── .gitkeep              # Preserves directory in git
│   ├── SCHEMA.md             # State file schema documentation
│   └── orchestration.json    # Workflow state (generated at runtime)
├── tests/
│   ├── run-tests.sh          # End-to-end test runner
│   └── fixtures/             # Test fixtures
│       ├── README.md         # Fixture documentation
│       ├── sample-input.md   # Sample feature request
│       ├── sample-prd.json   # Example PRD format
│       ├── prd-*.json        # PRD edge case fixtures
│       └── state-*.json      # State file fixtures
├── ralph-advanced.sh          # Main orchestration script
├── AGENTS.md                  # Agent architecture docs
├── README.md                  # This file
└── prd.json.example           # Example PRD format
```

## Testing

Run the end-to-end test suite to verify all components work correctly:

```bash
# Run all tests
bash .claude/plugins/ralph-advanced/tests/run-tests.sh

# Run specific test suite (examples)
bash .claude/plugins/ralph-advanced/tests/run-tests.sh state-management
bash .claude/plugins/ralph-advanced/tests/run-tests.sh cli-flags
bash .claude/plugins/ralph-advanced/tests/run-tests.sh security  # Run all security tests
```

### Available Test Suites

Run `bash .claude/plugins/ralph-advanced/tests/run-tests.sh` without arguments to see all available suites.

| Category           | Test Suites                                                                                                                                                                     |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Core**           | `plugin-structure`, `state-management`, `cli-flags`, `phase-prompts`, `resume`, `prerequisites`, `skip-flags`, `core-functions`                                                 |
| **Security**       | `heredoc-injection-safety`, `ralph-simple-injection`, `ralph-simple-strict-shell`, `rm-rf-safety`, `temp-filename-security`, `error-message-escaping`, `branch-name-validation` |
| **Linear Flow**    | `remediation-loop`, `total-iteration-cap`, `qa-cycle-tracking`, `qa-output-parsing`, `cycle-env-vars`, `prd-backup-restoration`, `user-confirmation-flow`                       |
| **Infrastructure** | `file-locking`, `orphaned-temp-cleanup`, `isolation`, `exit-code-capture`, `phase2-prompt-fallback`, `test-timeouts`                                                            |
| **Parsing**        | `parseable-block-validation`, `grep-pattern-false-positives`, `scoped-env-vars`                                                                                                 |
| **Documentation**  | `state-file-location-docs`, `env-var-fallback-docs`                                                                                                                             |
| **Fixtures**       | `edge-case-fixtures`, `fixture-helpers`                                                                                                                                         |

### Test Coverage

The test suite verifies:

- **Plugin structure**: Manifest, scripts, commands, skills, documentation
- **State management**: Initialization, updates, validation, corrupted state handling
- **CLI flags**: All options work correctly (`--help`, `--skip-simplify`, `--skip-qa`, `--resume`)
- **Phase prompts**: All prompt files exist and contain required content
- **Resume functionality**: Resume from completed, running, failed, completed_with_findings states
- **Prerequisites**: git, python3 availability and state directory access
- **Skip flags**: `--skip-simplify` and `--skip-qa` behavior
- **Linear flow**: Phase execution, findings collection, user confirmation flow (Schema 2.0)
- **Security**: Injection prevention, safe temp files, branch validation, rm -rf safety

## Completion Signaling: The Promise Tag

### What is `<promise>COMPLETE</promise>`?

The `<promise>COMPLETE</promise>` tag is a structured signal that agents use to communicate workflow completion to the orchestrator. When the agent outputs this tag, it indicates that all user stories in the PRD have been implemented and verified.

### Why Use a Promise Tag?

1. **Reliable Detection**: Unlike natural language ("I'm done!"), the tag provides an unambiguous, machine-parseable completion signal
2. **Orchestrator Integration**: Ralph Advanced watches for this tag to know when to transition to the next phase
3. **Loop Prevention**: The tag prevents infinite implementation loops by clearly signaling completion
4. **Audit Trail**: The tag appears in agent output, making it easy to verify completion in logs

### When to Use It

The agent should output `<promise>COMPLETE</promise>` ONLY when:

- **ALL** user stories in the PRD have `passes: true`
- All quality checks (tests, lint, typecheck) pass
- Code has been committed

### Example Usage

```markdown
All 5 user stories are now implemented and passing. The branch is ready for review.

<promise>COMPLETE</promise>
```

### When NOT to Use It

- There are still stories with `passes: false`
- Quality checks are failing
- Code hasn't been committed yet
- You're unsure if all requirements are met

If any stories remain incomplete, end your response normally and the next iteration will pick up the remaining work.

## Claude Code Tool Compatibility

### Required Tools Per Phase

Each phase of Ralph Advanced requires specific Claude Code tools. If a required tool is unavailable, the phase will fail or degrade functionality.

| Phase                  | Required Tools                                  | Description                                               |
| ---------------------- | ----------------------------------------------- | --------------------------------------------------------- |
| **Phase 1: PRD**       | `Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash` | File operations and git commands for PRD generation       |
| **Phase 1: PRD**       | `AskUserQuestion`                               | **Critical**: Enables interactive clarification questions |
| **Phase 2: Implement** | `Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash` | File operations for code implementation                   |
| **Phase 2: Implement** | `Task`                                          | Spawns sub-agents for parallel work                       |
| **Phase 3: Simplify**  | `Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash` | File operations for code simplification                   |
| **Phase 4: QA**        | `Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash` | File operations for QA assessment                         |
| **Phase 4: QA**        | `WebFetch`                                      | Network requests for API testing (when needed)            |
| **Phase 5: Review**    | `Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash` | File operations for code review                           |
| **Phase 5: Review**    | `Task`                                          | Spawns 4 parallel review agents                           |
| **Phase 6: Confirm**   | `Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash` | File operations for confirmation phase                    |
| **Phase 6: Confirm**   | `AskUserQuestion`                               | **Critical**: Presents findings for user decisions        |

### Optional Tools

These tools enhance functionality but the workflow will gracefully degrade without them:

| Tool              | Phase      | Effect if Missing                                                                  |
| ----------------- | ---------- | ---------------------------------------------------------------------------------- |
| `AskUserQuestion` | Phase 1    | Cannot ask structured multi-choice questions; falls back to free-form conversation |
| `Task`            | Phase 2, 4 | Cannot spawn parallel sub-agents; work proceeds sequentially                       |
| `WebFetch`        | Phase 5    | Cannot make HTTP requests for API verification; must use `curl` via Bash           |
| `Skill`           | Phase 3, 5 | Cannot invoke registered skills; uses inline prompts as fallback                   |

### Tool Availability by Permission Mode

When using default (restricted) permissions, each phase has access only to its specified tool list:

```bash
# Default mode - restricted tools per phase
/ralph-advanced feature-idea.md

# Phase 1 tools: Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion
# Phase 2 tools: Read, Write, Edit, Glob, Grep, Bash, Task
# Phase 3 tools: Read, Write, Edit, Glob, Grep, Bash
# Phase 4 tools: Read, Write, Edit, Glob, Grep, Bash, WebFetch (QA)
# Phase 5 tools: Read, Write, Edit, Glob, Grep, Bash, Task (Review)
# Phase 6 tools: Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion (Confirm)
```

When using `--skip-permissions`, all tools are available in all phases:

```bash
# Full permissions mode - all tools available
/ralph-advanced --skip-permissions feature-idea.md
```

### Critical Tool: AskUserQuestion

**Phase 1 heavily depends on `AskUserQuestion`** for gathering requirements. This tool enables:

- Structured multi-choice questions with predefined options
- Natural back-and-forth clarification conversations
- User preference collection for implementation decisions

If `AskUserQuestion` is unavailable:

1. Phase 1 will still function but can only output questions in text
2. Users must respond in free-form text (no multi-choice)
3. Requirement gathering may be less structured

**Recommendation**: Ensure `AskUserQuestion` is available for optimal Phase 1 experience.

### Verifying Tool Availability

To check which tools are available in your Claude Code environment:

```bash
# List available tools (if claude CLI supports it)
claude --list-tools

# Or check during a session
# The tool list is shown in Claude Code's status/debug output
```

### Troubleshooting Tool Issues

**"Tool not available" errors:**

- Verify you have the latest Claude Code version
- Check if the tool is blocked by workspace/user settings
- Try using `--skip-permissions` (with caution) to bypass restrictions

**Phase 2/4 parallel work not happening:**

- The `Task` tool may be unavailable or restricted
- Work will proceed sequentially instead of in parallel
- This is slower but functionally equivalent

**Phase 5 API verification failing:**

- `WebFetch` may be blocked or unavailable
- Fall back to `curl` commands via Bash tool
- Or skip QA for pure API features with `--skip-qa`

## Troubleshooting

### "No state file found. Cannot resume."

Start a new run without `--resume` flag, or ensure you're in the correct directory.

### "code-simplifier plugin not found"

Phase 3 will be automatically skipped. Install the plugin for full functionality:

```
code-simplifier@claude-plugins-official
```

### Workflow interrupted

Use `--resume` to continue from the last saved state:

```bash
/ralph-advanced --resume
```

### Too many findings in Phase 6

If Phase 6 presents many findings, you can:

1. **Fix important ones**: Select "Fix" for critical issues
2. **Skip minor ones**: Select "Skip" for low-priority items
3. **Defer for later**: Select "Defer" to save for future attention

```bash
# Skip QA to reduce findings
/ralph-advanced --skip-qa feature.md
```

### Orphaned temp files consuming disk space

If the workflow is killed (SIGKILL, system crash, power loss), temp files may not be cleaned up. Ralph Advanced automatically cleans orphaned temp directories older than 24 hours on startup.

To manually clean orphaned temp files:

```bash
# List orphaned temp directories
ls -la ${TMPDIR:-/tmp}/ralph-advanced.* 2>/dev/null

# Clean all orphaned temp directories
rm -rf ${TMPDIR:-/tmp}/ralph-advanced.* 2>/dev/null
```

**Note:** Automatic cleanup only removes files older than 24 hours to avoid interfering with other running instances.

### PRD Backup and Restoration

When Phase 6 (User Confirmation) generates a targeted-fix PRD, Ralph Advanced backs up your original feature PRD.

#### How Backup Works (Schema 2.0)

1. **Phase 6**: User confirms fixes from QA and Review findings
2. **Backup created**: Original PRD backed up to `state/original-prd.json`
3. **Targeted fixes**: Confirmed fixes bundled into `state/targeted-fix-prd.json`
4. **Single pass**: Implementation runs once for confirmed fixes only

#### Backup Location

| File                          | Purpose                                                |
| ----------------------------- | ------------------------------------------------------ |
| `state/original-prd.json`     | Backup of original feature PRD (created before fixes)  |
| `state/prd.json`              | Active PRD (original or targeted-fix)                  |
| `state/targeted-fix-prd.json` | Generated fix stories from Phase 6 (confirmed only)    |
| `state/qa-findings.json`      | Findings collected from Phase 4 QA                     |
| `state/review-findings.json`  | Findings collected from Phase 5 Review                 |
| `state/deferred-findings.json`| Findings user chose to defer for later                 |

#### Restoring the Original PRD

To restart from the original feature PRD:

```bash
# Check if backup exists
ls -la state/original-prd.json

# Restore the original PRD
cp state/original-prd.json state/prd.json

# Reset state to re-run from Phase 2
# (Edit state/orchestration.json to set current_phase to "implement")
```

#### Full Workflow Reset

To completely restart the workflow:

```bash
# Remove all state files
rm -f state/orchestration.json
rm -f state/prd.json
rm -f state/original-prd.json
rm -f state/targeted-fix-prd.json
rm -f state/qa-findings.json
rm -f state/review-findings.json
rm -f state/deferred-findings.json

# Start fresh
/ralph-advanced feature-idea.md
```

#### When Backup Doesn't Exist

If `state/original-prd.json` doesn't exist, it means:

- Phase 6 hasn't run yet or had no confirmed fixes
- The current `state/prd.json` is still the original feature PRD

## License

Part of the Continuum project.
