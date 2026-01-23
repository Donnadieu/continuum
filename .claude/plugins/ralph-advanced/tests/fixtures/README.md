# Test Fixtures

This directory contains reusable test fixtures for the Ralph Advanced plugin test suite.

## Fixture Naming Convention

Fixtures follow a consistent naming pattern:

```
{type}-{description}.json
```

- **type**: The type of fixture (`state`, `prd`, etc.)
- **description**: A brief description of the fixture's purpose (kebab-case)

## Available Fixtures

### State Fixtures

State fixtures represent orchestration state at various phases of execution.

| Fixture | Description | Use Case |
|---------|-------------|----------|
| `state-initial.json` | Fresh state at PRD phase | Testing initial state setup |
| `state-implement-phase.json` | State during implementation | Testing mid-workflow state |
| `state-qa-phase.json` | State during QA (Phase 4) | Testing QA phase logic |
| `state-review-phase.json` | State during code review (Phase 5) | Testing review phase logic |
| `state-confirm-phase.json` | State during user confirmation (Phase 6) | Testing confirm phase logic |
| `state-incomplete.json` | Missing required fields | Testing validation |
| `state-max-cycles.json` | Max cycles reached with warnings | Testing cycle limit handling |
| `state-review-max.json` | Max review cycles reached | Testing cycle limits |

### PRD Fixtures

PRD fixtures represent project definition files with various configurations.

| Fixture | Description | Use Case |
|---------|-------------|----------|
| `prd-basic.json` | Simple PRD with branch and project | Basic functionality tests |
| `prd-safe-branch.json` | PRD with safe branch name | Baseline for security tests |
| `prd-quoted-branch.json` | PRD for paths containing quotes | File path with quote characters |
| `prd-backtick-branch.json` | PRD for paths containing backticks | File path with backtick characters |
| `prd-dollar-branch.json` | PRD for paths containing dollar signs | File path with dollar sign characters |
| `prd-injection-backtick.json` | PRD with `` `whoami` `` payload | **Security**: Backtick injection prevention |
| `prd-injection-dollar.json` | PRD with `$(id)` payload | **Security**: Dollar substitution prevention |
| `prd-injection-semicolon.json` | PRD with `; rm -rf /` payload | **Security**: Command chain prevention |
| `prd-injection-pipe.json` | PRD with `\| cat /etc/passwd` payload | **Security**: Pipe injection prevention |
| `prd-minimal.json` | Minimal required fields only | Edge case validation |
| `prd-empty-stories.json` | PRD with empty stories array | Empty array handling |
| `prd-unicode.json` | PRD with international characters | Unicode support |
| `prd-special-chars.json` | PRD with shell metacharacters | Injection prevention |
| `prd-long-branch.json` | PRD with very long branch name | Length limit testing |
| `sample-prd.json` | Complete example PRD | Reference/documentation |

### Other Fixtures

| Fixture | Description | Use Case |
|---------|-------------|----------|
| `sample-input.md` | Sample markdown input | Input parsing tests |

## Using Fixtures in Tests

### Loading a Fixture

Use the `load_fixture()` function to get the full path to a fixture:

```bash
local state_file
state_file=$(load_fixture "state-initial.json")
# Returns: /path/to/fixtures/state-initial.json
```

### Copying a Fixture for Modification

When you need to modify a fixture during a test, copy it first:

```bash
local state_file
state_file=$(load_fixture "state-initial.json" "$TMP_DIR/state.json")
# Copies fixture to temp directory and returns new path
```

### Example Usage

```bash
test_example() {
    setup_test_env

    # Load fixture directly (read-only)
    local source_file
    source_file=$(load_fixture "state-initial.json")
    assert_file_exists "$source_file" "Fixture should exist"

    # Copy fixture for modification
    local work_file="$TMP_DIR/state.json"
    copy_fixture "state-initial.json" "$work_file"

    # Modify the copy
    python3 - "$work_file" << 'PYEOF'
import json, sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['current_phase'] = 'implement'
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    # Assert on modified file
    assert_json_field "$work_file" "current_phase" "implement"

    cleanup_test_env
}
```

## Adding New Fixtures

1. Create the JSON file in this directory following the naming convention
2. Add an entry to the appropriate table above
3. Use the fixture in tests via `load_fixture()` or `copy_fixture()`

## Fixture Validation

All fixtures must:
- Be valid JSON (no trailing commas, proper quotes)
- Follow the appropriate schema for their type
- Have a corresponding entry in this README
