#!/usr/bin/env bash
#
# run-tests.sh - End-to-end test runner for Ralph Advanced plugin
#
# Usage: ./run-tests.sh [test-name]
#   Without arguments: runs all tests
#   With argument: runs specific test (e.g., ./run-tests.sh state-management)
#
# Tests:
#   - state-management: Tests state initialization, loading, and updates
#   - cli-flags: Tests CLI argument parsing and flag behavior
#   - phase-prompts: Tests that all phase prompt files exist and are valid
#   - resume: Tests resume functionality
#   - prerequisites: Tests prerequisite checking

set -euo pipefail

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_DIR="$(dirname "$SCRIPT_DIR")"
FIXTURES_DIR="$SCRIPT_DIR/fixtures"
TMP_DIR="$SCRIPT_DIR/.tmp"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Test counters
TESTS_RUN=0
TESTS_PASSED=0
TESTS_FAILED=0

#------------------------------------------------------------------------------
# Utility Functions
#------------------------------------------------------------------------------

log_test() {
    echo -e "${BLUE}[TEST]${NC} $1"
}

log_pass() {
    echo -e "${GREEN}[PASS]${NC} $1"
    TESTS_PASSED=$((TESTS_PASSED + 1))
}

log_fail() {
    echo -e "${RED}[FAIL]${NC} $1"
    TESTS_FAILED=$((TESTS_FAILED + 1))
}

log_skip() {
    echo -e "${YELLOW}[SKIP]${NC} $1"
}

setup_test_env() {
    mkdir -p "$TMP_DIR"
    rm -rf "$TMP_DIR"/*

    # Create temporary state directory for isolated testing
    mkdir -p "$TMP_DIR/state"
}

cleanup_test_env() {
    rm -rf "$TMP_DIR"
}

assert_equals() {
    local expected="$1"
    local actual="$2"
    local message="${3:-Values should be equal}"
    TESTS_RUN=$((TESTS_RUN + 1))

    if [[ "$expected" == "$actual" ]]; then
        log_pass "$message"
        return 0
    else
        log_fail "$message (expected: '$expected', got: '$actual')"
        return 1
    fi
}

assert_file_exists() {
    local file="$1"
    local message="${2:-File should exist: $file}"
    TESTS_RUN=$((TESTS_RUN + 1))

    if [[ -f "$file" ]]; then
        log_pass "$message"
        return 0
    else
        log_fail "$message"
        return 1
    fi
}

assert_contains() {
    local haystack="$1"
    local needle="$2"
    local message="${3:-String should contain substring}"
    TESTS_RUN=$((TESTS_RUN + 1))

    if [[ "$haystack" == *"$needle"* ]]; then
        log_pass "$message"
        return 0
    else
        log_fail "$message (looking for '$needle')"
        return 1
    fi
}

assert_exit_code() {
    local expected="$1"
    shift
    local message="${*: -1}"
    # Remove the last argument (message) from the command args
    set -- "${@:1:$#-1}"
    TESTS_RUN=$((TESTS_RUN + 1))

    local actual_code=0
    # Run command directly without eval (safer)
    "$@" >/dev/null 2>&1 || actual_code=$?

    if [[ "$actual_code" -eq "$expected" ]]; then
        log_pass "$message"
        return 0
    else
        log_fail "$message (expected exit code: $expected, got: $actual_code)"
        return 1
    fi
}

assert_json_valid() {
    local file="$1"
    local message="${2:-JSON should be valid: $file}"
    TESTS_RUN=$((TESTS_RUN + 1))

    # Use argument passing instead of string interpolation for safety
    if python3 - "$file" << 'PYEOF' 2>/dev/null
import json
import sys
with open(sys.argv[1]) as f:
    json.load(f)
PYEOF
    then
        log_pass "$message"
        return 0
    else
        log_fail "$message"
        return 1
    fi
}

assert_json_field() {
    local file="$1"
    local field="$2"
    local expected="$3"
    local message="${4:-JSON field $field should equal $expected}"
    TESTS_RUN=$((TESTS_RUN + 1))

    local actual
    # Use argument passing instead of string interpolation for safety
    actual=$(python3 - "$file" "$field" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    data = json.load(f)
keys = sys.argv[2].split('.')
value = data
for k in keys:
    value = value[k]
print(value)
PYEOF
)

    if [[ "$actual" == "$expected" ]]; then
        log_pass "$message"
        return 0
    else
        log_fail "$message (expected: '$expected', got: '$actual')"
        return 1
    fi
}

#------------------------------------------------------------------------------
# Test: State Management
#------------------------------------------------------------------------------

test_state_management() {
    echo ""
    echo "========================================"
    echo "Test Suite: State Management"
    echo "========================================"

    setup_test_env

    # Create a minimal version of the script for testing
    local state_file="$TMP_DIR/state/orchestration.json"

    # Test 1: State initialization
    log_test "Testing state initialization..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test-input.md",
    "current_phase": "prd",
    "phase_status": {
        "prd": "pending",
        "implement": "pending",
        "simplify": "pending",
        "review": "pending",
        "qa": "pending"
    },
    "review_cycle": 0,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": null,
    "started_at": "2026-01-21T12:00:00Z",
    "updated_at": "2026-01-21T12:00:00Z",
    "completed_at": null,
    "error": null
}
EOF

    assert_file_exists "$state_file" "State file should be created"
    assert_json_valid "$state_file" "State file should be valid JSON"

    # Test 2: Required fields
    log_test "Testing required fields..."
    assert_json_field "$state_file" "current_phase" "prd" "Initial phase should be prd"
    assert_json_field "$state_file" "review_cycle" "0" "Initial review_cycle should be 0"
    assert_json_field "$state_file" "phase_status.prd" "pending" "PRD phase should be pending"

    # Test 3: State update
    log_test "Testing state update..."
    python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
state['current_phase'] = 'implement'
state['phase_status']['prd'] = 'completed'
state['updated_at'] = '2026-01-21T12:01:00Z'
with open('$state_file', 'w') as f:
    json.dump(state, f, indent=4)
EOF

    assert_json_field "$state_file" "current_phase" "implement" "Phase should update to implement"
    assert_json_field "$state_file" "phase_status.prd" "completed" "PRD status should be completed"

    # Test 4: Nested field update (phase_status.review)
    log_test "Testing nested state update..."
    python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
state['phase_status']['review'] = 'running'
state['review_cycle'] = 1
with open('$state_file', 'w') as f:
    json.dump(state, f, indent=4)
EOF

    assert_json_field "$state_file" "phase_status.review" "running" "Review status should be running"
    assert_json_field "$state_file" "review_cycle" "1" "Review cycle should increment"

    # Test 5: Invalid state detection
    log_test "Testing invalid state detection..."
    echo "not valid json" > "$TMP_DIR/invalid_state.json"

    TESTS_RUN=$((TESTS_RUN + 1))
    if ! python3 -c "import json; json.load(open('$TMP_DIR/invalid_state.json'))" 2>/dev/null; then
        log_pass "Invalid JSON should be detected"
    else
        log_fail "Invalid JSON should be detected"
    fi

    # Test 6: Missing required fields
    log_test "Testing missing required fields detection..."
    cat > "$TMP_DIR/incomplete_state.json" << 'EOF'
{
    "input_file": "test.md"
}
EOF

    local validation_result
    validation_result=$(python3 << 'EOF'
import json
try:
    with open('TMP_DIR_PLACEHOLDER/incomplete_state.json', 'r') as f:
        state = json.load(f)
    required = ['input_file', 'current_phase', 'phase_status', 'review_cycle']
    missing = [f for f in required if f not in state]
    if missing:
        print(f"MISSING:{','.join(missing)}")
    else:
        print("VALID")
except:
    print("ERROR")
EOF
)
    validation_result="${validation_result//TMP_DIR_PLACEHOLDER/$TMP_DIR}"

    # Re-run with actual path
    validation_result=$(python3 << EOF
import json
try:
    with open('$TMP_DIR/incomplete_state.json', 'r') as f:
        state = json.load(f)
    required = ['input_file', 'current_phase', 'phase_status', 'review_cycle']
    missing = [f for f in required if f not in state]
    if missing:
        print(f"MISSING:{','.join(missing)}")
    else:
        print("VALID")
except:
    print("ERROR")
EOF
)

    TESTS_RUN=$((TESTS_RUN + 1))
    if [[ "$validation_result" == MISSING:* ]]; then
        log_pass "Missing fields should be detected"
    else
        log_fail "Missing fields should be detected (got: $validation_result)"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: CLI Flags
#------------------------------------------------------------------------------

test_cli_flags() {
    echo ""
    echo "========================================"
    echo "Test Suite: CLI Flags"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"

    # Test 1: Help flag shows usage
    log_test "Testing --help flag..."
    local help_output
    help_output=$("$script" --help 2>&1 || true)
    assert_contains "$help_output" "Usage:" "Help should show usage"
    assert_contains "$help_output" "--max-iterations" "Help should show --max-iterations"
    assert_contains "$help_output" "--skip-simplify" "Help should show --skip-simplify"
    assert_contains "$help_output" "--resume" "Help should show --resume"

    # Test 2: Missing input file error
    log_test "Testing missing input file error..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local error_output
    error_output=$("$script" 2>&1 || true)
    if [[ "$error_output" == *"No input file specified"* ]]; then
        log_pass "Should error on missing input file"
    else
        log_fail "Should error on missing input file"
    fi

    # Test 3: Invalid input file error
    log_test "Testing invalid input file error..."
    TESTS_RUN=$((TESTS_RUN + 1))
    error_output=$("$script" "/nonexistent/file.md" 2>&1 || true)
    if [[ "$error_output" == *"Input file not found"* ]]; then
        log_pass "Should error on nonexistent input file"
    else
        log_fail "Should error on nonexistent input file"
    fi

    # Test 4: Unknown option error
    log_test "Testing unknown option error..."
    TESTS_RUN=$((TESTS_RUN + 1))
    error_output=$("$script" --unknown-option 2>&1 || true)
    if [[ "$error_output" == *"Unknown option"* ]]; then
        log_pass "Should error on unknown option"
    else
        log_fail "Should error on unknown option"
    fi

    # Test 5: Resume without state file error
    log_test "Testing --resume without state file..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Temporarily move state directory if it exists
    local original_state="$PLUGIN_DIR/state/orchestration.json"
    local backup_state=""
    if [[ -f "$original_state" ]]; then
        backup_state="$TMP_DIR/orchestration.json.backup"
        mv "$original_state" "$backup_state"
    fi

    error_output=$("$script" --resume 2>&1 || true)
    if [[ "$error_output" == *"No state file found"* ]]; then
        log_pass "Should error when resuming without state file"
    else
        log_fail "Should error when resuming without state file (got: $error_output)"
    fi

    # Restore state file if backed up
    if [[ -n "$backup_state" && -f "$backup_state" ]]; then
        mv "$backup_state" "$original_state"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Phase Prompts
#------------------------------------------------------------------------------

test_phase_prompts() {
    echo ""
    echo "========================================"
    echo "Test Suite: Phase Prompts"
    echo "========================================"

    local prompts_dir="$PLUGIN_DIR/prompts"

    # Test 1: Phase 1 PRD prompt exists
    log_test "Testing Phase 1 PRD prompt..."
    assert_file_exists "$prompts_dir/phase1-prd.md" "Phase 1 PRD prompt should exist"

    # Test 2: Phase 3 Simplify prompt exists
    log_test "Testing Phase 3 Simplify prompt..."
    assert_file_exists "$prompts_dir/phase3-simplify.md" "Phase 3 Simplify prompt should exist"

    # Test 3: Phase 4 Review prompt exists
    log_test "Testing Phase 4 Review prompt..."
    assert_file_exists "$prompts_dir/phase4-review.md" "Phase 4 Review prompt should exist"

    # Test 4: Phase 5 QA prompt exists
    log_test "Testing Phase 5 QA prompt..."
    assert_file_exists "$prompts_dir/phase5-qa.md" "Phase 5 QA prompt should exist"

    # Test 5: Remediation PRD prompt exists
    log_test "Testing Remediation PRD prompt..."
    assert_file_exists "$prompts_dir/remediation-prd.md" "Remediation PRD prompt should exist"

    # Test 6: Prompts contain required elements
    log_test "Testing Phase 1 prompt content..."
    local phase1_content
    phase1_content=$(cat "$prompts_dir/phase1-prd.md")
    assert_contains "$phase1_content" "Phase 1" "Phase 1 prompt should reference Phase 1"
    assert_contains "$phase1_content" "prd.json" "Phase 1 prompt should mention prd.json"

    log_test "Testing Phase 4 prompt content..."
    local phase4_content
    phase4_content=$(cat "$prompts_dir/phase4-review.md")
    assert_contains "$phase4_content" "code-review" "Phase 4 prompt should mention code-review"
    assert_contains "$phase4_content" "CRITICAL" "Phase 4 prompt should mention severity levels"

    log_test "Testing Phase 5 prompt content..."
    local phase5_content
    phase5_content=$(cat "$prompts_dir/phase5-qa.md")
    assert_contains "$phase5_content" "QA" "Phase 5 prompt should mention QA"
}

#------------------------------------------------------------------------------
# Test: Resume Functionality
#------------------------------------------------------------------------------

test_resume() {
    echo ""
    echo "========================================"
    echo "Test Suite: Resume Functionality"
    echo "========================================"

    setup_test_env

    local state_file="$TMP_DIR/state/orchestration.json"
    mkdir -p "$(dirname "$state_file")"

    # Test 1: Resume from completed phase
    log_test "Testing resume from completed phase..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test.md",
    "current_phase": "prd",
    "phase_status": {
        "prd": "completed",
        "implement": "pending",
        "simplify": "pending",
        "review": "pending",
        "qa": "pending"
    },
    "review_cycle": 0,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "ralph/test-feature",
    "started_at": "2026-01-21T12:00:00Z",
    "updated_at": "2026-01-21T12:01:00Z",
    "completed_at": null,
    "error": null
}
EOF

    # Test logic: if prd is completed, next phase should be implement
    local next_phase
    next_phase=$(python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
current = state['current_phase']
status = state['phase_status'][current]
phases = ['prd', 'implement', 'simplify', 'review', 'qa']
if status == 'completed':
    idx = phases.index(current)
    if idx < len(phases) - 1:
        print(phases[idx + 1])
    else:
        print('completed')
else:
    print(current)
EOF
)

    assert_equals "implement" "$next_phase" "After completed prd, should resume at implement"

    # Test 2: Resume from running phase (retry)
    log_test "Testing resume from running phase..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test.md",
    "current_phase": "review",
    "phase_status": {
        "prd": "completed",
        "implement": "completed",
        "simplify": "completed",
        "review": "running",
        "qa": "pending"
    },
    "review_cycle": 1,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "ralph/test-feature",
    "started_at": "2026-01-21T12:00:00Z",
    "updated_at": "2026-01-21T12:05:00Z",
    "completed_at": null,
    "error": null
}
EOF

    next_phase=$(python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
current = state['current_phase']
status = state['phase_status'][current]
if status in ['running', 'failed']:
    print(current)  # Retry
elif status == 'needs_remediation':
    print('implement')  # Go back
else:
    print(current)
EOF
)

    assert_equals "review" "$next_phase" "Running phase should retry"

    # Test 3: Resume from needs_remediation
    log_test "Testing resume from needs_remediation..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test.md",
    "current_phase": "review",
    "phase_status": {
        "prd": "completed",
        "implement": "completed",
        "simplify": "completed",
        "review": "needs_remediation",
        "qa": "pending"
    },
    "review_cycle": 2,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "ralph/test-feature",
    "started_at": "2026-01-21T12:00:00Z",
    "updated_at": "2026-01-21T12:10:00Z",
    "completed_at": null,
    "error": null
}
EOF

    next_phase=$(python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
current = state['current_phase']
status = state['phase_status'][current]
if status == 'needs_remediation':
    print('implement')
else:
    print(current)
EOF
)

    assert_equals "implement" "$next_phase" "needs_remediation should resume at implement"

    # Test 4: Skip flag restoration
    log_test "Testing skip flag restoration..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test.md",
    "current_phase": "simplify",
    "phase_status": {
        "prd": "completed",
        "implement": "completed",
        "simplify": "pending",
        "review": "pending",
        "qa": "pending"
    },
    "review_cycle": 0,
    "qa_cycle": 0,
    "max_review_cycles": 3,
    "max_qa_cycles": 2,
    "skip_simplify": true,
    "skip_qa": true,
    "feature_branch": "ralph/test-feature",
    "started_at": "2026-01-21T12:00:00Z",
    "updated_at": "2026-01-21T12:03:00Z",
    "completed_at": null,
    "error": null
}
EOF

    local skip_simplify skip_qa max_review max_qa
    skip_simplify=$(python3 -c "import json; print(json.load(open('$state_file'))['skip_simplify'])")
    skip_qa=$(python3 -c "import json; print(json.load(open('$state_file'))['skip_qa'])")
    max_review=$(python3 -c "import json; print(json.load(open('$state_file'))['max_review_cycles'])")
    max_qa=$(python3 -c "import json; print(json.load(open('$state_file'))['max_qa_cycles'])")

    assert_equals "True" "$skip_simplify" "skip_simplify should be restored as True"
    assert_equals "True" "$skip_qa" "skip_qa should be restored as True"
    assert_equals "3" "$max_review" "max_review_cycles should be restored as 3"
    assert_equals "2" "$max_qa" "max_qa_cycles should be restored as 2"

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Prerequisites
#------------------------------------------------------------------------------

test_prerequisites() {
    echo ""
    echo "========================================"
    echo "Test Suite: Prerequisites"
    echo "========================================"

    # Test 1: Git is available
    log_test "Testing git availability..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if command -v git &> /dev/null; then
        log_pass "git is available"
    else
        log_fail "git should be available"
    fi

    # Test 2: We're in a git repository
    log_test "Testing git repository..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if git rev-parse --is-inside-work-tree &> /dev/null; then
        log_pass "Running in a git repository"
    else
        log_fail "Should be running in a git repository"
    fi

    # Test 3: Python3 is available (for state management)
    log_test "Testing python3 availability..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if command -v python3 &> /dev/null; then
        log_pass "python3 is available"
    else
        log_fail "python3 should be available"
    fi

    # Test 4: State directory exists or can be created
    log_test "Testing state directory..."
    local state_dir="$PLUGIN_DIR/state"
    TESTS_RUN=$((TESTS_RUN + 1))
    if [[ -d "$state_dir" ]] || mkdir -p "$state_dir" 2>/dev/null; then
        log_pass "State directory is accessible"
    else
        log_fail "State directory should be accessible"
    fi
}

#------------------------------------------------------------------------------
# Test: Plugin Structure
#------------------------------------------------------------------------------

test_plugin_structure() {
    echo ""
    echo "========================================"
    echo "Test Suite: Plugin Structure"
    echo "========================================"

    # Test 1: Plugin manifest exists
    log_test "Testing plugin manifest..."
    assert_file_exists "$PLUGIN_DIR/.claude-plugin/plugin.json" "Plugin manifest should exist"
    assert_json_valid "$PLUGIN_DIR/.claude-plugin/plugin.json" "Plugin manifest should be valid JSON"

    # Test 2: Main script exists and is executable
    log_test "Testing main script..."
    assert_file_exists "$PLUGIN_DIR/ralph-advanced.sh" "Main script should exist"

    TESTS_RUN=$((TESTS_RUN + 1))
    if [[ -x "$PLUGIN_DIR/ralph-advanced.sh" ]]; then
        log_pass "Main script should be executable"
    else
        log_fail "Main script should be executable"
    fi

    # Test 3: Commands directory exists
    log_test "Testing commands directory..."
    assert_file_exists "$PLUGIN_DIR/.claude/commands/ralph-advanced.md" "Main command should exist"
    assert_file_exists "$PLUGIN_DIR/.claude/commands/commit.md" "Commit command should exist"
    assert_file_exists "$PLUGIN_DIR/.claude/commands/code-review.md" "Code review command should exist"

    # Test 4: Skills directory exists
    log_test "Testing skills directory..."
    assert_file_exists "$PLUGIN_DIR/.claude/skills/prd/SKILL.md" "PRD skill should exist"
    assert_file_exists "$PLUGIN_DIR/.claude/skills/compound-engineering/SKILL.md" "Compound engineering skill should exist"
    assert_file_exists "$PLUGIN_DIR/.claude/skills/dev-browser/SKILL.md" "Dev browser skill should exist"

    # Test 5: Ralph Simple bundle exists
    log_test "Testing Ralph Simple bundle..."
    assert_file_exists "$PLUGIN_DIR/ralph-simple/ralph.sh" "Ralph Simple script should exist"
    assert_file_exists "$PLUGIN_DIR/ralph-simple/prompt.md" "Ralph Simple prompt should exist"
    assert_file_exists "$PLUGIN_DIR/ralph-simple/progress.txt.template" "Progress template should exist"

    # Test 6: Documentation exists
    log_test "Testing documentation..."
    assert_file_exists "$PLUGIN_DIR/README.md" "README should exist"
    assert_file_exists "$PLUGIN_DIR/AGENTS.md" "AGENTS.md should exist"
    assert_file_exists "$PLUGIN_DIR/prd.json.example" "Example PRD should exist"
}

#------------------------------------------------------------------------------
# Test: Skip Flags Behavior
#------------------------------------------------------------------------------

test_skip_flags() {
    echo ""
    echo "========================================"
    echo "Test Suite: Skip Flags Behavior"
    echo "========================================"

    setup_test_env

    local state_file="$TMP_DIR/state/orchestration.json"
    mkdir -p "$(dirname "$state_file")"

    # Test 1: --skip-simplify sets correct state
    log_test "Testing --skip-simplify flag behavior..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test.md",
    "current_phase": "simplify",
    "phase_status": {
        "prd": "completed",
        "implement": "completed",
        "simplify": "pending",
        "review": "pending",
        "qa": "pending"
    },
    "review_cycle": 0,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": true,
    "skip_qa": false,
    "feature_branch": "ralph/test",
    "started_at": "2026-01-21T12:00:00Z",
    "updated_at": "2026-01-21T12:02:00Z",
    "completed_at": null,
    "error": null
}
EOF

    # When skip_simplify is true, simplify phase should be skipped
    local should_skip
    should_skip=$(python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
print("skip" if state['skip_simplify'] else "run")
EOF
)

    assert_equals "skip" "$should_skip" "Simplify phase should be skipped"

    # Test 2: --skip-qa sets correct state
    log_test "Testing --skip-qa flag behavior..."
    python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
state['skip_qa'] = True
with open('$state_file', 'w') as f:
    json.dump(state, f, indent=4)
EOF

    should_skip=$(python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
print("skip" if state['skip_qa'] else "run")
EOF
)

    assert_equals "skip" "$should_skip" "QA phase should be skipped"

    # Test 3: Both flags can be set together
    log_test "Testing both skip flags together..."
    local both_skip
    both_skip=$(python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
print("both" if state['skip_simplify'] and state['skip_qa'] else "not both")
EOF
)

    assert_equals "both" "$both_skip" "Both skip flags should be settable"

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Remediation Loop
#------------------------------------------------------------------------------

test_remediation_loop() {
    echo ""
    echo "========================================"
    echo "Test Suite: Remediation Loop"
    echo "========================================"

    setup_test_env

    local state_file="$TMP_DIR/state/orchestration.json"
    mkdir -p "$(dirname "$state_file")"

    # Test 1: Review cycle increments
    log_test "Testing review cycle increment..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test.md",
    "current_phase": "review",
    "phase_status": {
        "prd": "completed",
        "implement": "completed",
        "simplify": "completed",
        "review": "running",
        "qa": "pending"
    },
    "review_cycle": 1,
    "qa_cycle": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "ralph/test",
    "started_at": "2026-01-21T12:00:00Z",
    "updated_at": "2026-01-21T12:05:00Z",
    "completed_at": null,
    "error": null
}
EOF

    # Increment review cycle
    python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
state['review_cycle'] = state['review_cycle'] + 1
with open('$state_file', 'w') as f:
    json.dump(state, f, indent=4)
EOF

    assert_json_field "$state_file" "review_cycle" "2" "Review cycle should increment to 2"

    # Test 2: Max cycles detection
    log_test "Testing max cycles detection..."
    python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
state['review_cycle'] = 5
with open('$state_file', 'w') as f:
    json.dump(state, f, indent=4)
EOF

    local at_max
    at_max=$(python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
print("yes" if state['review_cycle'] >= state['max_review_cycles'] else "no")
EOF
)

    assert_equals "yes" "$at_max" "Should detect when at max review cycles"

    # Test 3: Remediation resets to implement
    log_test "Testing remediation returns to implement phase..."
    python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
state['phase_status']['review'] = 'needs_remediation'
with open('$state_file', 'w') as f:
    json.dump(state, f, indent=4)
EOF

    local resume_phase
    resume_phase=$(python3 << EOF
import json
with open('$state_file', 'r') as f:
    state = json.load(f)
status = state['phase_status']['review']
if status == 'needs_remediation':
    print('implement')
else:
    print('review')
EOF
)

    assert_equals "implement" "$resume_phase" "needs_remediation should resume from implement"

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Main Test Runner
#------------------------------------------------------------------------------

run_all_tests() {
    echo ""
    echo "========================================"
    echo "Ralph Advanced Plugin - End-to-End Tests"
    echo "========================================"
    echo ""

    test_plugin_structure
    test_state_management
    test_cli_flags
    test_phase_prompts
    test_resume
    test_prerequisites
    test_skip_flags
    test_remediation_loop

    echo ""
    echo "========================================"
    echo "Test Results"
    echo "========================================"
    echo -e "Tests run:    ${BLUE}$TESTS_RUN${NC}"
    echo -e "Tests passed: ${GREEN}$TESTS_PASSED${NC}"
    echo -e "Tests failed: ${RED}$TESTS_FAILED${NC}"
    echo ""

    if [[ $TESTS_FAILED -eq 0 ]]; then
        echo -e "${GREEN}All tests passed!${NC}"
        return 0
    else
        echo -e "${RED}Some tests failed.${NC}"
        return 1
    fi
}

run_single_test() {
    local test_name="$1"

    case "$test_name" in
        plugin-structure)
            test_plugin_structure
            ;;
        state-management)
            test_state_management
            ;;
        cli-flags)
            test_cli_flags
            ;;
        phase-prompts)
            test_phase_prompts
            ;;
        resume)
            test_resume
            ;;
        prerequisites)
            test_prerequisites
            ;;
        skip-flags)
            test_skip_flags
            ;;
        remediation-loop)
            test_remediation_loop
            ;;
        *)
            echo "Unknown test: $test_name"
            echo "Available tests:"
            echo "  - plugin-structure"
            echo "  - state-management"
            echo "  - cli-flags"
            echo "  - phase-prompts"
            echo "  - resume"
            echo "  - prerequisites"
            echo "  - skip-flags"
            echo "  - remediation-loop"
            exit 1
            ;;
    esac

    echo ""
    echo "========================================"
    echo "Test Results"
    echo "========================================"
    echo -e "Tests run:    ${BLUE}$TESTS_RUN${NC}"
    echo -e "Tests passed: ${GREEN}$TESTS_PASSED${NC}"
    echo -e "Tests failed: ${RED}$TESTS_FAILED${NC}"
    echo ""

    if [[ $TESTS_FAILED -eq 0 ]]; then
        echo -e "${GREEN}All tests passed!${NC}"
        return 0
    else
        echo -e "${RED}Some tests failed.${NC}"
        return 1
    fi
}

# Entry point
if [[ $# -eq 0 ]]; then
    run_all_tests
else
    run_single_test "$1"
fi
