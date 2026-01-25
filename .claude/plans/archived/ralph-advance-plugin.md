# Plan: Ralph-Advanced Plugin

## Attributions

This plugin builds upon work from:

- **Ralph Wiggum Technique** by [Geoffrey Huntley](https://ghuntley.com/ralph/)
- **Ralph Simple** - Community plugin implementing the loop pattern
- **Ralph Orchestrator** by [Mikey O'Brien](https://github.com/mikeyobrien/ralph-orchestrator)
- **Code Simplifier** - Official Anthropic Claude CLI plugin
- **Compound Engineering** - Development methodology skill

## Overview

**This is a workflow orchestrator, NOT a reimplementation.** Ralph Simple already works and is tested. We don't reinvent it - we just connect it with other existing tools in sequence.

**Core Principle:** Don't reinvent the wheel. We only make 2 small tweaks to Ralph Simple:

1. Use the `/commit` command (without user prompt, **NO co-author by Claude** - clean commits)
2. Add compound engineering mention for better AGENTS.md updates

**The workflow:** PRD → Ralph Simple (implementation) → Code Simplifier → Code Review → (loop back if issues) → QA → Done

**Branch strategy:** Ralph Simple creates `ralph/{feature}` branch. All subsequent phases **stay on this same branch**. When re-entering Ralph Simple after code review, it must continue on the existing branch rather than create a new one.

## Existing Components to Leverage

| Component            | Location                                  | Use Case                                             |
| -------------------- | ----------------------------------------- | ---------------------------------------------------- |
| Ralph Simple         | `.claude/plugins/ralph-simple/`           | PRD→prd.json conversion, implementation loop pattern |
| Ralph Orchestrator   | `.claude/plugins/ralph-orchestrator/`     | Multi-agent support, scratchpad mechanism            |
| Compound Engineering | `.claude/skills/compound-engineering/`    | Plan→Work→Review→Compound methodology                |
| Code Review          | `.claude/commands/code-review.md`         | 4-agent parallel review with severity levels         |
| Code Simplifier      | `code-simplifier@claude-plugins-official` | Official Anthropic plugin for code refinement        |
| PRD Skill            | `.claude/commands/prd.md`                 | PRD generation (currently suggests 3-5 questions)    |

## Workflow Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         RALPH-ADVANCED                               │
│            (Orchestrator using EXISTING plugins/commands)            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  INPUT (plan/idea/text/PRD markdown)                                │
│         │                                                            │
│         ▼                                                            │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ PHASE 1: PRD Creation                                       │    │
│  │ - Convert input to prd.json (like ralph-simple does)        │    │
│  │ - Ask UNLIMITED questions (AskUserQuestion tool)            │    │
│  │ - Creates branch: ralph/{feature}                           │    │
│  │ - OUTPUT: prd.json with user stories                        │    │
│  └──────────────────────────┬──────────────────────────────────┘    │
│                             ▼                                        │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ PHASE 2: RALPH SIMPLE (existing plugin!)                    │    │
│  │ - Run ./ralph.sh from ralph-simple (don't reimplement)      │    │
│  │ - TWEAK 1: Use /commit command (no prompt, NO co-author)    │    │
│  │ - TWEAK 2: Mention compound-engineering for AGENTS.md       │    │
│  │ - Stays on ralph/{feature} branch, can push                 │    │
│  │ - OUTPUT: branch with all feature commits                   │    │
│  └──────────────────────────┬──────────────────────────────────┘    │
│                             ▼                                        │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ PHASE 3: CODE SIMPLIFIER (existing plugin)                  │    │
│  │ - Fresh context, SAME branch                                │    │
│  │ - Run code-simplifier@claude-plugins-official               │    │
│  │ - Commit via /commit (no prompt, NO co-author)              │    │
│  │ - OUTPUT: same branch + simplification commit               │    │
│  └──────────────────────────┬──────────────────────────────────┘    │
│                             ▼                                        │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ PHASE 4: CODE REVIEW (existing command)                     │    │
│  │ - Fresh context, SAME branch                                │    │
│  │ - Run /code-review command                                  │    │
│  │ - OUTPUT: report in tmp/code-reviews/                       │    │
│  │ - If CRITICAL/HIGH/MEDIUM found:                            │    │
│  │   → Convert findings to mini-PRD                            │    │
│  │   → Feed back to Ralph Simple (Phase 2, SAME branch!)       │    │
│  │   → Loop until zero issues (max 5 cycles)                   │    │
│  └──────────────────────────┬──────────────────────────────────┘    │
│                             ▼                                        │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ PHASE 5: QA Assessment                                      │    │
│  │ - Assess: has UI? user-facing behavior?                     │    │
│  │ - If QAable: run verification (dev-browser, API tests)      │    │
│  │ - If findings: convert to PRD → back to Ralph Simple        │    │
│  │ - If not QAable or passes: DONE                             │    │
│  └──────────────────────────┬──────────────────────────────────┘    │
│                             ▼                                        │
│                          COMPLETE                                    │
│           (ralph/{feature} branch ready for PR to main)             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

**Key Principles:**
- Each phase = fresh Claude context, but **SAME git branch** throughout
- We **USE** Ralph Simple, we don't reimplement it
- When re-entering Ralph Simple after code review, it continues on existing branch

## Plugin Structure (ORCHESTRATOR)

**Architecture Reality:**
- Claude plugins have NO dependency system
- **Code Simplifier** is a PLUGIN (executable code from Claude Code team) - cannot be replicated with a skill
- **Ralph Simple** is a PLUGIN (the loop mechanism) - we use it, not reimplement it

**Solution:** Ralph Advanced is a **lightweight orchestrator** that requires external plugins.

### External Plugin Dependency

| Plugin                             | Purpose                          | Installation                        |
| ---------------------------------- | -------------------------------- | ----------------------------------- |
| `code-simplifier@claude-plugins-official` | Code refinement           | Enable in Claude Code settings      |

**Note:** Code Simplifier is the official Anthropic plugin - we CANNOT replicate it with a skill.
We invoke it in Phase 3 via a fresh Claude session.

### Bundled Modified Version

| Component                          | Purpose                          | Notes                               |
| ---------------------------------- | -------------------------------- | ----------------------------------- |
| `ralph-simple/` (modified)         | Implementation loop              | Bundled WITH 2 tweaks applied       |

**Note:** Ralph Simple is community code we CAN modify. We bundle a modified version with:
1. Use `/commit` command (no prompt, no co-author)
2. Mention compound-engineering for AGENTS.md updates

### Plugin Contents (What We Create)

```
.claude/plugins/ralph-advanced/
├── .claude-plugin/
│   └── plugin.json              # Plugin manifest
│
├── commands/
│   ├── ralph-advanced.md        # Main entry point (/ralph-advanced)
│   ├── commit.md                # Modified commit (no prompt, no co-author)
│   └── code-review.md           # 4-agent code review command
│
├── skills/
│   ├── prd/SKILL.md             # PRD generation (unlimited questions)
│   ├── compound-engineering/SKILL.md  # Plan→Work→Review→Compound methodology
│   └── dev-browser/SKILL.md     # Browser automation for QA
│
├── ralph-simple/                 # BUNDLED (modified version!)
│   ├── ralph.sh                 # Loop script (uses our modified prompt)
│   ├── prompt.md                # MODIFIED: /commit, compound-engineering
│   └── progress.txt             # Loop progress tracking
│
├── prompts/
│   ├── phase1-prd.md            # PRD creation instructions
│   ├── phase3-simplify.md       # Instructions for code-simplifier plugin
│   ├── phase4-review.md         # Code review processing
│   ├── phase5-qa.md             # QA assessment
│   └── remediation-prd.md       # Convert findings to mini-PRD
│
├── state/                        # Runtime state (gitignored)
│   └── .gitkeep
│
├── ralph-advanced.sh            # Main orchestration script
├── prd.json.example             # Example PRD format
├── AGENTS.md                    # Plugin documentation
└── README.md                    # User documentation (includes prerequisites)
```

**Architecture Summary:**
- **Ralph Simple**: Bundled and modified (we CAN modify community code)
- **Code Simplifier**: External dependency (we CANNOT replicate official Anthropic plugin)
- **Skills**: PRD, compound-engineering, dev-browser (instructions for Claude)
- **Commands**: Entry point, commit (modified), code-review

## State Files

### orchestration.json

```json
{
  "current_phase": "prd|implementation|simplification|review|qa",
  "phase_status": {
    "prd": "pending|in_progress|complete|failed",
    "implementation": "pending|in_progress|complete|failed",
    "simplification": "pending|in_progress|complete|skipped",
    "review": "pending|in_progress|complete|max_cycles",
    "qa": "pending|in_progress|complete|not_qaable"
  },
  "review_cycle": 0,
  "started_at": "ISO datetime",
  "completed_at": null
}
```

### prd.json (same format as ralph-simple)

```json
{
  "project": "Feature Name",
  "branchName": "ralph-advanced/feature-name",
  "userStories": [
    {
      "id": "US-001",
      "title": "...",
      "description": "...",
      "acceptanceCriteria": ["...", "Tests pass"],
      "priority": 1,
      "passes": false
    }
  ]
}
```

## Configuration & CLI Options

```bash
# Basic usage
./ralph-advanced.sh input.md

# With options
./ralph-advanced.sh input.md \
  --max-iterations 100 \
  --max-review-cycles 5 \
  --skip-simplify \
  --skip-qa \
  --resume

# Options:
#   --max-iterations N     Max implementation iterations (default: unlimited)
#   --max-review-cycles N  Max code review cycles (default: 5)
#   --skip-simplify        Skip code simplification phase
#   --skip-qa              Skip QA assessment phase
#   --resume               Resume from last state
```

## Safety Limits

| Limit                         | Default  | Purpose                                       |
| ----------------------------- | -------- | --------------------------------------------- |
| Max implementation iterations | No limit | User-configurable, run until all stories pass |
| Max review cycles             | 5        | Prevent infinite review loops                 |
| Max simplifier retries        | 3        | Skip if simplification keeps breaking         |
| Per-phase timeout             | 4 hours  | Prevent runaway sessions                      |

## Key Modifications to Existing Components

### 1. PRD Skill Enhancement

- Remove the "3-5 questions" recommendation
- Add explicit instruction: "Ask as many questions as needed until fully understood"
- Use **AskUserQuestion tool** with one question at a time (not multiple choice letters)
- Allow user to provide free-form answers to each question

### 2. Implementation Prompt

- Integrate compound-engineering methodology explicitly
- Add AGENTS.md update requirement (from ralph-simple's prompt.md)
- Ensure tests pass before marking story complete

### 3. Code Review → PRD Conversion

- Parse review output for CRITICAL/HIGH/MEDIUM findings
- Generate mini-PRD with findings as user stories
- Set appropriate priority based on severity

### 4. Automated Commits (No User Prompt)

The existing `/commit` command asks for user confirmation. For automation:

- Follow the same message format (title ≤50 chars, body wrapped at 72)
- **NO co-author by Claude** - keep commit history clean (no attribution lines)
- Use HEREDOC format for commit messages
- **Skip the confirmation prompt** - commit automatically after quality checks pass
- **Pushing is OK** on the `ralph/*` branch (Ralph Simple already handles this)

## Main Script Logic (ralph-advanced.sh)

```bash
#!/bin/bash
# Ralph Advanced - Orchestrates EXTERNAL plugins in sequence
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RALPH_SIMPLE_DIR="$SCRIPT_DIR/ralph-simple"  # Bundled modified version!
STATE_DIR="$SCRIPT_DIR/state"

# Defaults
MAX_ITERATIONS=0  # 0 = unlimited
MAX_REVIEW_CYCLES=5
SKIP_SIMPLIFY=false
SKIP_QA=false
RESUME=false

# Check prerequisites (only external dependency is code-simplifier)
check_prerequisites() {
  # Bundled ralph-simple should always exist
  if [ ! -f "$RALPH_SIMPLE_DIR/ralph.sh" ]; then
    echo "❌ Bundled ralph-simple not found - plugin may be corrupted"
    exit 1
  fi

  # code-simplifier is external - warn if not available
  echo "⚠️  Prerequisite: code-simplifier@claude-plugins-official must be installed"
  echo "   Enable it in Claude Code settings if you haven't already"
}

# Phase 2: Run bundled Ralph Simple (modified version)
run_ralph_simple() {
  echo "═══════════════════════════════════════"
  echo "  Phase 2: Running Ralph Simple (bundled)"
  echo "═══════════════════════════════════════"

  # Copy prd.json to ralph-simple location
  cp "$STATE_DIR/prd.json" "$RALPH_SIMPLE_DIR/prd.json"

  # Run our bundled ralph-simple with modifications:
  # - Uses /commit command (no prompt, no co-author)
  # - Mentions compound-engineering for AGENTS.md
  "$RALPH_SIMPLE_DIR/ralph.sh" "$MAX_ITERATIONS"
}

# Phase 3: Invoke Code Simplifier PLUGIN (external!)
run_code_simplifier() {
  echo "═══════════════════════════════════════"
  echo "  Phase 3: Running Code Simplifier Plugin"
  echo "═══════════════════════════════════════"

  # Fresh Claude session with code-simplifier plugin
  # The actual plugin does the work - we just invoke it
  cat "$SCRIPT_DIR/prompts/phase3-simplify.md" | \
    claude --dangerously-skip-permissions --print 2>&1 | tee /dev/stderr
}

# Main orchestration loop
main() {
  check_prerequisites
  init_state

  while true; do
    PHASE=$(get_current_phase)

    case "$PHASE" in
      "prd")           run_phase "phase1-prd" && advance_phase ;;
      "implementation") run_ralph_simple && advance_phase ;;     # External plugin!
      "simplification") [ "$SKIP_SIMPLIFY" = true ] && skip_phase || run_code_simplifier && advance_phase ;;  # External plugin!
      "review")        run_phase_review ;;  # May loop back to implementation
      "qa")            [ "$SKIP_QA" = true ] && skip_phase || run_phase "phase5-qa" ;;
      "complete")      echo "All phases complete!"; exit 0 ;;
    esac
  done
}
```

**Key Insight:**
- Phase 2 runs BUNDLED ralph-simple (modified with /commit and compound-engineering)
- Phase 3 starts a Claude session that invokes EXTERNAL code-simplifier PLUGIN
- Ralph Simple = bundled + modified (we CAN modify community code)
- Code Simplifier = external dependency (we CANNOT replicate official plugin)

## Implementation Steps

1. **Create plugin directory structure**
2. **Write plugin.json manifest**
3. **Write ralph-advanced.sh orchestration script**
   - Phase state machine
   - Fresh Claude sessions per phase
   - State persistence
   - **For Phase 2: invoke Ralph Simple's ./ralph.sh directly**
4. **Modify Ralph Simple's prompt.md** (minimal changes only)
   - Use /commit command instead of raw git commit
   - Mention compound-engineering for AGENTS.md updates
   - Ensure it stays on existing branch when re-entering
5. **Write phase prompts**
   - phase1-prd.md (unlimited questions, creates prd.json)
   - phase3-simplify.md (invoke code-simplifier, use /commit)
   - phase4-review.md (run /code-review, parse findings)
   - phase5-qa.md (assess and verify)
   - remediation-prd.md (convert findings to stories for re-run)
6. **Write command entry point** (commands/ralph-advanced.md)
7. **Write README.md documentation**
8. **Test end-to-end workflow**

## Files to Create

This plugin **bundles a modified Ralph Simple** and **requires external code-simplifier**.

### Plugin Manifest (1 file):
- `.claude/plugins/ralph-advanced/.claude-plugin/plugin.json`

### Commands (3 files):
- `.claude/plugins/ralph-advanced/commands/ralph-advanced.md` - Main entry point
- `.claude/plugins/ralph-advanced/commands/commit.md` - Modified commit (no prompt, no co-author)
- `.claude/plugins/ralph-advanced/commands/code-review.md` - 4-agent parallel review

### Skills (3 files):
- `.claude/plugins/ralph-advanced/skills/prd/SKILL.md` - PRD generation (unlimited questions)
- `.claude/plugins/ralph-advanced/skills/compound-engineering/SKILL.md` - Plan→Work→Review→Compound methodology
- `.claude/plugins/ralph-advanced/skills/dev-browser/SKILL.md` - Browser automation for QA

### Bundled Ralph Simple (3 files):
- `.claude/plugins/ralph-advanced/ralph-simple/ralph.sh` - Loop script
- `.claude/plugins/ralph-advanced/ralph-simple/prompt.md` - MODIFIED with /commit and compound-engineering
- `.claude/plugins/ralph-advanced/ralph-simple/progress.txt` - Loop tracking (template)

### Prompts (5 files):
- `.claude/plugins/ralph-advanced/prompts/phase1-prd.md` - PRD creation instructions
- `.claude/plugins/ralph-advanced/prompts/phase3-simplify.md` - Code-simplifier plugin invocation
- `.claude/plugins/ralph-advanced/prompts/phase4-review.md` - Review & findings parsing
- `.claude/plugins/ralph-advanced/prompts/phase5-qa.md` - QA assessment
- `.claude/plugins/ralph-advanced/prompts/remediation-prd.md` - Findings to PRD conversion

### Other (4 files):
- `.claude/plugins/ralph-advanced/ralph-advanced.sh` - Orchestration script
- `.claude/plugins/ralph-advanced/prd.json.example` - Example format
- `.claude/plugins/ralph-advanced/AGENTS.md` - Plugin documentation
- `.claude/plugins/ralph-advanced/README.md` - User documentation (includes prerequisites!)

**Total: 19 files**

### External Dependency (User Must Install)
- `code-simplifier@claude-plugins-official` plugin - REQUIRED for Phase 3 (cannot be replicated)

## Verification

### Manual Testing

1. **Phase 1 (PRD)**: Run with a simple idea, verify unlimited questions work
2. **Phase 2 (Implementation)**: Create a 2-3 story PRD, verify compound-engineering flow
3. **Phase 3 (Simplification)**: Verify code-simplifier runs and tests pass
4. **Phase 4 (Review)**: Verify /code-review integration and findings parsing
5. **Phase 5 (QA)**: Test with UI feature vs internal refactoring

### Edge Cases to Test

- Feature with no QAable components → should skip QA
- Code review finds zero issues on first pass → should proceed to QA
- Simplification breaks tests → should revert and skip gracefully
- --skip-simplify flag → should skip Phase 3
- --resume flag → should continue from last state

### End-to-End Test

```bash
# Create a simple test feature
echo "Add a utility function to calculate Fibonacci numbers with tests" > test-feature.md

# Run ralph-advanced
./ralph-advanced.sh test-feature.md --max-iterations 10 --max-review-cycles 1

# Verify:
# - prd.json created with user stories
# - Implementation committed
# - Code simplified (if not skipped)
# - Code review passed or remediation applied
# - QA assessment completed
```

## Design Decisions

| Decision             | Choice                                             | Rationale                                                              |
| -------------------- | -------------------------------------------------- | ---------------------------------------------------------------------- |
| Base approach        | Orchestrator (not reimplementation)                | Ralph Simple works. We just connect it with other tools.               |
| Implementation       | Use Ralph Simple directly                          | Don't reinvent. Just modify prompt.md with 2 small tweaks.             |
| Code simplifier      | Optional                                           | Configurable via `--skip-simplify` flag. Some users may want speed.    |
| QA criteria          | UI changes, user-facing behavior, OR agent decides | Agent assesses based on context but defaults to these signals.         |
| Commits              | /commit command, NO co-author, no user prompt      | Clean commit history. Automation without attribution clutter.          |
| Pushing              | OK on ralph/* branch                               | Ralph Simple already creates the branch, pushing is expected.          |
| PRD questions        | AskUserQuestion tool                               | One question at a time, free-form answers (not multiple choice).       |
| Max iterations       | No default limit                                   | User can run as many as needed until all stories pass.                 |
| Branch strategy      | Same branch throughout all phases                  | Ralph Simple creates branch; all phases stay on it.                    |

## Plugin Compatibility

The plugin will work with Claude Code's plugin system:

**Directory Structure (following official format):**

```
.claude/plugins/ralph-advanced/
├── .claude-plugin/
│   └── plugin.json        # Required: Plugin manifest with metadata
├── commands/
│   └── ralph-advanced.md  # Entry point command (invoked as /ralph-advanced)
├── agents/                # Agent definitions (for Task tool)
└── ...                    # Other files (prompts, scripts)
```

**Invocation:**

- Users add the plugin via Claude Code settings or marketplace
- Run `/ralph-advanced` to start the workflow
- The command invokes the bash script which orchestrates fresh sessions

**Bash vs Python:** Both work fine as plugins. Bash is simpler and has no dependencies.
The orchestration script is invoked from the command prompt via `bash` tool.

## QA Assessment Logic

A feature is QAable if ANY of these are true:

1. **Has UI changes** - Any frontend components, pages, or visual changes
2. **Has user-facing behavior** - Any change a user would notice (not internal refactoring)
3. **Agent's judgment** - The QA agent can determine based on context

If none apply (pure refactoring, internal optimization), skip QA and mark complete.
