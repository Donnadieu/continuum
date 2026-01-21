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

| Option | Default | Description |
|--------|---------|-------------|
| `--max-iterations N` | 50 | Maximum iterations per implementation phase |
| `--max-review-cycles N` | 5 | Maximum code review cycles before proceeding |
| `--skip-simplify` | false | Skip Phase 3 (Code Simplifier) |
| `--skip-qa` | false | Skip Phase 5 (QA Assessment) |
| `--resume` | false | Resume from last saved state |
| `-h, --help` | - | Show help message |

### Examples

```bash
# Full workflow with defaults
/ralph-advanced feature-idea.md

# Faster workflow (skip optional phases)
/ralph-advanced --skip-simplify --skip-qa feature.md

# Limit review cycles for quicker completion
/ralph-advanced --max-review-cycles 2 feature.md

# Resume after interruption
/ralph-advanced --resume
```

## Workflow Phases

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│  ┌─────────┐    ┌───────────┐    ┌──────────┐    ┌──────────┐ │
│  │ Phase 1 │───▶│  Phase 2  │───▶│ Phase 3  │───▶│ Phase 4  │ │
│  │   PRD   │    │ Implement │    │ Simplify │    │  Review  │ │
│  └─────────┘    └───────────┘    └──────────┘    └──────────┘ │
│                       ▲                               │        │
│                       │    ◀──────── if issues ───────┤        │
│                       │                               ▼        │
│                       │                          ┌──────────┐  │
│                       │                          │ Phase 5  │  │
│                       └──────── if issues ───────│    QA    │  │
│                                                  └──────────┘  │
│                                                        │       │
│                                                        ▼       │
│                                                  ┌──────────┐  │
│                                                  │ Complete │  │
│                                                  │ (PR Ready)│  │
│                                                  └──────────┘  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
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
- Requires code-simplifier plugin
- Automatically skipped if plugin not installed
- Reverts if tests fail after simplification

### Phase 4: Code Review
Runs 4-agent parallel code review.
- Agents: Backend API, Backend Infra, Frontend, Architecture
- Findings categorized: CRITICAL, HIGH, MEDIUM, LOW
- CRITICAL/HIGH/MEDIUM findings trigger remediation loop
- Maximum 5 cycles (configurable via `--max-review-cycles`)

### Phase 5: QA Assessment (Optional)
Verifies feature works as expected.
- Determines if feature is QA-able (UI, API, Backend, etc.)
- Uses dev-browser skill for UI verification
- Skips gracefully for non-QA-able features

## State Management

State is persisted to `state/orchestration.json`:

```json
{
  "input_file": "feature-idea.md",
  "current_phase": "review",
  "phase_status": {
    "prd": "completed",
    "implement": "completed",
    "simplify": "skipped",
    "review": "running",
    "qa": "pending"
  },
  "review_cycle": 1,
  "max_review_cycles": 5,
  "started_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T11:45:00Z"
}
```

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
│   │   ├── ralph-advanced.md  # Main entry point
│   │   ├── commit.md          # Automated commit
│   │   └── code-review.md     # 4-agent code review
│   └── skills/
│       ├── prd/               # PRD generation
│       ├── compound-engineering/  # AGENTS.md updates
│       └── dev-browser/       # Browser QA
├── prompts/
│   ├── phase1-prd.md         # PRD generation prompt
│   ├── phase3-simplify.md    # Simplification prompt
│   ├── phase4-review.md      # Code review prompt
│   ├── phase5-qa.md          # QA assessment prompt
│   └── remediation-prd.md    # Finding → Story conversion
├── ralph-simple/
│   ├── ralph.sh              # Implementation loop
│   ├── prompt.md             # Implementation instructions
│   └── progress.txt.template # Progress log template
├── state/
│   └── orchestration.json    # Workflow state (generated)
├── tests/
│   ├── run-tests.sh          # End-to-end test runner
│   └── fixtures/             # Test fixtures
│       ├── sample-input.md   # Sample feature request
│       └── sample-prd.json   # Example PRD format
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

# Run specific test suite
bash .claude/plugins/ralph-advanced/tests/run-tests.sh state-management
bash .claude/plugins/ralph-advanced/tests/run-tests.sh cli-flags
bash .claude/plugins/ralph-advanced/tests/run-tests.sh phase-prompts
bash .claude/plugins/ralph-advanced/tests/run-tests.sh resume
bash .claude/plugins/ralph-advanced/tests/run-tests.sh prerequisites
bash .claude/plugins/ralph-advanced/tests/run-tests.sh skip-flags
bash .claude/plugins/ralph-advanced/tests/run-tests.sh remediation-loop
bash .claude/plugins/ralph-advanced/tests/run-tests.sh plugin-structure
```

### Test Coverage

The test suite verifies:
- **Plugin structure**: Manifest, scripts, commands, skills, documentation
- **State management**: Initialization, updates, validation, corrupted state handling
- **CLI flags**: All options work correctly (`--help`, `--skip-simplify`, `--skip-qa`, `--resume`)
- **Phase prompts**: All prompt files exist and contain required content
- **Resume functionality**: Resume from completed, running, failed, needs_remediation states
- **Prerequisites**: git, python3 availability and state directory access
- **Skip flags**: `--skip-simplify` and `--skip-qa` behavior
- **Remediation loop**: Review cycle increment, max cycles detection, remediation flow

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

### Max review cycles reached
The workflow will proceed with warnings. Increase the limit if needed:
```bash
/ralph-advanced --max-review-cycles 10 feature.md
```

## License

Part of the Continuum project.
