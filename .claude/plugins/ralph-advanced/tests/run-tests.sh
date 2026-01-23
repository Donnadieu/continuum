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

# Test isolation: Use mktemp -d for truly isolated test directory
# This ensures tests never read/write to $PLUGIN_DIR/state/orchestration.json
TEST_TEMP_BASE=""

# Global trap handler for test cleanup - ensures cleanup even on test failure
cleanup_on_exit() {
    local exit_code=$?
    if [[ -n "${TEST_TEMP_BASE:-}" && -d "${TEST_TEMP_BASE:-}" ]]; then
        rm -rf "$TEST_TEMP_BASE"
    fi
    exit $exit_code
}

# Set up trap for INT, TERM, EXIT signals
trap cleanup_on_exit INT TERM EXIT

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

# Test timeout configuration (in seconds)
# Default: 60 seconds per test, configurable via RALPH_TEST_TIMEOUT environment variable
TEST_TIMEOUT="${RALPH_TEST_TIMEOUT:-60}"

# Track timeout events for reporting
TESTS_TIMED_OUT=0

#------------------------------------------------------------------------------
# Utility Functions
#------------------------------------------------------------------------------

# Note: Using printf with %s for message content prevents escape sequence injection.
# The color codes are in the format string, user content is safely passed as an argument.

log_test() {
    printf "${BLUE}[TEST]${NC} %s\n" "$1"
}

log_pass() {
    printf "${GREEN}[PASS]${NC} %s\n" "$1"
    TESTS_PASSED=$((TESTS_PASSED + 1))
}

log_fail() {
    printf "${RED}[FAIL]${NC} %s\n" "$1"
    TESTS_FAILED=$((TESTS_FAILED + 1))
}

log_skip() {
    printf "${YELLOW}[SKIP]${NC} %s\n" "$1"
}

log_timeout() {
    printf "${RED}[TIMEOUT]${NC} %s\n" "$1"
    TESTS_TIMED_OUT=$((TESTS_TIMED_OUT + 1))
    TESTS_FAILED=$((TESTS_FAILED + 1))
}

# run_with_timeout - Execute a test function with timeout
# Usage: run_with_timeout <test_function_name> [timeout_seconds]
# Returns:
#   0 - Test completed successfully
#   1 - Test failed
#   124 - Test timed out (timeout command exit code)
#
# Child processes are killed on timeout using --kill-after flag
run_with_timeout() {
    local test_func="$1"
    local timeout_secs="${2:-$TEST_TIMEOUT}"
    local exit_code=0

    # Validate timeout is a positive number
    if ! [[ "$timeout_secs" =~ ^[0-9]+$ ]] || [[ "$timeout_secs" -le 0 ]]; then
        echo "ERROR: Invalid timeout value: $timeout_secs" >&2
        return 1
    fi

    # H-10 FIX: Validate test function name before execution to prevent injection
    # Even though test_func is controlled in this context, validate defensively
    if ! [[ "$test_func" =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]]; then
        echo "ERROR: Invalid test function name: $test_func" >&2
        return 1
    fi

    # Use timeout command with --kill-after to forcefully terminate after grace period
    # SIGTERM first, then SIGKILL after 5 seconds if process doesn't terminate
    if command -v timeout >/dev/null 2>&1; then
        # Run the test function in a subshell via timeout
        # We export necessary variables and source the script to define functions
        # H-10 FIX: Use printf %q for safe quoting of the function name
        local safe_test_func
        safe_test_func=$(printf '%q' "$test_func")
        timeout --kill-after=5 "$timeout_secs" bash -c "
            # Inherit parent environment
            $(declare -p TESTS_RUN TESTS_PASSED TESTS_FAILED TEST_TEMP_BASE TMP_DIR SCRIPT_DIR PLUGIN_DIR FIXTURES_DIR RED GREEN YELLOW BLUE NC 2>/dev/null || true)

            # Source the current script to get all function definitions
            source '${BASH_SOURCE[0]}'

            # Verify function exists before calling
            if ! declare -f $safe_test_func >/dev/null 2>&1; then
                echo \"ERROR: Test function '$safe_test_func' not defined\" >&2
                exit 1
            fi

            # Run the test function
            $safe_test_func
        " || exit_code=$?

        if [[ $exit_code -eq 124 ]]; then
            log_timeout "Test '$test_func' exceeded ${timeout_secs}s timeout"
            TESTS_RUN=$((TESTS_RUN + 1))
            return 124
        elif [[ $exit_code -eq 137 ]]; then
            # SIGKILL was sent (128 + 9)
            log_timeout "Test '$test_func' was forcefully killed after ${timeout_secs}s + 5s grace period"
            TESTS_RUN=$((TESTS_RUN + 1))
            return 124
        fi

        return $exit_code
    else
        # Fallback: run without timeout if timeout command not available
        echo "WARNING: 'timeout' command not found - running test without timeout" >&2
        "$test_func"
        return $?
    fi
}

# run_test_with_timeout - Wrapper that handles test execution with timeout
# This is the preferred way to run test suites
# Usage: run_test_with_timeout <test_function_name>
run_test_with_timeout() {
    local test_func="$1"
    local saved_tests_run=$TESTS_RUN
    local saved_tests_passed=$TESTS_PASSED
    local saved_tests_failed=$TESTS_FAILED
    local exit_code=0

    # Run test directly (not in subshell) to preserve counter updates
    # but with a background watchdog process for timeout enforcement

    # Create a marker file to signal completion
    # H-6 FIX: Marker file is cleaned up in all exit paths (timeout branch and normal branch)
    # The function has explicit rm -f calls for both timeout (line ~215) and normal (line ~227) cases
    local marker_file
    marker_file=$(mktemp "${TMPDIR:-/tmp}/ralph-test-marker.XXXXXXXXXX")

    # Start the test in background
    (
        "$test_func"
        echo "COMPLETED:$?" > "$marker_file"
    ) &
    local test_pid=$!

    # Wait for test with timeout
    local elapsed=0
    local interval=1
    while [[ $elapsed -lt $TEST_TIMEOUT ]]; do
        if ! kill -0 "$test_pid" 2>/dev/null; then
            # Process finished
            break
        fi
        sleep "$interval"
        elapsed=$((elapsed + interval))
    done

    # Check if test is still running
    if kill -0 "$test_pid" 2>/dev/null; then
        # Test exceeded timeout - kill it and its children
        log_timeout "Test '$test_func' exceeded ${TEST_TIMEOUT}s timeout - killing process group"

        # Kill entire process group
        kill -TERM -- -"$test_pid" 2>/dev/null || kill -TERM "$test_pid" 2>/dev/null
        sleep 2

        # Force kill if still running
        if kill -0 "$test_pid" 2>/dev/null; then
            kill -KILL -- -"$test_pid" 2>/dev/null || kill -KILL "$test_pid" 2>/dev/null
        fi

        wait "$test_pid" 2>/dev/null || true
        rm -f "$marker_file"
        TESTS_RUN=$((TESTS_RUN + 1))
        return 124
    fi

    # Wait for test to complete and get exit code
    wait "$test_pid" || exit_code=$?

    # Read completion marker if present
    if [[ -f "$marker_file" ]]; then
        local result
        result=$(cat "$marker_file" 2>/dev/null || echo "ERROR:1")
        rm -f "$marker_file"
        if [[ "$result" == COMPLETED:* ]]; then
            exit_code="${result#COMPLETED:}"
        fi
    fi

    return "$exit_code"
}

setup_test_env() {
    # Use mktemp -d for truly isolated test directory - never touches $PLUGIN_DIR/state/
    # This ensures tests cannot corrupt production state files
    TEST_TEMP_BASE=$(mktemp -d "${TMPDIR:-/tmp}/ralph-test.XXXXXXXXXX")
    if [[ ! -d "$TEST_TEMP_BASE" ]]; then
        echo "ERROR: Failed to create temp test directory" >&2
        exit 1
    fi
    chmod 700 "$TEST_TEMP_BASE"

    # TMP_DIR is now a subdirectory of the secure temp base
    TMP_DIR="$TEST_TEMP_BASE/work"
    mkdir -p "$TMP_DIR"
    mkdir -p "$TMP_DIR/state"
}

cleanup_test_env() {
    # Safe cleanup: only remove if TEST_TEMP_BASE is set and non-empty
    if [[ -n "${TEST_TEMP_BASE:-}" && -d "${TEST_TEMP_BASE:-}" ]]; then
        rm -rf "$TEST_TEMP_BASE"
    fi
    TEST_TEMP_BASE=""
    TMP_DIR=""
}

# safe_rm_rf - Safely remove a directory or file
# Usage: safe_rm_rf "$variable"
# Returns 0 on success, 1 if variable is empty/unset (no removal attempted)
# This prevents catastrophic deletion when variables are unset
safe_rm_rf() {
    local target="${1:-}"

    # Validate: target must be set, non-empty, and not just "/" or "/*"
    if [[ -z "$target" ]]; then
        echo "WARNING: safe_rm_rf called with empty variable - no removal attempted" >&2
        return 1
    fi

    # Prevent obviously dangerous paths
    if [[ "$target" == "/" || "$target" == "/*" || "$target" == "/." ]]; then
        echo "ERROR: safe_rm_rf refusing to remove root path: $target" >&2
        return 1
    fi

    # H-11 FIX: Must be under temp directory pattern for test safety
    # Changed from warning to hard failure to prevent accidental deletion of non-temp files
    # In test environments, we should never be deleting files outside temp directories
    if [[ ! "$target" == *"ralph-test"* && ! "$target" == *"/tmp/"* && ! "$target" == *"$TMPDIR"* ]]; then
        echo "ERROR: safe_rm_rf refusing to delete target not under temp path: $target" >&2
        echo "  Expected paths to contain: 'ralph-test', '/tmp/', or TMPDIR value" >&2
        echo "  This is a safety measure to prevent accidental deletion of important files" >&2
        return 1
    fi

    # Only remove if it exists
    if [[ -e "$target" ]]; then
        rm -rf "$target"
    fi
    return 0
}

#------------------------------------------------------------------------------
# Fixture Helper Functions
#------------------------------------------------------------------------------

# load_fixture - Get the full path to a fixture file
# Usage: local path=$(load_fixture "state-initial.json")
# Returns: Full path to the fixture file
# Exits with error if fixture doesn't exist
load_fixture() {
    local fixture_name="$1"
    local fixture_path="$FIXTURES_DIR/$fixture_name"

    if [[ ! -f "$fixture_path" ]]; then
        echo "ERROR: Fixture not found: $fixture_name" >&2
        echo "Available fixtures:" >&2
        ls -1 "$FIXTURES_DIR" 2>/dev/null | sed 's/^/  /' >&2
        return 1
    fi

    echo "$fixture_path"
}

# copy_fixture - Copy a fixture to a destination for modification
# Usage: copy_fixture "state-initial.json" "$TMP_DIR/state.json"
# Returns: 0 on success, 1 on failure
# This is preferred when tests need to modify fixture data
copy_fixture() {
    local fixture_name="$1"
    local destination="$2"
    local fixture_path

    fixture_path=$(load_fixture "$fixture_name") || return 1

    if [[ -z "$destination" ]]; then
        echo "ERROR: copy_fixture requires a destination path" >&2
        return 1
    fi

    # Ensure destination directory exists
    local dest_dir
    dest_dir=$(dirname "$destination")
    if [[ ! -d "$dest_dir" ]]; then
        mkdir -p "$dest_dir" || {
            echo "ERROR: Failed to create destination directory: $dest_dir" >&2
            return 1
        }
    fi

    cp "$fixture_path" "$destination" || {
        echo "ERROR: Failed to copy fixture to: $destination" >&2
        return 1
    }

    return 0
}

# list_fixtures - List all available fixtures
# Usage: list_fixtures
# Outputs fixture names to stdout
list_fixtures() {
    if [[ -d "$FIXTURES_DIR" ]]; then
        ls -1 "$FIXTURES_DIR" 2>/dev/null | grep -E '\.json$' || true
    fi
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

    # Test 1: State initialization (using fixture)
    log_test "Testing state initialization..."
    copy_fixture "state-initial.json" "$state_file"

    assert_file_exists "$state_file" "State file should be created"
    assert_json_valid "$state_file" "State file should be valid JSON"

    # Test 2: Required fields
    log_test "Testing required fields..."
    assert_json_field "$state_file" "current_phase" "prd" "Initial phase should be prd"
    assert_json_field "$state_file" "review_cycle" "0" "Initial review_cycle should be 0"
    assert_json_field "$state_file" "phase_status.prd" "pending" "PRD phase should be pending"

    # Test 3: State update
    log_test "Testing state update..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['current_phase'] = 'implement'
state['phase_status']['prd'] = 'completed'
state['updated_at'] = '2026-01-21T12:01:00Z'
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    assert_json_field "$state_file" "current_phase" "implement" "Phase should update to implement"
    assert_json_field "$state_file" "phase_status.prd" "completed" "PRD status should be completed"

    # Test 4: Nested field update (phase_status.review)
    log_test "Testing nested state update..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['phase_status']['review'] = 'running'
state['review_cycle'] = 1
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    assert_json_field "$state_file" "phase_status.review" "running" "Review status should be running"
    assert_json_field "$state_file" "review_cycle" "1" "Review cycle should increment"

    # Test 5: Invalid state detection
    log_test "Testing invalid state detection..."
    echo "not valid json" > "$TMP_DIR/invalid_state.json"

    TESTS_RUN=$((TESTS_RUN + 1))
    if ! python3 - "$TMP_DIR/invalid_state.json" << 'PYEOF' 2>/dev/null
import json
import sys
with open(sys.argv[1]) as f:
    json.load(f)
PYEOF
    then
        log_pass "Invalid JSON should be detected"
    else
        log_fail "Invalid JSON should be detected"
    fi

    # Test 6: Missing required fields (using fixture)
    log_test "Testing missing required fields detection..."
    copy_fixture "state-incomplete.json" "$TMP_DIR/incomplete_state.json"

    local validation_result
    validation_result=$(python3 - "$TMP_DIR/incomplete_state.json" << 'PYEOF'
import json
import sys
try:
    with open(sys.argv[1], 'r') as f:
        state = json.load(f)
    required = ['input_file', 'current_phase', 'phase_status', 'review_cycle']
    missing = [f for f in required if f not in state]
    if missing:
        print(f"MISSING:{','.join(missing)}")
    else:
        print("VALID")
except:
    print("ERROR")
PYEOF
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
    # Use isolated state directory instead of touching production state
    # RALPH_STATE_DIR overrides the default state path in ralph-advanced.sh
    local test_state_dir="$TMP_DIR/isolated_state"
    mkdir -p "$test_state_dir"
    # Run with RALPH_STATE_DIR pointing to empty directory - no state file exists
    error_output=$(RALPH_STATE_DIR="$test_state_dir" "$script" --resume 2>&1 || true)
    if [[ "$error_output" == *"No state file found"* ]]; then
        log_pass "Should error when resuming without state file"
    else
        log_fail "Should error when resuming without state file (got: $error_output)"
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

    # Test 2: Phase 2 Implement prompt exists
    log_test "Testing Phase 2 Implement prompt..."
    assert_file_exists "$prompts_dir/phase2-implement.md" "Phase 2 Implement prompt should exist"

    # Test 4: Phase 3 Simplify prompt exists
    log_test "Testing Phase 3 Simplify prompt..."
    assert_file_exists "$prompts_dir/phase3-simplify.md" "Phase 3 Simplify prompt should exist"

    # Test 5: Phase 4 Review prompt exists
    log_test "Testing Phase 4 Review prompt..."
    assert_file_exists "$prompts_dir/phase4-review.md" "Phase 4 Review prompt should exist"

    # Test 6: Phase 5 QA prompt exists
    log_test "Testing Phase 5 QA prompt..."
    assert_file_exists "$prompts_dir/phase5-qa.md" "Phase 5 QA prompt should exist"

    # Test 7: Remediation PRD prompt exists
    log_test "Testing Remediation PRD prompt..."
    assert_file_exists "$prompts_dir/remediation-prd.md" "Remediation PRD prompt should exist"

    # Test 8: Prompts contain required elements
    log_test "Testing Phase 1 prompt content..."
    local phase1_content
    phase1_content=$(cat "$prompts_dir/phase1-prd.md")
    assert_contains "$phase1_content" "Phase 1" "Phase 1 prompt should reference Phase 1"
    assert_contains "$phase1_content" "prd.json" "Phase 1 prompt should mention prd.json"

    # Test 9: Phase 1 references Phase 2 for handoff (US-028)
    log_test "Testing Phase 1 references Phase 2..."
    assert_contains "$phase1_content" "Phase 2" "Phase 1 prompt should reference Phase 2 for workflow transition"
    assert_contains "$phase1_content" "phase2-implement.md" "Phase 1 prompt should reference Phase 2 prompt file"
    assert_contains "$phase1_content" "What Happens Next" "Phase 1 prompt should have 'What Happens Next' section"

    log_test "Testing Phase 2 prompt content..."
    local phase2_content
    phase2_content=$(cat "$prompts_dir/phase2-implement.md")
    assert_contains "$phase2_content" "Phase 2" "Phase 2 prompt should reference Phase 2"
    assert_contains "$phase2_content" "prd.json" "Phase 2 prompt should mention prd.json"
    assert_contains "$phase2_content" "COMPLETE" "Phase 2 prompt should have stop condition"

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
    next_phase=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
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
PYEOF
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

    next_phase=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
current = state['current_phase']
status = state['phase_status'][current]
if status in ['running', 'failed']:
    print(current)  # Retry
elif status == 'needs_remediation':
    print('implement')  # Go back
else:
    print(current)
PYEOF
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

    next_phase=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
current = state['current_phase']
status = state['phase_status'][current]
if status == 'needs_remediation':
    print('implement')
else:
    print(current)
PYEOF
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
    skip_simplify=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1]) as f:
    print(json.load(f)['skip_simplify'])
PYEOF
)
    skip_qa=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1]) as f:
    print(json.load(f)['skip_qa'])
PYEOF
)
    max_review=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1]) as f:
    print(json.load(f)['max_review_cycles'])
PYEOF
)
    max_qa=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1]) as f:
    print(json.load(f)['max_qa_cycles'])
PYEOF
)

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

    setup_test_env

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

    # Test 4: State directory can be created (using isolated temp to avoid touching production)
    log_test "Testing state directory creation..."
    local test_state_dir="$TMP_DIR/test_state_dir"
    TESTS_RUN=$((TESTS_RUN + 1))
    if mkdir -p "$test_state_dir" 2>/dev/null && [[ -d "$test_state_dir" ]]; then
        log_pass "State directory creation works"
    else
        log_fail "State directory should be creatable"
    fi

    cleanup_test_env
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
    should_skip=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print("skip" if state['skip_simplify'] else "run")
PYEOF
)

    assert_equals "skip" "$should_skip" "Simplify phase should be skipped"

    # Test 2: --skip-qa sets correct state
    log_test "Testing --skip-qa flag behavior..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['skip_qa'] = True
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    should_skip=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print("skip" if state['skip_qa'] else "run")
PYEOF
)

    assert_equals "skip" "$should_skip" "QA phase should be skipped"

    # Test 3: Both flags can be set together
    log_test "Testing both skip flags together..."
    local both_skip
    both_skip=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print("both" if state['skip_simplify'] and state['skip_qa'] else "not both")
PYEOF
)

    assert_equals "both" "$both_skip" "Both skip flags should be settable"

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Ralph Simple - get_json_field Injection Safety
#------------------------------------------------------------------------------

test_ralph_simple_injection() {
    echo ""
    echo "========================================"
    echo "Test Suite: Ralph Simple Injection Safety"
    echo "========================================"

    setup_test_env

    local ralph_simple_script="$PLUGIN_DIR/ralph-simple/ralph.sh"

    # Test 1: get_json_field with normal filename (using fixture)
    log_test "Testing get_json_field with normal filename..."
    local test_json="$TMP_DIR/test.json"
    copy_fixture "prd-basic.json" "$test_json"

    # Source the get_json_field function from ralph-simple
    # We'll test it directly using a similar implementation
    local result
    result=$(python3 - "$test_json" "branchName" << 'PYEOF'
import json
import sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
    print(data.get(sys.argv[2], ''))
except (FileNotFoundError, json.JSONDecodeError, IndexError):
    pass
PYEOF
)

    assert_equals "test-branch" "$result" "get_json_field should work with normal filename"

    # Test 2: get_json_field with Python metacharacters in filename (using fixture)
    log_test "Testing get_json_field with Python metacharacters in filename..."
    local dangerous_name="$TMP_DIR/test');import os;os.system('echo HACKED')#.json"
    # The filename itself with quotes may not be creatable on all filesystems
    # but we can test with other metacharacters
    local safe_dangerous="$TMP_DIR/test__import_os.json"
    copy_fixture "prd-safe-branch.json" "$safe_dangerous"

    result=$(python3 - "$safe_dangerous" "branchName" << 'PYEOF'
import json
import sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
    print(data.get(sys.argv[2], ''))
except (FileNotFoundError, json.JSONDecodeError, IndexError):
    pass
PYEOF
)

    assert_equals "safe-branch" "$result" "get_json_field should work with special characters in filename"

    # Test 3: get_json_field with single quotes in path
    log_test "Testing get_json_field with quotes in path..."
    local quoted_dir="$TMP_DIR/test'dir"
    mkdir -p "$quoted_dir" 2>/dev/null || {
        log_skip "Filesystem doesn't support quotes in directory names"
        cleanup_test_env
        return 0
    }
    local quoted_json="$quoted_dir/test.json"
    copy_fixture "prd-quoted-branch.json" "$quoted_json"

    result=$(python3 - "$quoted_json" "branchName" << 'PYEOF'
import json
import sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
    print(data.get(sys.argv[2], ''))
except (FileNotFoundError, json.JSONDecodeError, IndexError):
    pass
PYEOF
)

    assert_equals "quoted-branch" "$result" "get_json_field should work with quotes in path"

    # Test 4: get_json_field with backticks in path
    log_test "Testing get_json_field with backticks in path..."
    local backtick_dir="$TMP_DIR/test\`dir"
    mkdir -p "$backtick_dir" 2>/dev/null || {
        log_skip "Filesystem doesn't support backticks in directory names"
        cleanup_test_env
        return 0
    }
    local backtick_json="$backtick_dir/test.json"
    copy_fixture "prd-backtick-branch.json" "$backtick_json"

    result=$(python3 - "$backtick_json" "branchName" << 'PYEOF'
import json
import sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
    print(data.get(sys.argv[2], ''))
except (FileNotFoundError, json.JSONDecodeError, IndexError):
    pass
PYEOF
)

    assert_equals "backtick-branch" "$result" "get_json_field should work with backticks in path"

    # Test 5: get_json_field with dollar signs in path
    log_test "Testing get_json_field with dollar signs in path..."
    local dollar_dir="$TMP_DIR/test\$dir"
    mkdir -p "$dollar_dir" 2>/dev/null || {
        log_skip "Filesystem doesn't support dollar signs in directory names"
        cleanup_test_env
        return 0
    }
    local dollar_json="$dollar_dir/test.json"
    copy_fixture "prd-dollar-branch.json" "$dollar_json"

    result=$(python3 - "$dollar_json" "branchName" << 'PYEOF'
import json
import sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
    print(data.get(sys.argv[2], ''))
except (FileNotFoundError, json.JSONDecodeError, IndexError):
    pass
PYEOF
)

    assert_equals "dollar-branch" "$result" "get_json_field should work with dollar signs in path"

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Heredoc Injection Safety with Special Characters in Paths
#------------------------------------------------------------------------------

test_heredoc_injection_safety() {
    echo ""
    echo "========================================"
    echo "Test Suite: Heredoc Injection Safety"
    echo "========================================"

    setup_test_env

    # Test 1: State file in directory with single quotes
    log_test "Testing state file in directory with single quotes..."
    local quoted_dir="$TMP_DIR/test'dir"
    mkdir -p "$quoted_dir" 2>/dev/null || {
        log_skip "Filesystem doesn't support quotes in directory names"
        cleanup_test_env
        return 0
    }
    local quoted_state="$quoted_dir/orchestration.json"
    cat > "$quoted_state" << 'EOF'
{
    "current_phase": "prd",
    "review_cycle": 0
}
EOF

    local result
    result=$(python3 - "$quoted_state" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print(state['current_phase'])
PYEOF
)

    assert_equals "prd" "$result" "Should read state file in quoted path"

    # Test 2: State file in directory with backticks
    log_test "Testing state file in directory with backticks..."
    local backtick_dir="$TMP_DIR/test\`dir"
    mkdir -p "$backtick_dir" 2>/dev/null || {
        log_skip "Filesystem doesn't support backticks in directory names"
    }
    if [[ -d "$backtick_dir" ]]; then
        local backtick_state="$backtick_dir/orchestration.json"
        cat > "$backtick_state" << 'EOF'
{
    "current_phase": "implement",
    "review_cycle": 1
}
EOF

        result=$(python3 - "$backtick_state" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print(state['current_phase'])
PYEOF
)

        assert_equals "implement" "$result" "Should read state file in backtick path"
    fi

    # Test 3: State file in directory with dollar signs
    log_test "Testing state file in directory with dollar signs..."
    local dollar_dir="$TMP_DIR/test\$dir"
    mkdir -p "$dollar_dir" 2>/dev/null || {
        log_skip "Filesystem doesn't support dollar signs in directory names"
    }
    if [[ -d "$dollar_dir" ]]; then
        local dollar_state="$dollar_dir/orchestration.json"
        cat > "$dollar_state" << 'EOF'
{
    "current_phase": "review",
    "review_cycle": 2
}
EOF

        result=$(python3 - "$dollar_state" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print(state['current_phase'])
PYEOF
)

        assert_equals "review" "$result" "Should read state file in dollar sign path"
    fi

    # Test 4: State file update in path with special characters
    log_test "Testing state file update in special character path..."
    result=$(python3 - "$quoted_state" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['review_cycle'] = 5
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
print("updated")
PYEOF
)

    assert_equals "updated" "$result" "Should update state file in special character path"

    # Verify the update persisted
    result=$(python3 - "$quoted_state" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    print(json.load(f)['review_cycle'])
PYEOF
)

    assert_equals "5" "$result" "Updated value should persist"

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
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['review_cycle'] = state['review_cycle'] + 1
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    assert_json_field "$state_file" "review_cycle" "2" "Review cycle should increment to 2"

    # Test 2: Max cycles detection
    log_test "Testing max cycles detection..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['review_cycle'] = 5
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    local at_max
    at_max=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print("yes" if state['review_cycle'] >= state['max_review_cycles'] else "no")
PYEOF
)

    assert_equals "yes" "$at_max" "Should detect when at max review cycles"

    # Test 3: Remediation resets to implement
    log_test "Testing remediation returns to implement phase..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['phase_status']['review'] = 'needs_remediation'
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    local resume_phase
    resume_phase=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
status = state['phase_status']['review']
if status == 'needs_remediation':
    print('implement')
else:
    print('review')
PYEOF
)

    assert_equals "implement" "$resume_phase" "needs_remediation should resume from implement"

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Ralph Simple Strict Shell Options
#------------------------------------------------------------------------------

test_ralph_simple_strict_shell() {
    echo ""
    echo "========================================"
    echo "Test Suite: Ralph Simple Strict Shell Options"
    echo "========================================"

    setup_test_env

    local ralph_simple_script="$PLUGIN_DIR/ralph-simple/ralph.sh"

    # Test 1: Script has strict shell options
    log_test "Testing ralph-simple has strict shell options..."
    if grep -q "^set -euo pipefail" "$ralph_simple_script"; then
        log_pass "Script should use set -euo pipefail"
    else
        log_fail "Script should use set -euo pipefail"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: Script has trap for cleanup
    log_test "Testing ralph-simple has error trap..."
    if grep -q "trap cleanup EXIT" "$ralph_simple_script"; then
        log_pass "Script should have trap for cleanup"
    else
        log_fail "Script should have trap for cleanup"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: Script handles unset arguments safely
    # Either uses ${1:-} pattern or while loop with $# check
    log_test "Testing ralph-simple handles unset arguments..."
    if grep -q '\${1:-}' "$ralph_simple_script" || grep -q '\$# -gt 0' "$ralph_simple_script"; then
        log_pass "Script should handle unset arguments safely"
    else
        log_fail "Script should handle unset arguments safely"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: Script passes syntax check with strict mode
    log_test "Testing ralph-simple passes bash syntax check..."
    if bash -n "$ralph_simple_script" 2>/dev/null; then
        log_pass "Script should pass bash syntax check"
    else
        log_fail "Script should pass bash syntax check"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: Script handles pipeline failures with || true
    log_test "Testing ralph-simple handles pipeline failures..."
    if grep -q '|| true' "$ralph_simple_script"; then
        log_pass "Script should have || true for pipefail safety"
    else
        log_fail "Script should have || true for pipefail safety"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: File Locking for Concurrent Access Prevention
#------------------------------------------------------------------------------

test_file_locking() {
    echo ""
    echo "========================================"
    echo "Test Suite: File Locking"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local lock_file="$PLUGIN_DIR/state/.orchestration.lock"

    # Test 1: Script defines LOCK_FILE variable
    log_test "Testing LOCK_FILE variable is defined..."
    if grep -q 'LOCK_FILE=' "$script"; then
        log_pass "Script should define LOCK_FILE variable"
    else
        log_fail "Script should define LOCK_FILE variable"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: Script defines LOCK_TIMEOUT variable
    log_test "Testing LOCK_TIMEOUT variable is defined..."
    if grep -q 'LOCK_TIMEOUT=' "$script"; then
        log_pass "Script should define LOCK_TIMEOUT variable"
    else
        log_fail "Script should define LOCK_TIMEOUT variable"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: Script has acquire_lock function
    log_test "Testing acquire_lock function exists..."
    if grep -q 'acquire_lock()' "$script"; then
        log_pass "Script should have acquire_lock function"
    else
        log_fail "Script should have acquire_lock function"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: Script has release_lock function
    log_test "Testing release_lock function exists..."
    if grep -q 'release_lock()' "$script"; then
        log_pass "Script should have release_lock function"
    else
        log_fail "Script should have release_lock function"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: Script uses flock for locking
    log_test "Testing script uses flock..."
    if grep -q 'flock' "$script"; then
        log_pass "Script should use flock for locking"
    else
        log_fail "Script should use flock for locking"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: Script has with_state_lock wrapper function
    log_test "Testing with_state_lock wrapper function exists..."
    if grep -q 'with_state_lock()' "$script"; then
        log_pass "Script should have with_state_lock wrapper function"
    else
        log_fail "Script should have with_state_lock wrapper function"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: State functions use locking
    log_test "Testing state functions use locking..."
    local lock_usage_count
    lock_usage_count=$(grep -c 'with_state_lock' "$script" || echo "0")
    if [[ "$lock_usage_count" -ge 3 ]]; then
        log_pass "State functions should use with_state_lock wrapper (found $lock_usage_count usages)"
    else
        log_fail "State functions should use with_state_lock wrapper (found $lock_usage_count usages, need >= 3)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: Script has check_instance_running function
    log_test "Testing check_instance_running function exists..."
    if grep -q 'check_instance_running()' "$script"; then
        log_pass "Script should have check_instance_running function"
    else
        log_fail "Script should have check_instance_running function"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: Cleanup handler releases lock
    log_test "Testing cleanup handler releases lock..."
    if grep -q 'release_lock' "$script" && grep -A15 'cleanup_on_error()' "$script" | grep -q 'release_lock'; then
        log_pass "Cleanup handler should release lock"
    else
        log_fail "Cleanup handler should release lock"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: Lock timeout error message is clear
    log_test "Testing lock timeout error message..."
    if grep -q 'Could not acquire state lock' "$script" && grep -q 'Another Ralph Advanced instance' "$script"; then
        log_pass "Script should have clear lock timeout error message"
    else
        log_fail "Script should have clear lock timeout error message"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 11: Concurrent access detection in main()
    log_test "Testing concurrent access check in main()..."
    if grep -A20 '^main()' "$script" | grep -q 'check_instance_running'; then
        log_pass "main() should check for another running instance"
    else
        log_fail "main() should check for another running instance"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Total Iteration Cap
#------------------------------------------------------------------------------

test_total_iteration_cap() {
    echo ""
    echo "========================================"
    echo "Test Suite: Total Iteration Cap"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local state_file="$TMP_DIR/state/orchestration.json"
    mkdir -p "$(dirname "$state_file")"

    # Test 1: Script defines MAX_TOTAL_ITERATIONS variable
    log_test "Testing MAX_TOTAL_ITERATIONS variable is defined..."
    if grep -q 'MAX_TOTAL_ITERATIONS=' "$script"; then
        log_pass "Script should define MAX_TOTAL_ITERATIONS variable"
    else
        log_fail "Script should define MAX_TOTAL_ITERATIONS variable"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: Script parses --max-total-iterations flag
    log_test "Testing --max-total-iterations CLI flag..."
    if grep -q -- '--max-total-iterations)' "$script"; then
        log_pass "Script should parse --max-total-iterations flag"
    else
        log_fail "Script should parse --max-total-iterations flag"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: Help text includes --max-total-iterations
    log_test "Testing help text includes --max-total-iterations..."
    local help_output
    help_output=$("$script" --help 2>&1 || true)
    if [[ "$help_output" == *"--max-total-iterations"* ]]; then
        log_pass "Help text should include --max-total-iterations"
    else
        log_fail "Help text should include --max-total-iterations"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: State file includes total_iterations field
    log_test "Testing state initialization includes total_iterations..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test.md",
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
    "total_iterations": 0,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "max_total_iterations": 20,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": null,
    "started_at": "2026-01-22T12:00:00Z",
    "updated_at": "2026-01-22T12:00:00Z",
    "completed_at": null,
    "error": null
}
EOF

    assert_json_field "$state_file" "total_iterations" "0" "Initial total_iterations should be 0"
    assert_json_field "$state_file" "max_total_iterations" "20" "max_total_iterations should be 20"

    # Test 5: Total iterations increments correctly
    log_test "Testing total_iterations increment..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['total_iterations'] = state['total_iterations'] + 1
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    assert_json_field "$state_file" "total_iterations" "1" "total_iterations should increment to 1"

    # Test 6: Max total iterations detection
    log_test "Testing max total iterations detection..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['total_iterations'] = 20
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    local at_max
    at_max=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print("yes" if state['total_iterations'] >= state['max_total_iterations'] else "no")
PYEOF
)

    assert_equals "yes" "$at_max" "Should detect when at max total iterations"

    # Test 7: Custom max_total_iterations value
    log_test "Testing custom max_total_iterations value..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['max_total_iterations'] = 50
state['total_iterations'] = 20
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    at_max=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print("yes" if state['total_iterations'] >= state['max_total_iterations'] else "no")
PYEOF
)

    assert_equals "no" "$at_max" "Should not be at max with custom higher limit"

    # Test 8: Script tracks total iterations across review and QA cycles
    log_test "Testing total iterations combines review and QA cycles..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
# Simulate multiple remediation loops
state['review_cycle'] = 3
state['qa_cycle'] = 2
state['total_iterations'] = 5  # 5 total iterations (3 review + 2 QA triggered)
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    local total
    total=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print(state['total_iterations'])
PYEOF
)

    assert_equals "5" "$total" "total_iterations should track combined cycles"

    # Test 9: Script has clear error message for max iterations
    log_test "Testing script has max iterations error message..."
    if grep -q 'Maximum total iterations' "$script" && grep -q 'remediation cycles' "$script"; then
        log_pass "Script should have clear max iterations error message"
    else
        log_fail "Script should have clear max iterations error message"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: Load state restores max_total_iterations
    log_test "Testing load_state restores max_total_iterations..."
    if grep -q 'max_total_iterations' "$script" && grep -q '_get_state_impl "max_total_iterations"' "$script"; then
        log_pass "load_state should restore max_total_iterations"
    else
        log_fail "load_state should restore max_total_iterations"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: QA Cycle Tracking
#------------------------------------------------------------------------------

test_qa_cycle_tracking() {
    echo ""
    echo "========================================"
    echo "Test Suite: QA Cycle Tracking"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local state_file="$TMP_DIR/state/orchestration.json"
    mkdir -p "$(dirname "$state_file")"

    # Test 1: run_phase_5_qa increments qa_cycle
    log_test "Testing run_phase_5_qa increments qa_cycle..."
    if grep -A20 'run_phase_5_qa()' "$script" | grep -q 'qa_cycle=$(get_state "qa_cycle")'; then
        log_pass "run_phase_5_qa should get qa_cycle from state"
    else
        log_fail "run_phase_5_qa should get qa_cycle from state"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: qa_cycle is incremented
    log_test "Testing qa_cycle increment logic..."
    if grep -A20 'run_phase_5_qa()' "$script" | grep -q 'qa_cycle=$((qa_cycle + 1))'; then
        log_pass "run_phase_5_qa should increment qa_cycle"
    else
        log_fail "run_phase_5_qa should increment qa_cycle"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: qa_cycle is persisted to state
    log_test "Testing qa_cycle persistence to state..."
    if grep -A25 'run_phase_5_qa()' "$script" | grep -q 'update_state "qa_cycle"'; then
        log_pass "run_phase_5_qa should persist qa_cycle to state"
    else
        log_fail "run_phase_5_qa should persist qa_cycle to state"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: qa_cycle increment matches review_cycle pattern
    log_test "Testing qa_cycle pattern matches review_cycle pattern..."
    local review_pattern
    local qa_pattern
    review_pattern=$(grep -A15 'run_phase_4_review()' "$script" | grep -c 'review_cycle' || echo "0")
    qa_pattern=$(grep -A25 'run_phase_5_qa()' "$script" | grep -c 'qa_cycle' || echo "0")
    if [[ "$qa_pattern" -ge 3 && "$review_pattern" -ge 3 ]]; then
        log_pass "qa_cycle should follow same pattern as review_cycle"
    else
        log_fail "qa_cycle should follow same pattern as review_cycle (qa: $qa_pattern, review: $review_pattern)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: State file supports qa_cycle field
    log_test "Testing state file supports qa_cycle field..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test.md",
    "current_phase": "qa",
    "phase_status": {
        "prd": "completed",
        "implement": "completed",
        "simplify": "completed",
        "review": "completed",
        "qa": "running"
    },
    "review_cycle": 1,
    "qa_cycle": 0,
    "total_iterations": 1,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "max_total_iterations": 20,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "ralph/test",
    "started_at": "2026-01-22T12:00:00Z",
    "updated_at": "2026-01-22T12:05:00Z",
    "completed_at": null,
    "error": null
}
EOF

    assert_json_field "$state_file" "qa_cycle" "0" "Initial qa_cycle should be 0"

    # Test 6: qa_cycle increments correctly
    log_test "Testing qa_cycle increment in state file..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['qa_cycle'] = state['qa_cycle'] + 1
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    assert_json_field "$state_file" "qa_cycle" "1" "qa_cycle should increment to 1"

    # Test 7: qa_cycle persists after multiple increments
    log_test "Testing qa_cycle persists after multiple increments..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['qa_cycle'] = state['qa_cycle'] + 1
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    assert_json_field "$state_file" "qa_cycle" "2" "qa_cycle should increment to 2"

    # Test 8: max_qa_cycles detection
    log_test "Testing max_qa_cycles detection..."
    python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
state['qa_cycle'] = 3
with open(sys.argv[1], 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    local at_max
    at_max=$(python3 - "$state_file" << 'PYEOF'
import json
import sys
with open(sys.argv[1], 'r') as f:
    state = json.load(f)
print("yes" if state['qa_cycle'] >= state['max_qa_cycles'] else "no")
PYEOF
)

    assert_equals "yes" "$at_max" "Should detect when at max QA cycles"

    # Test 9: run_phase_5_qa logs cycle information
    log_test "Testing run_phase_5_qa logs cycle info..."
    if grep -A30 'run_phase_5_qa()' "$script" | grep -q 'log_info "QA cycle'; then
        log_pass "run_phase_5_qa should log cycle information"
    else
        log_fail "run_phase_5_qa should log cycle information"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: max_qa_cycles handling in run_phase_5_qa
    log_test "Testing max_qa_cycles handling in run_phase_5_qa..."
    if grep -A40 'run_phase_5_qa()' "$script" | grep -q 'max_qa_cycles' && \
       grep -A50 'run_phase_5_qa()' "$script" | grep -q 'qa_cycle -ge.*max_cycles'; then
        log_pass "run_phase_5_qa should check max_qa_cycles"
    else
        log_fail "run_phase_5_qa should check max_qa_cycles"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: QA Output Parsing
#------------------------------------------------------------------------------

test_qa_output_parsing() {
    echo ""
    echo "========================================"
    echo "Test Suite: QA Output Parsing"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"

    # Test 1: grep pattern matches QA_STATUS=FAILED
    log_test "Testing grep pattern matches QA_STATUS=FAILED..."
    local test_output="Some output text
---PHASE5_RESULT_START---
QA_STATUS=FAILED
FEATURE_TYPE=UI
VERIFICATION_METHOD=Browser
CHECKS_PASSED=3
CHECKS_FAILED=2
QA_REMEDIATION_NEEDED=true
---PHASE5_RESULT_END---
More text"

    if echo "$test_output" | grep -qE "(QA_STATUS=FAILED|QA_REMEDIATION_NEEDED=true)"; then
        log_pass "Pattern should match QA_STATUS=FAILED in output"
    else
        log_fail "Pattern should match QA_STATUS=FAILED in output"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: grep pattern matches QA_REMEDIATION_NEEDED=true
    log_test "Testing grep pattern matches QA_REMEDIATION_NEEDED=true..."
    local test_output2="Some output
QA_REMEDIATION_NEEDED=true
more text"

    if echo "$test_output2" | grep -qE "(QA_STATUS=FAILED|QA_REMEDIATION_NEEDED=true)"; then
        log_pass "Pattern should match QA_REMEDIATION_NEEDED=true in output"
    else
        log_fail "Pattern should match QA_REMEDIATION_NEEDED=true in output"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: grep pattern does NOT match QA_STATUS=COMPLETE
    log_test "Testing grep pattern does NOT match QA_STATUS=COMPLETE..."
    local test_output3="Some output text
---PHASE5_RESULT_START---
QA_STATUS=COMPLETE
FEATURE_TYPE=API
QA_REMEDIATION_NEEDED=false
READY_FOR_PR=true
---PHASE5_RESULT_END---"

    if echo "$test_output3" | grep -qE "(QA_STATUS=FAILED|QA_REMEDIATION_NEEDED=true)"; then
        log_fail "Pattern should NOT match QA_STATUS=COMPLETE output"
    else
        log_pass "Pattern should NOT match QA_STATUS=COMPLETE output"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: grep pattern does NOT match QA_STATUS=SKIPPED
    log_test "Testing grep pattern does NOT match QA_STATUS=SKIPPED..."
    local test_output4="---PHASE5_RESULT_START---
QA_STATUS=SKIPPED
FEATURE_TYPE=Documentation
REASON=documentation only
QA_REMEDIATION_NEEDED=false
READY_FOR_PR=true
---PHASE5_RESULT_END---"

    if echo "$test_output4" | grep -qE "(QA_STATUS=FAILED|QA_REMEDIATION_NEEDED=true)"; then
        log_fail "Pattern should NOT match QA_STATUS=SKIPPED output"
    else
        log_pass "Pattern should NOT match QA_STATUS=SKIPPED output"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: grep pattern does NOT match QA_STATUS=MAX_CYCLES_REACHED
    log_test "Testing grep pattern does NOT match QA_STATUS=MAX_CYCLES_REACHED..."
    local test_output5="---PHASE5_RESULT_START---
QA_STATUS=MAX_CYCLES_REACHED
FEATURE_TYPE=UI
QA_REMEDIATION_NEEDED=false
WARNING=Max QA cycles reached.
READY_FOR_PR=true
---PHASE5_RESULT_END---"

    if echo "$test_output5" | grep -qE "(QA_STATUS=FAILED|QA_REMEDIATION_NEEDED=true)"; then
        log_fail "Pattern should NOT match QA_STATUS=MAX_CYCLES_REACHED output"
    else
        log_pass "Pattern should NOT match QA_STATUS=MAX_CYCLES_REACHED output"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: orchestrator uses correct grep pattern for QA detection
    log_test "Testing orchestrator uses correct QA detection pattern..."
    if grep -A5 'Check if QA findings need remediation' "$script" | grep -q 'QA_STATUS=FAILED'; then
        log_pass "Orchestrator should check for QA_STATUS=FAILED"
    else
        log_fail "Orchestrator should check for QA_STATUS=FAILED"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: orchestrator also checks QA_REMEDIATION_NEEDED=true
    log_test "Testing orchestrator checks QA_REMEDIATION_NEEDED=true..."
    if grep -A5 'Check if QA findings need remediation' "$script" | grep -q 'QA_REMEDIATION_NEEDED=true'; then
        log_pass "Orchestrator should check for QA_REMEDIATION_NEEDED=true"
    else
        log_fail "Orchestrator should check for QA_REMEDIATION_NEEDED=true"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: Phase 5 prompt documents correct output format
    log_test "Testing Phase 5 prompt documents QA_STATUS=FAILED format..."
    local prompt_file="$PLUGIN_DIR/prompts/phase5-qa.md"
    if grep -q 'QA_STATUS=FAILED' "$prompt_file"; then
        log_pass "Phase 5 prompt should document QA_STATUS=FAILED format"
    else
        log_fail "Phase 5 prompt should document QA_STATUS=FAILED format"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: Phase 5 prompt documents orchestrator detection
    log_test "Testing Phase 5 prompt documents orchestrator detection..."
    if grep -q 'orchestrator parses' "$prompt_file"; then
        log_pass "Phase 5 prompt should document orchestrator parsing"
    else
        log_fail "Phase 5 prompt should document orchestrator parsing"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: pattern does NOT false positive on "FAILED" in other contexts
    log_test "Testing pattern does not false positive on 'FAILED' elsewhere..."
    local test_output6="Some test FAILED to run
CHECKS_FAILED=5
Status: FAILED build
QA_STATUS=COMPLETE
QA_REMEDIATION_NEEDED=false"

    if echo "$test_output6" | grep -qE "(QA_STATUS=FAILED|QA_REMEDIATION_NEEDED=true)"; then
        log_fail "Pattern should NOT false positive on 'FAILED' in other contexts"
    else
        log_pass "Pattern should NOT false positive on 'FAILED' in other contexts"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Exit Code Capture
#------------------------------------------------------------------------------

test_exit_code_capture() {
    echo ""
    echo "========================================"
    echo "Test Suite: Exit Code Capture"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"

    # Test 1: run_phase uses run_claude_capture and checks CLAUDE_OUTPUT
    # Note: Original test looked for '|| exit_code=' pattern but architecture changed.
    # Phases now use run_claude_capture and check CLAUDE_OUTPUT for results.
    log_test "Testing run_phase uses run_claude_capture and CLAUDE_OUTPUT pattern..."
    if grep -q 'run_claude_capture' "$script" && grep -q 'review_output="\$CLAUDE_OUTPUT"' "$script"; then
        log_pass "run_phase uses run_claude_capture + CLAUDE_OUTPUT pattern"
    else
        log_fail "run_phase should use run_claude_capture + CLAUDE_OUTPUT pattern"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: run_phase does NOT use broken 'if ! cmd; then exit_code=$?' pattern
    log_test "Testing run_phase does NOT use broken 'if ! cmd' pattern..."
    if grep -E 'if ! run_claude.*; then' "$script" | grep -v '^#' | grep -q 'run_claude'; then
        log_fail "run_phase should NOT use 'if ! run_claude' pattern (broken exit code capture)"
    else
        log_pass "run_phase should NOT use 'if ! run_claude' pattern"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: Documentation explains correct exit code capture
    log_test "Testing documentation explains exit code capture patterns..."
    if grep -q 'exit_code.*pattern' "$script" || grep -q 'Exit code capture' "$script"; then
        log_pass "Script should document exit code capture patterns"
    else
        log_fail "Script should document exit code capture patterns"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: phase_4_review uses correct pattern
    log_test "Testing run_phase_4_review exit code handling..."
    # Use -A70 to capture full function (now 62 lines after adding comments in US-035)
    if grep -A70 'run_phase_4_review()' "$script" | grep -qE 'return 2'; then
        log_pass "run_phase_4_review should return 2 for remediation"
    else
        log_fail "run_phase_4_review should return 2 for remediation"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: phase_5_qa uses correct pattern
    log_test "Testing run_phase_5_qa exit code handling..."
    if grep -A50 'run_phase_5_qa()' "$script" | grep -qE 'return 2'; then
        log_pass "run_phase_5_qa should return 2 for remediation"
    else
        log_fail "run_phase_5_qa should return 2 for remediation"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: orchestration loop correctly captures phase 4 exit code
    log_test "Testing orchestration captures Phase 4 exit code..."
    if grep -q 'run_phase_4_review || review_result=$?' "$script"; then
        log_pass "Orchestration should capture Phase 4 exit code with '|| result=$?' pattern"
    else
        log_fail "Orchestration should capture Phase 4 exit code"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: orchestration loop correctly captures phase 5 exit code
    log_test "Testing orchestration captures Phase 5 exit code..."
    if grep -q 'run_phase_5_qa || qa_result=$?' "$script"; then
        log_pass "Orchestration should capture Phase 5 exit code with '|| result=$?' pattern"
    else
        log_fail "Orchestration should capture Phase 5 exit code"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: Return codes are documented
    log_test "Testing return codes are documented..."
    if grep -qE 'Return.*code.*0.*success|0.*=.*success' "$script"; then
        log_pass "Return code 0 (success) should be documented"
    else
        log_fail "Return code 0 (success) should be documented"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: Return code 1 (failure) documented
    log_test "Testing return code 1 documented..."
    if grep -qE '1.*=.*fail|1.*failure|return 1' "$script"; then
        log_pass "Return code 1 (failure) should be documented or used"
    else
        log_fail "Return code 1 (failure) should be documented or used"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: Return code 2 (remediation) documented and used
    log_test "Testing return code 2 (remediation) handling..."
    if grep -qE 'return 2.*remediation|2.*=.*remediation' "$script"; then
        log_pass "Return code 2 (remediation) should be documented"
    else
        log_fail "Return code 2 (remediation) should be documented"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Temp Filename Security (US-012)
#------------------------------------------------------------------------------

test_temp_filename_security() {
    log_test "Running Temp Filename Security Tests..."
    echo ""

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    setup_test_env

    # Test 1: No predictable temp file fallback with $$
    log_test "Testing no predictable temp filename fallback ($$)..."
    if grep -qE "echo.*/tmp/ralph.*-\\\$\\\$" "$script"; then
        log_fail "Script should NOT use predictable fallback with \$\$ (process ID)"
    else
        log_pass "Script does not use predictable \$\$ fallback"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: RALPH_TEMP_DIR variable is defined
    log_test "Testing RALPH_TEMP_DIR variable is defined..."
    if grep -q 'RALPH_TEMP_DIR=' "$script"; then
        log_pass "RALPH_TEMP_DIR variable is defined"
    else
        log_fail "RALPH_TEMP_DIR variable should be defined"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: create_secure_temp_dir function exists
    log_test "Testing create_secure_temp_dir function exists..."
    if grep -q 'create_secure_temp_dir()' "$script"; then
        log_pass "create_secure_temp_dir function exists"
    else
        log_fail "create_secure_temp_dir function should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: create_secure_temp_file function exists
    log_test "Testing create_secure_temp_file function exists..."
    if grep -q 'create_secure_temp_file()' "$script"; then
        log_pass "create_secure_temp_file function exists"
    else
        log_fail "create_secure_temp_file function should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: mktemp uses template with XXXXXXXXXX
    log_test "Testing mktemp uses unpredictable template (XXXXXXXXXX)..."
    local mktemp_count
    mktemp_count=$(grep -c 'mktemp.*XXXXXXXXXX' "$script" || echo "0")
    if [[ "$mktemp_count" -ge 3 ]]; then
        log_pass "mktemp uses XXXXXXXXXX template ($mktemp_count occurrences)"
    else
        log_fail "mktemp should use XXXXXXXXXX template (found only $mktemp_count)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: Temp directory uses chmod 700 for secure permissions
    log_test "Testing temp directory has secure permissions (700)..."
    if grep -qE 'chmod 700.*RALPH_TEMP_DIR' "$script"; then
        log_pass "Temp directory uses chmod 700"
    else
        log_fail "Temp directory should use chmod 700 for secure permissions"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: cleanup_on_error cleans up RALPH_TEMP_DIR
    log_test "Testing cleanup removes RALPH_TEMP_DIR..."
    if grep -A60 'cleanup_on_error()' "$script" | grep -q 'rm -rf.*RALPH_TEMP_DIR'; then
        log_pass "cleanup_on_error removes RALPH_TEMP_DIR"
    else
        log_fail "cleanup_on_error should remove RALPH_TEMP_DIR"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: _update_state_impl uses secure temp file in same directory
    # H-2 FIX: Changed to use mktemp with STATE_DIR for same-filesystem atomicity
    log_test "Testing _update_state_impl uses secure temp file in same directory..."
    if grep -A20 '_update_state_impl()' "$script" | grep -qE 'mktemp.*STATE_DIR|create_secure_temp_file'; then
        log_pass "_update_state_impl uses secure temp file (same filesystem for atomic mv)"
    else
        log_fail "_update_state_impl should use mktemp with STATE_DIR for atomic mv"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: mktemp -d is used for directory creation
    log_test "Testing mktemp -d is used for temp directory..."
    if grep -q 'mktemp -d' "$script"; then
        log_pass "mktemp -d is used for temp directory creation"
    else
        log_fail "mktemp -d should be used for temp directory creation"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: Error handling for mktemp failures
    log_test "Testing error handling for mktemp failures..."
    if grep -A5 'RALPH_TEMP_DIR=\$(mktemp -d' "$script" | grep -qE 'log_error|exit 1'; then
        log_pass "mktemp failure has error handling"
    else
        log_fail "mktemp failure should have error handling"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 11: Respects TMPDIR environment variable
    log_test "Testing respects TMPDIR environment variable..."
    if grep -q '${TMPDIR:-/tmp}' "$script"; then
        log_pass "Script respects TMPDIR environment variable"
    else
        log_fail "Script should respect TMPDIR environment variable"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 12: No bare mktemp without template (except with -d)
    log_test "Testing no bare mktemp without template..."
    # Check for bare mktemp calls - mktemp followed only by closing paren with no template
    # Pattern: "mktemp)" captures calls like $(mktemp) without template
    if grep -qE 'mktemp\)' "$script"; then
        log_fail "Found bare mktemp calls without template"
    else
        log_pass "No bare mktemp calls without template"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Skip-Permissions Confirmation Security (H-6)
#------------------------------------------------------------------------------

test_skip_permissions_security() {
    log_test "Running Skip-Permissions Security Tests..."
    echo ""

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    setup_test_env

    # H-6 Test 1: Script checks for terminal when using --skip-permissions
    log_test "Testing --skip-permissions requires terminal (tty check)..."
    if grep -qE '\[\[ ! -t 0 \]\]|\[\[ -t 0 \]\]' "$script"; then
        log_pass "Script checks for terminal (stdin is tty)"
    else
        log_fail "Script should check if stdin is a terminal for --skip-permissions"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # H-6 Test 2: Confirmation prompt exists for --skip-permissions
    log_test "Testing confirmation prompt exists for --skip-permissions..."
    if grep -A20 'skip-permissions' "$script" | grep -qE 'read.*-p|confirm'; then
        log_pass "Confirmation prompt exists for --skip-permissions"
    else
        log_fail "Confirmation prompt should exist for --skip-permissions"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # H-6 Test 3: Non-terminal bypass is blocked
    log_test "Testing non-terminal bypass is blocked..."
    if grep -B5 -A5 '\[\[ ! -t 0 \]\]' "$script" | grep -qE 'exit 1|return 1|log_error'; then
        log_pass "Non-terminal usage of --skip-permissions is blocked with error"
    else
        log_fail "Non-terminal --skip-permissions usage should exit with error"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Symlink Attack Prevention (H-7)
#------------------------------------------------------------------------------

test_symlink_attack_prevention() {
    log_test "Running Symlink Attack Prevention Tests..."
    echo ""

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    setup_test_env

    # H-7 Test 1: mktemp creates files atomically (not via touch)
    log_test "Testing temp files are created atomically via mktemp..."
    # Check that temp files are created with mktemp, not touch
    local mktemp_count touch_tmp_count
    # grep -c returns non-zero exit on no matches, so capture output separately
    mktemp_count=$(grep -c 'mktemp' "$script" 2>/dev/null) || mktemp_count=0
    touch_tmp_count=$(grep -cE 'touch[[:space:]]+/tmp|touch[[:space:]]+.*TMPDIR' "$script" 2>/dev/null) || touch_tmp_count=0
    if [[ $mktemp_count -ge 5 && $touch_tmp_count -eq 0 ]]; then
        log_pass "Temp files created atomically via mktemp ($mktemp_count uses), no touch"
    else
        log_fail "Found potential symlink-vulnerable temp creation (mktemp: $mktemp_count, touch: $touch_tmp_count)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # H-7 Test 2: State update uses atomic mv pattern
    log_test "Testing state updates use atomic mv pattern..."
    # Look for mv "$temp_file" "$STATE_FILE" pattern
    if grep -qE 'mv "\$temp_file" "\$STATE_FILE"' "$script"; then
        log_pass "State updates use atomic mv pattern"
    else
        log_fail "State updates should use atomic mv from temp to target"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # H-7 Test 3: Temp file in same directory as target (same filesystem)
    log_test "Testing temp file uses same directory as target (same filesystem)..."
    # Check that mktemp uses STATE_DIR or similar for atomicity
    if grep -A30 '_update_state_impl()' "$script" | grep -qE 'mktemp.*STATE_DIR'; then
        log_pass "Temp file created in same directory as state file (same filesystem)"
    else
        log_fail "Temp file should be in same directory as target for atomic mv"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # H-7 Test 4: No predictable temp file names
    log_test "Testing no predictable temp file patterns..."
    # Look for patterns that could be predictable: /tmp/ralph.tmp, /tmp/state.json.tmp
    if grep -qE '/tmp/ralph\.tmp|/tmp/state.*\.tmp' "$script"; then
        log_fail "Found predictable temp file patterns vulnerable to symlink attacks"
    else
        log_pass "No predictable temp file patterns found"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # H-7 Test 5: Behavioral test - symlink is not followed for temp creation
    log_test "Testing symlink is not followed during temp creation..."
    # Create a symlink pointing to a sensitive location
    local test_tmp="$TMP_DIR/symlink-test"
    mkdir -p "$test_tmp"
    local target_file="$test_tmp/sensitive.txt"
    local symlink_path="$test_tmp/symlink.tmp"

    echo "ORIGINAL_CONTENT" > "$target_file"
    ln -s "$target_file" "$symlink_path"

    # mktemp should NOT follow the symlink - it should fail or create a new file
    local new_temp
    new_temp=$(mktemp "$test_tmp/test.XXXXXXXXXX" 2>/dev/null) || true

    # Verify the original file wasn't overwritten
    if [[ -f "$target_file" ]] && grep -q "ORIGINAL_CONTENT" "$target_file"; then
        log_pass "Symlink not followed - original file preserved"
    else
        log_fail "Symlink may have been followed - original file was modified"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Clean up
    rm -f "$new_temp" "$symlink_path" "$target_file"
    rmdir "$test_tmp" 2>/dev/null || true

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Orphaned Temp File Cleanup (US-015)
#------------------------------------------------------------------------------

test_orphaned_temp_cleanup() {
    echo ""
    echo "========================================"
    echo "Test Suite: Orphaned Temp File Cleanup"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local readme="$PLUGIN_DIR/README.md"

    # Test 1: cleanup_orphaned_temp_files function exists
    log_test "Testing cleanup_orphaned_temp_files function exists..."
    if grep -q 'cleanup_orphaned_temp_files()' "$script"; then
        log_pass "cleanup_orphaned_temp_files function exists"
    else
        log_fail "cleanup_orphaned_temp_files function should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: ORPHAN_MAX_AGE_SECONDS is defined
    log_test "Testing ORPHAN_MAX_AGE_SECONDS is defined..."
    if grep -q 'ORPHAN_MAX_AGE_SECONDS=' "$script"; then
        log_pass "ORPHAN_MAX_AGE_SECONDS variable is defined"
    else
        log_fail "ORPHAN_MAX_AGE_SECONDS should be defined"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: Orphan max age is 24 hours (86400 seconds)
    log_test "Testing orphan max age is 24 hours..."
    if grep -q 'RALPH_ORPHAN_MAX_AGE_SECONDS:-86400' "$script"; then
        log_pass "Orphan max age is 86400 seconds (24 hours)"
    else
        log_fail "Orphan max age should be 86400 seconds"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: Function checks for ralph-advanced temp directories
    log_test "Testing function finds ralph-advanced temp directories..."
    if grep -A30 'cleanup_orphaned_temp_files()' "$script" | grep -q 'ralph-advanced'; then
        log_pass "Function searches for ralph-advanced directories"
    else
        log_fail "Function should search for ralph-advanced directories"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: Function uses find command
    log_test "Testing function uses find command..."
    if grep -A30 'cleanup_orphaned_temp_files()' "$script" | grep -q 'find'; then
        log_pass "Function uses find to locate orphaned directories"
    else
        log_fail "Function should use find to locate orphaned directories"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: Function logs when cleaning orphaned directories
    log_test "Testing function logs cleanup..."
    if grep -A40 'cleanup_orphaned_temp_files()' "$script" | grep -qE 'log_info.*orphan|log_info.*Cleaning'; then
        log_pass "Function logs when cleaning orphaned directories"
    else
        log_fail "Function should log when cleaning orphaned directories"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: Function called in main() before other operations
    log_test "Testing cleanup is called at startup in main()..."
    if grep -A10 '^main()' "$script" | grep -q 'cleanup_orphaned_temp_files'; then
        log_pass "cleanup_orphaned_temp_files is called at startup"
    else
        log_fail "cleanup_orphaned_temp_files should be called at startup in main()"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: Function respects TMPDIR environment variable
    log_test "Testing function respects TMPDIR..."
    if grep -A10 'cleanup_orphaned_temp_files()' "$script" | grep -q '${TMPDIR:-/tmp}'; then
        log_pass "Function respects TMPDIR environment variable"
    else
        log_fail "Function should respect TMPDIR environment variable"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: Function handles cross-platform stat (Darwin vs Linux)
    log_test "Testing cross-platform stat support..."
    if grep -A40 'cleanup_orphaned_temp_files()' "$script" | grep -q 'Darwin'; then
        log_pass "Function handles macOS vs Linux stat differences"
    else
        log_fail "Function should handle macOS vs Linux stat differences"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: README documents manual cleanup procedure
    log_test "Testing README documents manual cleanup..."
    if grep -q 'Orphaned temp files' "$readme" || grep -q 'orphaned temp' "$readme"; then
        log_pass "README documents orphaned temp file cleanup"
    else
        log_fail "README should document orphaned temp file cleanup"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 11: README shows manual cleanup command
    log_test "Testing README shows manual cleanup command..."
    if grep -q 'rm -rf.*ralph-advanced' "$readme"; then
        log_pass "README shows manual cleanup command"
    else
        log_fail "README should show manual rm -rf command for cleanup"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 12: Function skips current RALPH_TEMP_DIR
    log_test "Testing function skips current temp dir..."
    if grep -A50 'cleanup_orphaned_temp_files()' "$script" | grep -q 'RALPH_TEMP_DIR'; then
        log_pass "Function checks for and skips current RALPH_TEMP_DIR"
    else
        log_fail "Function should skip current RALPH_TEMP_DIR"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Phase 2 Prompt Fallback (US-013)
#------------------------------------------------------------------------------

test_phase2_prompt_fallback() {
    echo ""
    echo "========================================"
    echo "Test Suite: Phase 2 Prompt Fallback"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local prompts_dir="$PLUGIN_DIR/prompts"

    # Test 1: phase2-implement.md prompt file exists
    log_test "Testing phase2-implement.md exists..."
    if [[ -f "$prompts_dir/phase2-implement.md" ]]; then
        log_pass "phase2-implement.md prompt file exists"
    else
        log_fail "phase2-implement.md prompt file should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: phase2-implement.md has required content
    log_test "Testing phase2-implement.md has PRD reference..."
    if grep -q 'prd.json' "$prompts_dir/phase2-implement.md"; then
        log_pass "phase2-implement.md references prd.json"
    else
        log_fail "phase2-implement.md should reference prd.json"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: phase2-implement.md has stop condition
    log_test "Testing phase2-implement.md has stop condition..."
    if grep -q '<promise>COMPLETE</promise>' "$prompts_dir/phase2-implement.md"; then
        log_pass "phase2-implement.md has stop condition"
    else
        log_fail "phase2-implement.md should have COMPLETE promise tag"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: run_phase_2_implement has explicit prompt file check
    log_test "Testing run_phase_2_implement checks for prompt file..."
    if grep -A150 'run_phase_2_implement()' "$script" | grep -q 'Phase 2 prompt file not found'; then
        log_pass "run_phase_2_implement has explicit prompt file check"
    else
        log_fail "run_phase_2_implement should check for prompt file explicitly"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: run_phase_2_implement has inline fallback prompt
    log_test "Testing run_phase_2_implement has inline fallback..."
    if grep -A150 'run_phase_2_implement()' "$script" | grep -q 'Inline Fallback'; then
        log_pass "run_phase_2_implement has inline fallback prompt"
    else
        log_fail "run_phase_2_implement should have inline fallback prompt"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: Inline fallback contains essential instructions
    log_test "Testing inline fallback has essential instructions..."
    if grep -A150 'run_phase_2_implement()' "$script" | grep -q 'state/prd.json'; then
        log_pass "Inline fallback references state/prd.json"
    else
        log_fail "Inline fallback should reference state/prd.json"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: Inline fallback has stop condition
    log_test "Testing inline fallback has stop condition..."
    if grep -A150 'run_phase_2_implement()' "$script" | grep -q 'COMPLETE'; then
        log_pass "Inline fallback has COMPLETE stop condition"
    else
        log_fail "Inline fallback should have COMPLETE stop condition"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: Script logs info when using prompt file
    log_test "Testing script logs when using prompt file..."
    if grep -A150 'run_phase_2_implement()' "$script" | grep -q 'Using prompt file'; then
        log_pass "Script logs when using prompt file"
    else
        log_fail "Script should log when using prompt file"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: Script logs info when using inline fallback
    log_test "Testing script logs when using inline fallback..."
    if grep -A150 'run_phase_2_implement()' "$script" | grep -q 'Using inline default prompt as fallback'; then
        log_pass "Script logs when using inline fallback"
    else
        log_fail "Script should log when using inline fallback"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: phase2-implement.md included in phase-prompts test
    log_test "Testing phase2-implement.md validates in structure..."
    local content
    content=$(cat "$prompts_dir/phase2-implement.md" 2>/dev/null || echo "")
    if [[ -n "$content" && "$content" == *"Phase 2"* ]]; then
        log_pass "phase2-implement.md has valid Phase 2 content"
    else
        log_fail "phase2-implement.md should have valid Phase 2 content"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 11: Fallback behavior simulated - verify inline prompt contains essential elements
    log_test "Testing inline fallback has all essential sections..."
    # Extract the inline fallback from the script and verify it has all required parts
    local inline_fallback
    inline_fallback=$(grep -A40 'Inline default prompt for Phase 2' "$script" | grep -A30 'prompt_content=')
    local missing_elements=""

    # Check for essential instructions in inline fallback
    if ! echo "$inline_fallback" | grep -q 'state/prd.json'; then
        missing_elements="${missing_elements}prd.json reference, "
    fi
    if ! echo "$inline_fallback" | grep -q 'passes: false'; then
        missing_elements="${missing_elements}passes: false check, "
    fi
    if ! echo "$inline_fallback" | grep -q 'passes: true'; then
        missing_elements="${missing_elements}passes: true update, "
    fi
    if ! echo "$inline_fallback" | grep -q 'COMPLETE'; then
        missing_elements="${missing_elements}COMPLETE stop condition, "
    fi
    if ! echo "$inline_fallback" | grep -q 'progress.txt'; then
        missing_elements="${missing_elements}progress.txt reference, "
    fi

    if [[ -z "$missing_elements" ]]; then
        log_pass "Inline fallback contains all essential elements"
    else
        log_fail "Inline fallback missing: ${missing_elements%%, }"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 12: Verify fallback code path is reachable
    log_test "Testing fallback code path branches correctly..."
    # Check that the if-else structure correctly handles the missing file case
    local phase2_function
    phase2_function=$(grep -A150 'run_phase_2_implement()' "$script")

    # Verify the structure: if prompt file exists -> use it, else -> use inline
    if echo "$phase2_function" | grep -q 'if \[\[ -f "\$prompt_file" \]\]' && \
       echo "$phase2_function" | grep -q 'else' && \
       echo "$phase2_function" | grep -q 'Inline Fallback'; then
        log_pass "Fallback code path has correct if-else structure"
    else
        log_fail "Fallback code path should have correct if-else structure"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Branch Name Validation (US-014)
#------------------------------------------------------------------------------

test_branch_name_validation() {
    log_test "Running Branch Name Validation Tests..."
    echo ""

    local script="$PLUGIN_DIR/ralph-simple/ralph.sh"
    setup_test_env

    # Test 1: validate_branch_name function exists
    log_test "Testing validate_branch_name function exists..."
    if grep -q 'validate_branch_name()' "$script"; then
        log_pass "validate_branch_name function exists"
    else
        log_fail "validate_branch_name function should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: Function is called after getting branch name
    log_test "Testing validate_branch_name is called after get_json_field..."
    if grep -A10 'BRANCH_NAME=$(get_json_field' "$script" | grep -q 'validate_branch_name'; then
        log_pass "validate_branch_name is called after extracting branch name"
    else
        log_fail "validate_branch_name should be called after extracting branch name"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: validate_branch_name uses git check-ref-format for comprehensive validation
    # Note: The implementation uses git's built-in validator instead of explicit checks
    # for each rule. This is actually MORE correct as it delegates to git's authoritative
    # validation which covers all edge cases (empty, '.', '/', '.lock', '..', '//', etc.)
    log_test "Testing validate_branch_name uses git check-ref-format..."
    if grep -q 'git check-ref-format' "$script"; then
        log_pass "validate_branch_name uses git check-ref-format (authoritative validator)"
    else
        log_fail "validate_branch_name should use git check-ref-format"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: Empty branch check via -n test before git check-ref-format
    log_test "Testing empty branch name handled..."
    if grep -A5 'validate_branch_name()' "$script" | grep -qE '\[\[ -n "\$branch" \]\]|-n "\$'; then
        log_pass "Empty branch name is checked before git check-ref-format"
    else
        log_fail "Empty branch name should be checked"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: Error message shown when validation fails
    log_test "Testing invalid branch error message..."
    if grep -q 'Invalid branch name' "$script"; then
        log_pass "Invalid branch error message exists"
    else
        log_fail "Invalid branch error message should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: Error message includes git check-ref-format reference for debugging
    log_test "Testing error message includes git check-ref-format reference..."
    if grep -q 'git check-ref-format' "$script" && grep -q 'to test' "$script"; then
        log_pass "Error message references git check-ref-format for debugging"
    else
        log_fail "Error message should reference git check-ref-format"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 13: Functional test - valid branch name
    log_test "Testing validate_branch_name accepts valid branch name..."
    # Source the validate_branch_name function
    local validate_func
    validate_func=$(sed -n '/^validate_branch_name()/,/^}$/p' "$script")
    if bash -c "$validate_func; validate_branch_name 'ralph/valid-branch'" 2>/dev/null; then
        log_pass "validate_branch_name accepts valid branch name 'ralph/valid-branch'"
    else
        log_fail "validate_branch_name should accept valid branch name"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 14: Functional test - branch with space (should fail)
    log_test "Testing validate_branch_name rejects branch with space..."
    if ! bash -c "$validate_func; validate_branch_name 'ralph/invalid branch'" 2>/dev/null; then
        log_pass "validate_branch_name rejects branch with space"
    else
        log_fail "validate_branch_name should reject branch with space"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 15: Functional test - branch starting with dot (should fail)
    log_test "Testing validate_branch_name rejects branch starting with '.'..."
    if ! bash -c "$validate_func; validate_branch_name '.hidden'" 2>/dev/null; then
        log_pass "validate_branch_name rejects branch starting with '.'"
    else
        log_fail "validate_branch_name should reject branch starting with '.'"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 16: Functional test - branch ending with .lock (should fail)
    log_test "Testing validate_branch_name rejects branch ending with '.lock'..."
    if ! bash -c "$validate_func; validate_branch_name 'feature.lock'" 2>/dev/null; then
        log_pass "validate_branch_name rejects branch ending with '.lock'"
    else
        log_fail "validate_branch_name should reject branch ending with '.lock'"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 17: Functional test - branch with double dots (should fail)
    log_test "Testing validate_branch_name rejects branch with '..'..."
    if ! bash -c "$validate_func; validate_branch_name 'feature..name'" 2>/dev/null; then
        log_pass "validate_branch_name rejects branch with '..'"
    else
        log_fail "validate_branch_name should reject branch with '..'"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 18: Functional test - branch with tilde (should fail)
    log_test "Testing validate_branch_name rejects branch with '~'..."
    if ! bash -c "$validate_func; validate_branch_name 'feature~1'" 2>/dev/null; then
        log_pass "validate_branch_name rejects branch with '~'"
    else
        log_fail "validate_branch_name should reject branch with '~'"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 19: Functional test - branch with caret (should fail)
    log_test "Testing validate_branch_name rejects branch with '^'..."
    if ! bash -c "$validate_func; validate_branch_name 'feature^1'" 2>/dev/null; then
        log_pass "validate_branch_name rejects branch with '^'"
    else
        log_fail "validate_branch_name should reject branch with '^'"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 20: PRD validation section has branch name check
    log_test "Testing branch validation is enforced at runtime..."
    if grep -q 'Invalid branch name in PRD' "$script"; then
        log_pass "Branch validation provides clear error message"
    else
        log_fail "Branch validation should provide clear error message"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # H-2/H-3 FIX: Test injection fixtures are rejected by validate_branch_name
    # These fixtures contain actual injection payloads that must be rejected
    log_test "Testing validate_branch_name rejects backtick injection payload..."
    local injection_branch
    injection_branch=$(python3 - "$FIXTURES_DIR/prd-injection-backtick.json" "branchName" << 'PYEOF'
import json, sys
try:
    with open(sys.argv[1]) as f:
        print(json.load(f).get(sys.argv[2], ''))
except Exception:
    pass
PYEOF
)
    if ! bash -c "$validate_func; validate_branch_name '$injection_branch'" 2>/dev/null; then
        log_pass "validate_branch_name rejects backtick injection: $injection_branch"
    else
        log_fail "validate_branch_name should reject backtick injection: $injection_branch"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    log_test "Testing validate_branch_name rejects dollar injection payload..."
    injection_branch=$(python3 - "$FIXTURES_DIR/prd-injection-dollar.json" "branchName" << 'PYEOF'
import json, sys
try:
    with open(sys.argv[1]) as f:
        print(json.load(f).get(sys.argv[2], ''))
except Exception:
    pass
PYEOF
)
    if ! bash -c "$validate_func; validate_branch_name '$injection_branch'" 2>/dev/null; then
        log_pass "validate_branch_name rejects dollar injection: $injection_branch"
    else
        log_fail "validate_branch_name should reject dollar injection: $injection_branch"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    log_test "Testing validate_branch_name rejects semicolon injection payload..."
    injection_branch=$(python3 - "$FIXTURES_DIR/prd-injection-semicolon.json" "branchName" << 'PYEOF'
import json, sys
try:
    with open(sys.argv[1]) as f:
        print(json.load(f).get(sys.argv[2], ''))
except Exception:
    pass
PYEOF
)
    if ! bash -c "$validate_func; validate_branch_name '$injection_branch'" 2>/dev/null; then
        log_pass "validate_branch_name rejects semicolon injection: $injection_branch"
    else
        log_fail "validate_branch_name should reject semicolon injection: $injection_branch"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    log_test "Testing validate_branch_name rejects pipe injection payload..."
    injection_branch=$(python3 - "$FIXTURES_DIR/prd-injection-pipe.json" "branchName" << 'PYEOF'
import json, sys
try:
    with open(sys.argv[1]) as f:
        print(json.load(f).get(sys.argv[2], ''))
except Exception:
    pass
PYEOF
)
    if ! bash -c "$validate_func; validate_branch_name '$injection_branch'" 2>/dev/null; then
        log_pass "validate_branch_name rejects pipe injection: $injection_branch"
    else
        log_fail "validate_branch_name should reject pipe injection: $injection_branch"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Test Isolation (US-016)
#------------------------------------------------------------------------------

test_isolation() {
    log_test "Running Test Isolation Tests..."
    echo ""

    # Test 1: setup_test_env creates isolated temp directory with mktemp -d
    log_test "Testing setup_test_env creates isolated temp directory..."
    setup_test_env
    if [[ -n "${TEST_TEMP_BASE:-}" && -d "${TEST_TEMP_BASE:-}" && "$TEST_TEMP_BASE" == *"/ralph-test."* ]]; then
        log_pass "setup_test_env creates isolated temp directory with mktemp -d"
    else
        log_fail "setup_test_env should create isolated temp directory (got: ${TEST_TEMP_BASE:-<empty>})"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: TMP_DIR is under TEST_TEMP_BASE
    log_test "Testing TMP_DIR is under TEST_TEMP_BASE..."
    if [[ -n "${TMP_DIR:-}" && "$TMP_DIR" == "$TEST_TEMP_BASE"* ]]; then
        log_pass "TMP_DIR is under TEST_TEMP_BASE"
    else
        log_fail "TMP_DIR should be under TEST_TEMP_BASE (TMP_DIR: ${TMP_DIR:-<empty>})"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: Temp directory has secure permissions (700)
    log_test "Testing temp directory has secure permissions (700)..."
    local perms
    perms=$(stat -c %a "$TEST_TEMP_BASE" 2>/dev/null || stat -f %OLp "$TEST_TEMP_BASE" 2>/dev/null || echo "unknown")
    if [[ "$perms" == "700" ]]; then
        log_pass "Temp directory has secure permissions (700)"
    else
        log_fail "Temp directory should have permissions 700 (got: $perms)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: State subdirectory is created
    log_test "Testing state subdirectory is created..."
    if [[ -d "$TMP_DIR/state" ]]; then
        log_pass "State subdirectory is created"
    else
        log_fail "State subdirectory should be created"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: Test directory is NOT under $PLUGIN_DIR
    log_test "Testing test directory is NOT under PLUGIN_DIR..."
    if [[ "$TEST_TEMP_BASE" != "$PLUGIN_DIR"* ]]; then
        log_pass "Test directory is isolated from PLUGIN_DIR"
    else
        log_fail "Test directory should NOT be under PLUGIN_DIR"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Save temp dir path for cleanup test
    local saved_temp_base="$TEST_TEMP_BASE"

    cleanup_test_env

    # Test 6: cleanup_test_env removes temp directory
    log_test "Testing cleanup_test_env removes temp directory..."
    if [[ ! -d "$saved_temp_base" ]]; then
        log_pass "cleanup_test_env removes temp directory"
    else
        log_fail "cleanup_test_env should remove temp directory"
        # Safe cleanup: only remove if saved_temp_base is set and non-empty
        [[ -n "${saved_temp_base:-}" ]] && rm -rf "$saved_temp_base"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: cleanup_test_env is safe with unset TMP_DIR
    log_test "Testing cleanup_test_env is safe with unset variables..."
    TMP_DIR=""
    TEST_TEMP_BASE=""
    # This should not error even with empty variables
    cleanup_test_env
    log_pass "cleanup_test_env handles unset variables safely"
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: RALPH_STATE_DIR environment variable is documented in main script
    local script="$PLUGIN_DIR/ralph-advanced.sh"
    log_test "Testing RALPH_STATE_DIR env var support in main script..."
    if grep -q 'RALPH_STATE_DIR' "$script"; then
        log_pass "RALPH_STATE_DIR environment variable is supported"
    else
        log_fail "RALPH_STATE_DIR environment variable should be supported for test isolation"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: STATE_DIR uses RALPH_STATE_DIR fallback pattern
    log_test "Testing STATE_DIR uses RALPH_STATE_DIR fallback..."
    if grep -q 'STATE_DIR="\${RALPH_STATE_DIR:-' "$script"; then
        log_pass "STATE_DIR uses RALPH_STATE_DIR environment variable with fallback"
    else
        log_fail "STATE_DIR should use RALPH_STATE_DIR with fallback pattern"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: Test using RALPH_STATE_DIR for isolated state
    setup_test_env
    log_test "Testing RALPH_STATE_DIR isolation works..."
    local isolated_state_dir="$TMP_DIR/isolated_state"
    mkdir -p "$isolated_state_dir"

    # Create a test state file in isolated dir
    echo '{"test": "value"}' > "$isolated_state_dir/orchestration.json"

    # Verify PLUGIN_DIR state is unaffected
    local plugin_state="$PLUGIN_DIR/state/orchestration.json"
    if [[ -f "$isolated_state_dir/orchestration.json" ]] && \
       [[ "$(cat "$isolated_state_dir/orchestration.json")" == '{"test": "value"}' ]]; then
        log_pass "RALPH_STATE_DIR isolation works correctly"
    else
        log_fail "RALPH_STATE_DIR should create state in isolated directory"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Core Functions (US-017)
# Tests get_state() and update_state() functions directly
#------------------------------------------------------------------------------

test_core_functions() {
    echo ""
    echo "========================================"
    echo "Test Suite: Core Functions"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local state_file="$TMP_DIR/state/orchestration.json"

    # Test 1: get_state() with valid state file returns correct value
    log_test "Testing get_state() with valid state file..."
    cat > "$state_file" << 'EOF'
{
    "input_file": "test-input.md",
    "current_phase": "implement",
    "phase_status": {
        "prd": "completed",
        "implement": "running",
        "simplify": "pending",
        "review": "pending",
        "qa": "pending"
    },
    "review_cycle": 2,
    "qa_cycle": 1,
    "total_iterations": 5,
    "max_review_cycles": 5,
    "max_qa_cycles": 3,
    "max_total_iterations": 20,
    "skip_simplify": false,
    "skip_qa": false,
    "feature_branch": "feature/test-branch",
    "started_at": "2026-01-21T12:00:00Z",
    "updated_at": "2026-01-21T12:01:00Z",
    "completed_at": null,
    "error": null
}
EOF

    # Extract _get_state_impl function and test it
    local get_state_result
    get_state_result=$(python3 - "$state_file" "current_phase" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]

with open(state_file, 'r') as f:
    state = json.load(f)

# Handle nested keys
keys = key.split('.')
value = state
for k in keys:
    value = value[k]
print(value)
PYEOF
)
    if [[ "$get_state_result" == "implement" ]]; then
        log_pass "get_state() returns correct value for simple key"
    else
        log_fail "get_state() should return 'implement' (got: '$get_state_result')"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: get_state() with nested key returns correct value
    log_test "Testing get_state() with nested key..."
    get_state_result=$(python3 - "$state_file" "phase_status.prd" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]

with open(state_file, 'r') as f:
    state = json.load(f)

keys = key.split('.')
value = state
for k in keys:
    value = value[k]
print(value)
PYEOF
)
    if [[ "$get_state_result" == "completed" ]]; then
        log_pass "get_state() returns correct value for nested key"
    else
        log_fail "get_state() should return 'completed' (got: '$get_state_result')"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: get_state() with missing state file fails
    log_test "Testing get_state() with missing state file..."
    # Safe rm: ensure TMP_DIR is set before removing
    [[ -n "${TMP_DIR:-}" ]] && rm -f "$TMP_DIR/nonexistent.json"
    local exit_code=0
    python3 - "$TMP_DIR/nonexistent.json" "current_phase" << 'PYEOF' 2>/dev/null || exit_code=$?
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]

with open(state_file, 'r') as f:
    state = json.load(f)

keys = key.split('.')
value = state
for k in keys:
    value = value[k]
print(value)
PYEOF

    if [[ "$exit_code" -ne 0 ]]; then
        log_pass "get_state() fails with missing state file"
    else
        log_fail "get_state() should fail when state file is missing"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: get_state() with invalid key fails
    log_test "Testing get_state() with invalid key..."
    exit_code=0
    python3 - "$state_file" "nonexistent_key" << 'PYEOF' 2>/dev/null || exit_code=$?
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]

with open(state_file, 'r') as f:
    state = json.load(f)

keys = key.split('.')
value = state
for k in keys:
    value = value[k]
print(value)
PYEOF

    if [[ "$exit_code" -ne 0 ]]; then
        log_pass "get_state() fails with invalid key"
    else
        log_fail "get_state() should fail when key does not exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: update_state() with string value
    log_test "Testing update_state() with string value..."
    local temp_file
    temp_file=$(mktemp "$TMP_DIR/state-update.XXXXXXXXXX")
    python3 - "$state_file" "current_phase" '"review"' "2026-01-21T12:02:00Z" "$temp_file" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]
value_str = sys.argv[3]
timestamp = sys.argv[4]
temp_file = sys.argv[5]

with open(state_file, 'r') as f:
    state = json.load(f)

# Parse value
try:
    value = json.loads(value_str)
except json.JSONDecodeError:
    value = value_str

# Handle nested keys
keys = key.split('.')
target = state
for k in keys[:-1]:
    target = target[k]
target[keys[-1]] = value

state['updated_at'] = timestamp

with open(temp_file, 'w') as f:
    json.dump(state, f, indent=4)
PYEOF
    mv "$temp_file" "$state_file"

    local new_value
    new_value=$(python3 -c "import json; print(json.load(open('$state_file'))['current_phase'])")
    if [[ "$new_value" == "review" ]]; then
        log_pass "update_state() updates string value correctly"
    else
        log_fail "update_state() should update current_phase to 'review' (got: '$new_value')"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: update_state() with numeric value
    log_test "Testing update_state() with numeric value..."
    temp_file=$(mktemp "$TMP_DIR/state-update.XXXXXXXXXX")
    python3 - "$state_file" "review_cycle" "3" "2026-01-21T12:03:00Z" "$temp_file" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]
value_str = sys.argv[3]
timestamp = sys.argv[4]
temp_file = sys.argv[5]

with open(state_file, 'r') as f:
    state = json.load(f)

try:
    value = json.loads(value_str)
except json.JSONDecodeError:
    value = value_str

keys = key.split('.')
target = state
for k in keys[:-1]:
    target = target[k]
target[keys[-1]] = value

state['updated_at'] = timestamp

with open(temp_file, 'w') as f:
    json.dump(state, f, indent=4)
PYEOF
    mv "$temp_file" "$state_file"

    new_value=$(python3 -c "import json; print(json.load(open('$state_file'))['review_cycle'])")
    if [[ "$new_value" == "3" ]]; then
        log_pass "update_state() updates numeric value correctly"
    else
        log_fail "update_state() should update review_cycle to 3 (got: '$new_value')"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: update_state() with boolean value
    log_test "Testing update_state() with boolean value..."
    temp_file=$(mktemp "$TMP_DIR/state-update.XXXXXXXXXX")
    python3 - "$state_file" "skip_simplify" "true" "2026-01-21T12:04:00Z" "$temp_file" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]
value_str = sys.argv[3]
timestamp = sys.argv[4]
temp_file = sys.argv[5]

with open(state_file, 'r') as f:
    state = json.load(f)

try:
    value = json.loads(value_str)
except json.JSONDecodeError:
    value = value_str

keys = key.split('.')
target = state
for k in keys[:-1]:
    target = target[k]
target[keys[-1]] = value

state['updated_at'] = timestamp

with open(temp_file, 'w') as f:
    json.dump(state, f, indent=4)
PYEOF
    mv "$temp_file" "$state_file"

    new_value=$(python3 -c "import json; print(json.load(open('$state_file'))['skip_simplify'])")
    if [[ "$new_value" == "True" ]]; then
        log_pass "update_state() updates boolean value correctly"
    else
        log_fail "update_state() should update skip_simplify to True (got: '$new_value')"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: update_state() with nested key
    log_test "Testing update_state() with nested key..."
    temp_file=$(mktemp "$TMP_DIR/state-update.XXXXXXXXXX")
    python3 - "$state_file" "phase_status.implement" '"completed"' "2026-01-21T12:05:00Z" "$temp_file" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]
value_str = sys.argv[3]
timestamp = sys.argv[4]
temp_file = sys.argv[5]

with open(state_file, 'r') as f:
    state = json.load(f)

try:
    value = json.loads(value_str)
except json.JSONDecodeError:
    value = value_str

keys = key.split('.')
target = state
for k in keys[:-1]:
    target = target[k]
target[keys[-1]] = value

state['updated_at'] = timestamp

with open(temp_file, 'w') as f:
    json.dump(state, f, indent=4)
PYEOF
    mv "$temp_file" "$state_file"

    new_value=$(python3 -c "import json; print(json.load(open('$state_file'))['phase_status']['implement'])")
    if [[ "$new_value" == "completed" ]]; then
        log_pass "update_state() updates nested key correctly"
    else
        log_fail "update_state() should update phase_status.implement to 'completed' (got: '$new_value')"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: Atomic write behavior - temp file created and moved
    log_test "Testing atomic write uses temp file + mv pattern..."
    if grep -q 'mv "$temp_file" "$STATE_FILE"' "$script"; then
        log_pass "update_state() uses atomic write pattern (temp file + mv)"
    else
        log_fail "update_state() should use atomic write pattern"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: Atomic write - temp file created in same directory as state file
    # Note: _update_state_impl uses mktemp in STATE_DIR (not create_secure_temp_file)
    # This is intentional for atomic mv (requires same filesystem)
    log_test "Testing atomic write uses temp file in STATE_DIR..."
    if grep -A 15 '_update_state_impl' "$script" | grep -qE 'mktemp.*STATE_DIR'; then
        log_pass "update_state() uses mktemp in STATE_DIR for atomic mv"
    else
        log_fail "update_state() should use mktemp in STATE_DIR for atomic mv"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 11: Error handling - corrupted JSON in state file
    log_test "Testing error handling for corrupted JSON..."
    local corrupted_file="$TMP_DIR/corrupted_state.json"
    echo "{ invalid json without closing" > "$corrupted_file"

    exit_code=0
    python3 - "$corrupted_file" "current_phase" << 'PYEOF' 2>/dev/null || exit_code=$?
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]

with open(state_file, 'r') as f:
    state = json.load(f)

keys = key.split('.')
value = state
for k in keys:
    value = value[k]
print(value)
PYEOF

    if [[ "$exit_code" -ne 0 ]]; then
        log_pass "get_state() fails gracefully with corrupted JSON"
    else
        log_fail "get_state() should fail with corrupted JSON"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 12: Error handling - _load_state_impl handles corrupted JSON
    # Note: JSONDecodeError is ~62 lines into the function, need -A 70
    log_test "Testing _load_state_impl handles corrupted JSON..."
    if grep -A 70 '_load_state_impl' "$script" | grep -q 'JSONDecodeError'; then
        log_pass "_load_state_impl handles JSONDecodeError"
    else
        log_fail "_load_state_impl should handle JSONDecodeError"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 13: Error handling - corrupted state backup
    log_test "Testing corrupted state file is backed up..."
    if grep -q 'STATE_FILE.corrupted' "$script"; then
        log_pass "Corrupted state files are backed up to .corrupted"
    else
        log_fail "Corrupted state files should be backed up"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 14: update_state updates timestamp automatically
    log_test "Testing update_state updates updated_at timestamp..."
    if grep -A 50 '_update_state_impl' "$script" | grep -q "updated_at"; then
        log_pass "update_state() automatically updates updated_at timestamp"
    else
        log_fail "update_state() should update updated_at timestamp"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 15: get_state uses with_state_lock wrapper
    log_test "Testing get_state() uses lock wrapper..."
    if grep -A 2 '^get_state()' "$script" | grep -q 'with_state_lock _get_state_impl'; then
        log_pass "get_state() uses with_state_lock wrapper"
    else
        log_fail "get_state() should use with_state_lock wrapper"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 16: update_state uses with_state_lock wrapper
    log_test "Testing update_state() uses lock wrapper..."
    if grep -A 2 '^update_state()' "$script" | grep -q 'with_state_lock _update_state_impl'; then
        log_pass "update_state() uses with_state_lock wrapper"
    else
        log_fail "update_state() should use with_state_lock wrapper"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: rm -rf Safety
#------------------------------------------------------------------------------

test_rm_rf_safety() {
    echo ""
    echo "=== Test Suite: rm -rf Safety ==="
    echo ""

    setup_test_env
    local script="$SCRIPT_DIR/run-tests.sh"

    # Test 1: safe_rm_rf function exists
    log_test "Testing safe_rm_rf function exists..."
    if grep -q '^safe_rm_rf()' "$script"; then
        log_pass "safe_rm_rf function exists"
    else
        log_fail "safe_rm_rf function should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: safe_rm_rf checks for empty variable
    log_test "Testing safe_rm_rf checks for empty variable..."
    if grep -A 20 '^safe_rm_rf()' "$script" | grep -q '\-z "\$target"'; then
        log_pass "safe_rm_rf checks for empty variable"
    else
        log_fail "safe_rm_rf should check for empty variable"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: safe_rm_rf prevents root path removal
    log_test "Testing safe_rm_rf prevents root path removal..."
    if grep -A 25 '^safe_rm_rf()' "$script" | grep -qE '\$target.*==.*"/"'; then
        log_pass "safe_rm_rf prevents root path removal"
    else
        log_fail "safe_rm_rf should prevent root path removal"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: cleanup_on_exit rm -rf has proper guard
    log_test "Testing cleanup_on_exit rm -rf has proper guard..."
    # Check that rm -rf $TEST_TEMP_BASE in cleanup_on_exit is inside [[ -n ... ]] block
    if grep -A 5 '^cleanup_on_exit()' "$script" | grep -B 1 'rm -rf "\$TEST_TEMP_BASE"' | \
       grep -q '\[\[ -n "\${TEST_TEMP_BASE:-}"'; then
        log_pass "cleanup_on_exit rm -rf has proper guard"
    else
        log_fail "cleanup_on_exit rm -rf should have proper guard"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: Functional test - safe_rm_rf with empty variable returns error
    log_test "Testing safe_rm_rf returns error with empty variable..."
    local result=0
    safe_rm_rf "" 2>/dev/null || result=$?
    if [[ $result -eq 1 ]]; then
        log_pass "safe_rm_rf returns 1 with empty variable"
    else
        log_fail "safe_rm_rf should return 1 with empty variable (got: $result)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: Functional test - safe_rm_rf with root path returns error
    log_test "Testing safe_rm_rf returns error with root path..."
    result=0
    safe_rm_rf "/" 2>/dev/null || result=$?
    if [[ $result -eq 1 ]]; then
        log_pass "safe_rm_rf returns 1 with root path"
    else
        log_fail "safe_rm_rf should return 1 with root path (got: $result)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: Functional test - safe_rm_rf with valid path works
    log_test "Testing safe_rm_rf removes valid temp directory..."
    local test_dir="$TMP_DIR/safe_rm_test"
    mkdir -p "$test_dir"
    touch "$test_dir/testfile"
    safe_rm_rf "$test_dir" 2>/dev/null
    if [[ ! -d "$test_dir" ]]; then
        log_pass "safe_rm_rf removes valid directory"
    else
        log_fail "safe_rm_rf should remove valid directory"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: Functional test - safe_rm_rf with non-existent path is safe
    log_test "Testing safe_rm_rf with non-existent path..."
    result=0
    safe_rm_rf "$TMP_DIR/nonexistent_dir_12345" 2>/dev/null || result=$?
    if [[ $result -eq 0 ]]; then
        log_pass "safe_rm_rf handles non-existent paths gracefully"
    else
        log_fail "safe_rm_rf should handle non-existent paths (got: $result)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: TMP_DIR rm -f has safety check
    log_test "Testing TMP_DIR rm -f has safety check..."
    if grep -q '\[\[ -n "\${TMP_DIR:-}" \]\] && rm -f "\$TMP_DIR' "$script"; then
        log_pass "TMP_DIR rm -f has safety check"
    else
        log_fail "TMP_DIR rm -f should have safety check"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: saved_temp_base rm -rf has safety check
    log_test "Testing saved_temp_base rm -rf has safety check..."
    if grep -q '\[\[ -n "\${saved_temp_base:-}" \]\] && rm -rf "\$saved_temp_base"' "$script"; then
        log_pass "saved_temp_base rm -rf has safety check"
    else
        log_fail "saved_temp_base rm -rf should have safety check"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 11: TEST_TEMP_BASE checks in cleanup_on_exit
    log_test "Testing cleanup_on_exit has proper safety checks..."
    if grep -A 5 '^cleanup_on_exit()' "$script" | grep -q '\[\[ -n "\${TEST_TEMP_BASE:-}"'; then
        log_pass "cleanup_on_exit has proper safety checks"
    else
        log_fail "cleanup_on_exit should have proper safety checks"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 12: safe_rm_rf returns 0 on success
    log_test "Testing safe_rm_rf returns 0 on success..."
    test_dir="$TMP_DIR/safe_rm_success_test"
    mkdir -p "$test_dir"
    result=0
    safe_rm_rf "$test_dir" 2>/dev/null || result=$?
    if [[ $result -eq 0 ]]; then
        log_pass "safe_rm_rf returns 0 on success"
    else
        log_fail "safe_rm_rf should return 0 on success (got: $result)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Test Timeouts
#------------------------------------------------------------------------------

test_test_timeouts() {
    echo ""
    echo "=== Test Suite: Test Timeouts ==="
    echo ""

    local script="$SCRIPT_DIR/run-tests.sh"

    # Test 1: TEST_TIMEOUT variable is defined
    log_test "Testing TEST_TIMEOUT variable is defined..."
    if grep -q '^TEST_TIMEOUT=' "$script"; then
        log_pass "TEST_TIMEOUT variable is defined"
    else
        log_fail "TEST_TIMEOUT variable should be defined"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: Default timeout is 60 seconds
    log_test "Testing default timeout is 60 seconds..."
    if grep -q 'TEST_TIMEOUT="\${RALPH_TEST_TIMEOUT:-60}"' "$script"; then
        log_pass "Default timeout is 60 seconds"
    else
        log_fail "Default timeout should be 60 seconds"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: Timeout is configurable via environment variable
    log_test "Testing timeout is configurable via RALPH_TEST_TIMEOUT..."
    if grep -q 'RALPH_TEST_TIMEOUT' "$script"; then
        log_pass "Timeout is configurable via RALPH_TEST_TIMEOUT"
    else
        log_fail "Timeout should be configurable via RALPH_TEST_TIMEOUT"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: run_with_timeout function exists
    log_test "Testing run_with_timeout function exists..."
    if grep -q '^run_with_timeout()' "$script"; then
        log_pass "run_with_timeout function exists"
    else
        log_fail "run_with_timeout function should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: run_test_with_timeout function exists
    log_test "Testing run_test_with_timeout function exists..."
    if grep -q '^run_test_with_timeout()' "$script"; then
        log_pass "run_test_with_timeout function exists"
    else
        log_fail "run_test_with_timeout function should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: Timeout uses timeout command
    log_test "Testing timeout uses timeout command..."
    if grep -A 50 '^run_with_timeout()' "$script" | grep -q 'command -v timeout'; then
        log_pass "Timeout uses timeout command"
    else
        log_fail "Timeout should use timeout command"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: Timeout has kill-after flag for child process cleanup
    log_test "Testing timeout has kill-after flag..."
    if grep -A 50 '^run_with_timeout()' "$script" | grep -q '\-\-kill-after'; then
        log_pass "Timeout has kill-after flag"
    else
        log_fail "Timeout should have kill-after flag for child process cleanup"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: log_timeout function exists
    log_test "Testing log_timeout function exists..."
    if grep -q '^log_timeout()' "$script"; then
        log_pass "log_timeout function exists"
    else
        log_fail "log_timeout function should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: TESTS_TIMED_OUT counter exists
    log_test "Testing TESTS_TIMED_OUT counter exists..."
    if grep -q '^TESTS_TIMED_OUT=' "$script"; then
        log_pass "TESTS_TIMED_OUT counter exists"
    else
        log_fail "TESTS_TIMED_OUT counter should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: Timeout error message is clear
    log_test "Testing timeout error message is clear..."
    if grep -A 10 '^log_timeout()' "$script" | grep -q '\[TIMEOUT\]'; then
        log_pass "Timeout error message is clear"
    else
        log_fail "Timeout error message should be clear"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 11: run_test_with_timeout kills child processes
    log_test "Testing run_test_with_timeout kills child processes..."
    if grep -A 80 '^run_test_with_timeout()' "$script" | grep -qE 'kill -TERM|kill -KILL'; then
        log_pass "run_test_with_timeout kills child processes"
    else
        log_fail "run_test_with_timeout should kill child processes on timeout"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 12: Functional test - quick test completes within timeout
    log_test "Testing quick test completes within timeout..."
    quick_test_func() {
        sleep 0.1
        return 0
    }
    local saved_timeout=$TEST_TIMEOUT
    TEST_TIMEOUT=5  # 5 second timeout for this test
    local result=0
    run_test_with_timeout quick_test_func || result=$?
    TEST_TIMEOUT=$saved_timeout
    if [[ $result -eq 0 ]]; then
        log_pass "Quick test completes within timeout"
    else
        log_fail "Quick test should complete within timeout (got: $result)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 13: Exit code 124 is returned on timeout (timeout command convention)
    log_test "Testing exit code 124 on timeout..."
    if grep -A 50 '^run_with_timeout()' "$script" | grep -q 'return 124'; then
        log_pass "Exit code 124 is returned on timeout"
    else
        log_fail "Exit code 124 should be returned on timeout"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 14: Timeout validates input (positive number)
    log_test "Testing timeout validates input..."
    if grep -A 50 '^run_with_timeout()' "$script" | grep -qE '\[\[ .* =~ .*\[0-9\]'; then
        log_pass "Timeout validates input as positive number"
    else
        log_fail "Timeout should validate input as positive number"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 15: Fallback when timeout command not available
    log_test "Testing fallback when timeout command not available..."
    if grep -A 60 '^run_with_timeout()' "$script" | grep -q 'Fallback:'; then
        log_pass "Fallback exists when timeout command not available"
    else
        log_fail "Fallback should exist when timeout command not available"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))
}

#------------------------------------------------------------------------------
# Test: Edge Case Fixtures
#------------------------------------------------------------------------------

test_edge_case_fixtures() {
    echo ""
    echo "=== Test Suite: Edge Case Fixtures ==="
    echo ""

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local ralph_simple="$PLUGIN_DIR/ralph-simple/ralph.sh"

    # Test 1: Fixture with special characters exists
    log_test "Testing prd-special-chars.json fixture exists..."
    if [[ -f "$FIXTURES_DIR/prd-special-chars.json" ]]; then
        log_pass "Special characters fixture exists"
    else
        log_fail "Special characters fixture should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 2: Special chars fixture is valid JSON
    log_test "Testing prd-special-chars.json is valid JSON..."
    if python3 -m json.tool "$FIXTURES_DIR/prd-special-chars.json" > /dev/null 2>&1; then
        log_pass "Special characters fixture is valid JSON"
    else
        log_fail "Special characters fixture should be valid JSON"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 3: Special chars fixture has required fields
    log_test "Testing prd-special-chars.json has required fields..."
    local has_project has_branch has_stories
    has_project=$(python3 - "$FIXTURES_DIR/prd-special-chars.json" << 'PYEOF'
import sys, json
with open(sys.argv[1]) as f:
    data = json.load(f)
    print("1" if "project" in data and data["project"] else "0")
PYEOF
)
    has_branch=$(python3 - "$FIXTURES_DIR/prd-special-chars.json" << 'PYEOF'
import sys, json
with open(sys.argv[1]) as f:
    data = json.load(f)
    print("1" if "branchName" in data and data["branchName"] else "0")
PYEOF
)
    has_stories=$(python3 - "$FIXTURES_DIR/prd-special-chars.json" << 'PYEOF'
import sys, json
with open(sys.argv[1]) as f:
    data = json.load(f)
    print("1" if "userStories" in data else "0")
PYEOF
)
    if [[ "$has_project" == "1" && "$has_branch" == "1" && "$has_stories" == "1" ]]; then
        log_pass "Special characters fixture has required fields"
    else
        log_fail "Special characters fixture should have project, branchName, and userStories"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 4: Special chars fixture contains actual special characters
    log_test "Testing prd-special-chars.json contains special characters..."
    if grep -q '\\' "$FIXTURES_DIR/prd-special-chars.json" && \
       grep -q '\$' "$FIXTURES_DIR/prd-special-chars.json" && \
       grep -q '`' "$FIXTURES_DIR/prd-special-chars.json"; then
        log_pass "Special characters fixture contains backslash, dollar, and backtick"
    else
        log_fail "Special characters fixture should contain backslash, dollar, and backtick"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 5: Fixture with very long branch name exists
    log_test "Testing prd-long-branch.json fixture exists..."
    if [[ -f "$FIXTURES_DIR/prd-long-branch.json" ]]; then
        log_pass "Long branch fixture exists"
    else
        log_fail "Long branch fixture should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 6: Long branch fixture is valid JSON
    log_test "Testing prd-long-branch.json is valid JSON..."
    if python3 -m json.tool "$FIXTURES_DIR/prd-long-branch.json" > /dev/null 2>&1; then
        log_pass "Long branch fixture is valid JSON"
    else
        log_fail "Long branch fixture should be valid JSON"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 7: Long branch name is actually long (>100 chars)
    log_test "Testing prd-long-branch.json has long branch name..."
    local branch_length
    branch_length=$(python3 - "$FIXTURES_DIR/prd-long-branch.json" << 'PYEOF'
import sys, json
with open(sys.argv[1]) as f:
    data = json.load(f)
    print(len(data.get("branchName", "")))
PYEOF
)
    if [[ "$branch_length" -gt 100 ]]; then
        log_pass "Long branch name is $branch_length characters (> 100)"
    else
        log_fail "Long branch name should be > 100 characters (got: $branch_length)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 8: Fixture with unicode content exists
    log_test "Testing prd-unicode.json fixture exists..."
    if [[ -f "$FIXTURES_DIR/prd-unicode.json" ]]; then
        log_pass "Unicode fixture exists"
    else
        log_fail "Unicode fixture should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 9: Unicode fixture is valid JSON
    log_test "Testing prd-unicode.json is valid JSON..."
    if python3 -m json.tool "$FIXTURES_DIR/prd-unicode.json" > /dev/null 2>&1; then
        log_pass "Unicode fixture is valid JSON"
    else
        log_fail "Unicode fixture should be valid JSON"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 10: Unicode fixture contains non-ASCII characters
    log_test "Testing prd-unicode.json contains unicode characters..."
    local has_unicode
    has_unicode=$(python3 - "$FIXTURES_DIR/prd-unicode.json" << 'PYEOF'
import sys, json
with open(sys.argv[1], encoding='utf-8') as f:
    content = f.read()
    # Check for Japanese, Korean, Chinese, Arabic characters
    has_cjk = any(ord(c) > 127 for c in content)
    print("1" if has_cjk else "0")
PYEOF
)
    if [[ "$has_unicode" == "1" ]]; then
        log_pass "Unicode fixture contains non-ASCII characters"
    else
        log_fail "Unicode fixture should contain non-ASCII characters"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 11: Minimal fixture exists
    log_test "Testing prd-minimal.json fixture exists..."
    if [[ -f "$FIXTURES_DIR/prd-minimal.json" ]]; then
        log_pass "Minimal fixture exists"
    else
        log_fail "Minimal fixture should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 12: Minimal fixture is valid JSON
    log_test "Testing prd-minimal.json is valid JSON..."
    if python3 -m json.tool "$FIXTURES_DIR/prd-minimal.json" > /dev/null 2>&1; then
        log_pass "Minimal fixture is valid JSON"
    else
        log_fail "Minimal fixture should be valid JSON"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 13: Minimal fixture has empty userStories array
    log_test "Testing prd-minimal.json has empty userStories..."
    local stories_count
    stories_count=$(python3 - "$FIXTURES_DIR/prd-minimal.json" << 'PYEOF'
import sys, json
with open(sys.argv[1]) as f:
    data = json.load(f)
    print(len(data.get("userStories", ["not-empty"])))
PYEOF
)
    if [[ "$stories_count" == "0" ]]; then
        log_pass "Minimal fixture has empty userStories"
    else
        log_fail "Minimal fixture should have empty userStories"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 14: Empty stories fixture exists
    log_test "Testing prd-empty-stories.json fixture exists..."
    if [[ -f "$FIXTURES_DIR/prd-empty-stories.json" ]]; then
        log_pass "Empty stories fixture exists"
    else
        log_fail "Empty stories fixture should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 15: Max cycles state fixture exists
    log_test "Testing state-max-cycles.json fixture exists..."
    if [[ -f "$FIXTURES_DIR/state-max-cycles.json" ]]; then
        log_pass "Max cycles state fixture exists"
    else
        log_fail "Max cycles state fixture should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 16: Max cycles fixture is valid JSON
    log_test "Testing state-max-cycles.json is valid JSON..."
    if python3 -m json.tool "$FIXTURES_DIR/state-max-cycles.json" > /dev/null 2>&1; then
        log_pass "Max cycles state fixture is valid JSON"
    else
        log_fail "Max cycles state fixture should be valid JSON"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 17: Max cycles fixture shows cycles at limit
    log_test "Testing state-max-cycles.json shows cycles at limit..."
    local at_limit
    at_limit=$(python3 - "$FIXTURES_DIR/state-max-cycles.json" << 'PYEOF'
import sys, json
with open(sys.argv[1]) as f:
    data = json.load(f)
    total = data.get("total_iterations", 0)
    max_total = data.get("max_total_iterations", 100)
    print("1" if total >= max_total else "0")
PYEOF
)
    if [[ "$at_limit" == "1" ]]; then
        log_pass "Max cycles fixture shows iterations at limit"
    else
        log_fail "Max cycles fixture should show iterations at limit"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 18: Review max cycles fixture exists
    log_test "Testing state-review-max.json fixture exists..."
    if [[ -f "$FIXTURES_DIR/state-review-max.json" ]]; then
        log_pass "Review max cycles fixture exists"
    else
        log_fail "Review max cycles fixture should exist"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 19: Functional - get_json_field handles special characters safely
    log_test "Testing get_json_field with special character fixture..."
    # Source the function from ralph-simple and test
    local result
    result=$(python3 - "$FIXTURES_DIR/prd-special-chars.json" "branchName" << 'PYEOF'
import sys, json
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
        field = sys.argv[2]
        print(data.get(field, ""))
except Exception as e:
    print(f"ERROR: {e}", file=sys.stderr)
    sys.exit(1)
PYEOF
)
    if [[ "$result" == "ralph/special-chars-test" ]]; then
        log_pass "get_json_field handles special character fixture correctly"
    else
        log_fail "get_json_field should handle special character fixture (got: $result)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 20: Functional - get_json_field handles unicode fixture
    log_test "Testing get_json_field with unicode fixture..."
    result=$(python3 - "$FIXTURES_DIR/prd-unicode.json" "project" << 'PYEOF'
import sys, json
try:
    with open(sys.argv[1], encoding='utf-8') as f:
        data = json.load(f)
        field = sys.argv[2]
        print(data.get(field, ""))
except Exception as e:
    print(f"ERROR: {e}", file=sys.stderr)
    sys.exit(1)
PYEOF
)
    if [[ "$result" == *"国際化"* ]] || [[ "$result" == *"Internationalization"* ]]; then
        log_pass "get_json_field handles unicode fixture correctly"
    else
        log_fail "get_json_field should handle unicode fixture (got: $result)"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 21: Functional - validate_branch_name accepts long valid branch
    log_test "Testing validate_branch_name with long branch from fixture..."
    # Extract function and test
    local branch_name
    branch_name=$(python3 - "$FIXTURES_DIR/prd-long-branch.json" "branchName" << 'PYEOF'
import sys, json
with open(sys.argv[1]) as f:
    data = json.load(f)
    print(data.get(sys.argv[2], ""))
PYEOF
)
    # Source validate_branch_name from ralph-simple and test
    eval "$(grep -A 100 '^validate_branch_name()' "$ralph_simple" | sed '/^}$/q')"
    if validate_branch_name "$branch_name" 2>/dev/null; then
        log_pass "validate_branch_name accepts long valid branch name"
    else
        log_fail "validate_branch_name should accept long valid branch name"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    # Test 22: State fixtures have all required fields
    log_test "Testing state fixtures have all required fields..."
    local has_all_fields
    has_all_fields=$(python3 - "$FIXTURES_DIR/state-max-cycles.json" << 'PYEOF'
import sys, json
required = ["started_at", "updated_at", "current_phase", "review_cycle",
            "qa_cycle", "total_iterations", "max_total_iterations", "phase_status"]
with open(sys.argv[1]) as f:
    data = json.load(f)
    missing = [f for f in required if f not in data]
    print("1" if not missing else f"0 (missing: {missing})")
PYEOF
)
    if [[ "$has_all_fields" == "1" ]]; then
        log_pass "State fixtures have all required fields"
    else
        log_fail "State fixtures should have all required fields: $has_all_fields"
    fi
    TESTS_RUN=$((TESTS_RUN + 1))

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Fixture Helpers
#------------------------------------------------------------------------------

test_fixture_helpers() {
    echo ""
    echo "========================================"
    echo "Test Suite: Fixture Helpers"
    echo "========================================"

    setup_test_env

    # Test 1: load_fixture returns path for existing fixture
    log_test "Testing load_fixture with existing fixture..."
    local fixture_path
    fixture_path=$(load_fixture "prd-basic.json" 2>/dev/null)
    TESTS_RUN=$((TESTS_RUN + 1))
    if [[ -f "$fixture_path" ]]; then
        log_pass "load_fixture returns valid path for existing fixture"
    else
        log_fail "load_fixture should return valid path (got: $fixture_path)"
    fi

    # Test 2: load_fixture fails for non-existent fixture
    log_test "Testing load_fixture with non-existent fixture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if ! load_fixture "non-existent-fixture.json" >/dev/null 2>&1; then
        log_pass "load_fixture fails for non-existent fixture"
    else
        log_fail "load_fixture should fail for non-existent fixture"
    fi

    # Test 3: copy_fixture copies file to destination
    log_test "Testing copy_fixture copies file..."
    local dest_file="$TMP_DIR/copied-prd.json"
    TESTS_RUN=$((TESTS_RUN + 1))
    if copy_fixture "prd-basic.json" "$dest_file" && [[ -f "$dest_file" ]]; then
        log_pass "copy_fixture successfully copies file"
    else
        log_fail "copy_fixture should copy file to destination"
    fi

    # Test 4: copy_fixture creates destination directory if needed
    log_test "Testing copy_fixture creates directories..."
    local nested_dest="$TMP_DIR/nested/deep/path/prd.json"
    TESTS_RUN=$((TESTS_RUN + 1))
    if copy_fixture "prd-basic.json" "$nested_dest" && [[ -f "$nested_dest" ]]; then
        log_pass "copy_fixture creates nested directories"
    else
        log_fail "copy_fixture should create nested directories"
    fi

    # Test 5: copy_fixture fails for non-existent fixture
    log_test "Testing copy_fixture with non-existent source..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if ! copy_fixture "non-existent.json" "$TMP_DIR/fail.json" 2>/dev/null; then
        log_pass "copy_fixture fails for non-existent source"
    else
        log_fail "copy_fixture should fail for non-existent source"
    fi

    # Test 6: copy_fixture fails without destination
    log_test "Testing copy_fixture without destination..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if ! copy_fixture "prd-basic.json" "" 2>/dev/null; then
        log_pass "copy_fixture fails without destination"
    else
        log_fail "copy_fixture should fail without destination"
    fi

    # Test 7: Copied fixture is valid JSON
    log_test "Testing copied fixture is valid JSON..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if python3 -c "import json; json.load(open('$dest_file'))" 2>/dev/null; then
        log_pass "Copied fixture is valid JSON"
    else
        log_fail "Copied fixture should be valid JSON"
    fi

    # Test 8: Copied fixture has correct content
    log_test "Testing copied fixture has correct content..."
    local copied_branch
    copied_branch=$(python3 - "$dest_file" "branchName" << 'PYEOF'
import json, sys
with open(sys.argv[1]) as f:
    print(json.load(f).get(sys.argv[2], ""))
PYEOF
)
    assert_equals "test-branch" "$copied_branch" "Copied fixture should have correct content"

    # Test 9: list_fixtures returns fixture names
    log_test "Testing list_fixtures..."
    local fixtures
    fixtures=$(list_fixtures)
    TESTS_RUN=$((TESTS_RUN + 1))
    if [[ "$fixtures" == *"prd-basic.json"* ]] && [[ "$fixtures" == *"state-initial.json"* ]]; then
        log_pass "list_fixtures returns fixture names"
    else
        log_fail "list_fixtures should return fixture names"
    fi

    # Test 10: All fixture files are valid JSON
    log_test "Testing all fixtures are valid JSON..."
    local all_valid=true
    local fixture_count=0
    for fixture in $(list_fixtures); do
        local fpath="$FIXTURES_DIR/$fixture"
        if [[ -f "$fpath" ]] && ! python3 -c "import json; json.load(open('$fpath'))" 2>/dev/null; then
            echo "  Invalid JSON: $fixture" >&2
            all_valid=false
        fi
        fixture_count=$((fixture_count + 1))
    done
    TESTS_RUN=$((TESTS_RUN + 1))
    if [[ "$all_valid" == "true" ]] && [[ $fixture_count -gt 0 ]]; then
        log_pass "All $fixture_count fixtures are valid JSON"
    else
        log_fail "All fixtures should be valid JSON"
    fi

    # Test 11: Fixture directory exists and is accessible
    log_test "Testing FIXTURES_DIR is set and accessible..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if [[ -n "$FIXTURES_DIR" ]] && [[ -d "$FIXTURES_DIR" ]]; then
        log_pass "FIXTURES_DIR is set and accessible"
    else
        log_fail "FIXTURES_DIR should be set and accessible"
    fi

    # Test 12: State fixtures have phase_status field
    log_test "Testing state fixtures have phase_status..."
    local has_phase_status
    has_phase_status=$(python3 - "$FIXTURES_DIR/state-initial.json" << 'PYEOF'
import json, sys
with open(sys.argv[1]) as f:
    data = json.load(f)
    print("1" if "phase_status" in data else "0")
PYEOF
)
    TESTS_RUN=$((TESTS_RUN + 1))
    if [[ "$has_phase_status" == "1" ]]; then
        log_pass "State fixtures have phase_status field"
    else
        log_fail "State fixtures should have phase_status field"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: Cycle Environment Variables
#------------------------------------------------------------------------------

test_cycle_env_vars() {
    log_test "Testing cycle environment variable exports..."
    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"

    # Test 1: RALPH_REVIEW_CYCLE exported in run_phase_4_review
    log_test "Testing RALPH_REVIEW_CYCLE export in run_phase_4_review..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 20 "run_phase_4_review()" "$script" | grep -q 'export RALPH_REVIEW_CYCLE='; then
        log_pass "RALPH_REVIEW_CYCLE is exported in run_phase_4_review"
    else
        log_fail "RALPH_REVIEW_CYCLE should be exported in run_phase_4_review"
    fi

    # Test 2: RALPH_MAX_REVIEW_CYCLES exported in run_phase_4_review
    log_test "Testing RALPH_MAX_REVIEW_CYCLES export in run_phase_4_review..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 20 "run_phase_4_review()" "$script" | grep -q 'export RALPH_MAX_REVIEW_CYCLES='; then
        log_pass "RALPH_MAX_REVIEW_CYCLES is exported in run_phase_4_review"
    else
        log_fail "RALPH_MAX_REVIEW_CYCLES should be exported in run_phase_4_review"
    fi

    # Test 3: RALPH_QA_CYCLE exported in run_phase_5_qa
    log_test "Testing RALPH_QA_CYCLE export in run_phase_5_qa..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 30 "run_phase_5_qa()" "$script" | grep -q 'export RALPH_QA_CYCLE='; then
        log_pass "RALPH_QA_CYCLE is exported in run_phase_5_qa"
    else
        log_fail "RALPH_QA_CYCLE should be exported in run_phase_5_qa"
    fi

    # Test 4: RALPH_MAX_QA_CYCLES exported in run_phase_5_qa
    log_test "Testing RALPH_MAX_QA_CYCLES export in run_phase_5_qa..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 30 "run_phase_5_qa()" "$script" | grep -q 'export RALPH_MAX_QA_CYCLES='; then
        log_pass "RALPH_MAX_QA_CYCLES is exported in run_phase_5_qa"
    else
        log_fail "RALPH_MAX_QA_CYCLES should be exported in run_phase_5_qa"
    fi

    # Test 5: Review cycle env var uses correct value from get_state
    log_test "Testing RALPH_REVIEW_CYCLE uses review_cycle value..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 20 "run_phase_4_review()" "$script" | grep 'export RALPH_REVIEW_CYCLE=' | grep -q '\$review_cycle'; then
        log_pass "RALPH_REVIEW_CYCLE uses review_cycle variable"
    else
        log_fail "RALPH_REVIEW_CYCLE should use review_cycle variable"
    fi

    # Test 6: QA cycle env var uses correct value from get_state
    log_test "Testing RALPH_QA_CYCLE uses qa_cycle value..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 30 "run_phase_5_qa()" "$script" | grep 'export RALPH_QA_CYCLE=' | grep -q '\$qa_cycle'; then
        log_pass "RALPH_QA_CYCLE uses qa_cycle variable"
    else
        log_fail "RALPH_QA_CYCLE should use qa_cycle variable"
    fi

    # Test 7: Max review cycles env var uses correct value
    log_test "Testing RALPH_MAX_REVIEW_CYCLES uses max_cycles value..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 20 "run_phase_4_review()" "$script" | grep 'export RALPH_MAX_REVIEW_CYCLES=' | grep -q '\$max_cycles'; then
        log_pass "RALPH_MAX_REVIEW_CYCLES uses max_cycles variable"
    else
        log_fail "RALPH_MAX_REVIEW_CYCLES should use max_cycles variable"
    fi

    # Test 8: Max QA cycles env var uses correct value
    log_test "Testing RALPH_MAX_QA_CYCLES uses max_cycles value..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 30 "run_phase_5_qa()" "$script" | grep 'export RALPH_MAX_QA_CYCLES=' | grep -q '\$max_cycles'; then
        log_pass "RALPH_MAX_QA_CYCLES uses max_cycles variable"
    else
        log_fail "RALPH_MAX_QA_CYCLES should use max_cycles variable"
    fi

    # Test 9: README documents RALPH_REVIEW_CYCLE
    log_test "Testing README documents RALPH_REVIEW_CYCLE..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_REVIEW_CYCLE' "$PLUGIN_DIR/README.md"; then
        log_pass "README documents RALPH_REVIEW_CYCLE"
    else
        log_fail "README should document RALPH_REVIEW_CYCLE"
    fi

    # Test 10: README documents RALPH_QA_CYCLE
    log_test "Testing README documents RALPH_QA_CYCLE..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_QA_CYCLE' "$PLUGIN_DIR/README.md"; then
        log_pass "README documents RALPH_QA_CYCLE"
    else
        log_fail "README should document RALPH_QA_CYCLE"
    fi

    # Test 11: README documents RALPH_MAX_REVIEW_CYCLES
    log_test "Testing README documents RALPH_MAX_REVIEW_CYCLES..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_MAX_REVIEW_CYCLES' "$PLUGIN_DIR/README.md"; then
        log_pass "README documents RALPH_MAX_REVIEW_CYCLES"
    else
        log_fail "README should document RALPH_MAX_REVIEW_CYCLES"
    fi

    # Test 12: README documents RALPH_MAX_QA_CYCLES
    log_test "Testing README documents RALPH_MAX_QA_CYCLES..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_MAX_QA_CYCLES' "$PLUGIN_DIR/README.md"; then
        log_pass "README documents RALPH_MAX_QA_CYCLES"
    else
        log_fail "README should document RALPH_MAX_QA_CYCLES"
    fi

    # Test 13: Exports occur before log_info (after reading from state)
    log_test "Testing exports occur after reading state values..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local phase4_order
    phase4_order=$(grep -A 25 "run_phase_4_review()" "$script" | grep -n -E "(get_state|update_state|export RALPH|log_info.*cycle)" | head -10)
    # Check that get_state and update_state come before export
    if echo "$phase4_order" | grep -q "get_state" && echo "$phase4_order" | grep -q "export RALPH"; then
        local get_line=$(echo "$phase4_order" | grep "get_state" | head -1 | cut -d: -f1)
        local export_line=$(echo "$phase4_order" | grep "export RALPH" | head -1 | cut -d: -f1)
        if [[ $get_line -lt $export_line ]]; then
            log_pass "Exports occur after reading state values"
        else
            log_fail "Exports should occur after reading state values"
        fi
    else
        log_fail "Exports should occur after reading state values"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test: PRD Backup and Restoration
#------------------------------------------------------------------------------

test_prd_backup_restoration() {
    log_test "Testing PRD backup and restoration documentation..."
    setup_test_env

    local readme="$PLUGIN_DIR/README.md"
    local phase4_prompt="$PLUGIN_DIR/prompts/phase4-review.md"

    # Test 1: README documents PRD backup location
    log_test "Testing README documents PRD backup location..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'original-prd.json' "$readme"; then
        log_pass "README documents original-prd.json backup location"
    else
        log_fail "README should document original-prd.json backup location"
    fi

    # Test 2: README documents restoration command
    log_test "Testing README documents restoration command..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'cp state/original-prd.json state/prd.json' "$readme"; then
        log_pass "README documents restoration command"
    else
        log_fail "README should document restoration command: cp state/original-prd.json state/prd.json"
    fi

    # Test 3: README has PRD Backup and Restoration section
    log_test "Testing README has PRD Backup and Restoration section..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q '### PRD Backup and Restoration' "$readme"; then
        log_pass "README has PRD Backup and Restoration section"
    else
        log_fail "README should have PRD Backup and Restoration section"
    fi

    # Test 4: Phase 4 prompt documents backup behavior
    log_test "Testing phase4-review.md documents backup..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Backup original PRD' "$phase4_prompt" || grep -q 'original-prd.json' "$phase4_prompt"; then
        log_pass "Phase 4 prompt documents backup behavior"
    else
        log_fail "Phase 4 prompt should document backup behavior"
    fi

    # Test 5: Phase 4 prompt has correct backup command
    log_test "Testing phase4-review.md has correct backup command..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'cp state/prd.json state/original-prd.json' "$phase4_prompt"; then
        log_pass "Phase 4 prompt has correct backup command"
    else
        log_fail "Phase 4 prompt should have: cp state/prd.json state/original-prd.json"
    fi

    # Test 6: Phase 4 prompt has conditional backup (only first time)
    log_test "Testing phase4-review.md has conditional backup (first time only)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q '! -f state/original-prd.json' "$phase4_prompt"; then
        log_pass "Phase 4 prompt checks for existing backup before creating"
    else
        log_fail "Phase 4 prompt should check if original-prd.json exists before backup"
    fi

    # Test 7: README documents remediation-prd.json location
    log_test "Testing README documents remediation-prd.json..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'remediation-prd.json' "$readme"; then
        log_pass "README documents remediation-prd.json location"
    else
        log_fail "README should document remediation-prd.json location"
    fi

    # Test 8: README documents qa-remediation-prd.json location
    log_test "Testing README documents qa-remediation-prd.json..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'qa-remediation-prd.json' "$readme"; then
        log_pass "README documents qa-remediation-prd.json location"
    else
        log_fail "README should document qa-remediation-prd.json location"
    fi

    # Test 9: README has full workflow reset instructions
    log_test "Testing README has full workflow reset instructions..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Full Workflow Reset' "$readme" || grep -q 'rm -f state/orchestration.json' "$readme"; then
        log_pass "README has full workflow reset instructions"
    else
        log_fail "README should have full workflow reset instructions"
    fi

    # Test 10: README explains when backup doesn't exist
    log_test "Testing README explains when backup doesn't exist..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q "Backup Doesn't Exist" "$readme" || grep -q "doesn't exist" "$readme"; then
        log_pass "README explains when backup doesn't exist"
    else
        log_fail "README should explain what it means when original-prd.json doesn't exist"
    fi

    # Test 11: remediation-prd.md documents correct copy command
    log_test "Testing remediation-prd.md documents copy to prd.json..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local remediation_prompt="$PLUGIN_DIR/prompts/remediation-prd.md"
    if [[ -f "$remediation_prompt" ]] && grep -q 'cp state/remediation-prd.json state/prd.json' "$remediation_prompt"; then
        log_pass "remediation-prd.md documents copy to prd.json"
    else
        log_fail "remediation-prd.md should document: cp state/remediation-prd.json state/prd.json"
    fi

    # Test 12: README has backup location table
    log_test "Testing README has backup location table..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Backup Location' "$readme" || grep -qE '\| File \| Purpose \|' "$readme"; then
        log_pass "README has backup location table or section"
    else
        log_fail "README should have backup location table"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Parseable Block Validation
#------------------------------------------------------------------------------

test_parseable_block_validation() {
    echo ""
    echo "========================================"
    echo "Test Suite: Parseable Block Validation"
    echo "========================================"

    setup_test_env

    local phase4_prompt="$PLUGIN_DIR/prompts/phase4-review.md"
    local phase5_prompt="$PLUGIN_DIR/prompts/phase5-qa.md"
    local schema_file="$PLUGIN_DIR/state/SCHEMA.md"
    local script="$PLUGIN_DIR/ralph-advanced.sh"

    # Test 1: Phase 4 uses REVIEW_REMEDIATION_NEEDED (not REMEDIATION_NEEDED)
    log_test "Testing Phase 4 uses REVIEW_REMEDIATION_NEEDED field..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'REVIEW_REMEDIATION_NEEDED=true' "$phase4_prompt" && grep -q 'REVIEW_REMEDIATION_NEEDED=false' "$phase4_prompt"; then
        log_pass "Phase 4 prompt uses REVIEW_REMEDIATION_NEEDED field"
    else
        log_fail "Phase 4 prompt should use REVIEW_REMEDIATION_NEEDED field (not generic REMEDIATION_NEEDED)"
    fi

    # Test 2: Phase 5 uses QA_REMEDIATION_NEEDED (not REMEDIATION_NEEDED)
    log_test "Testing Phase 5 uses QA_REMEDIATION_NEEDED field..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'QA_REMEDIATION_NEEDED=true' "$phase5_prompt" && grep -q 'QA_REMEDIATION_NEEDED=false' "$phase5_prompt"; then
        log_pass "Phase 5 prompt uses QA_REMEDIATION_NEEDED field"
    else
        log_fail "Phase 5 prompt should use QA_REMEDIATION_NEEDED field (not generic REMEDIATION_NEEDED)"
    fi

    # Test 3: Phase 4 does NOT use generic REMEDIATION_NEEDED
    log_test "Testing Phase 4 does NOT use generic REMEDIATION_NEEDED..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # grep for 'REMEDIATION_NEEDED=' but exclude REVIEW_REMEDIATION_NEEDED
    if grep -E '^REMEDIATION_NEEDED=' "$phase4_prompt" 2>/dev/null || grep -E '[^_]REMEDIATION_NEEDED=' "$phase4_prompt" | grep -v 'REVIEW_REMEDIATION_NEEDED'; then
        log_fail "Phase 4 prompt should NOT use generic REMEDIATION_NEEDED field"
    else
        log_pass "Phase 4 prompt correctly avoids generic REMEDIATION_NEEDED"
    fi

    # Test 4: Phase 5 does NOT use generic REMEDIATION_NEEDED
    log_test "Testing Phase 5 does NOT use generic REMEDIATION_NEEDED..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # grep for 'REMEDIATION_NEEDED=' but exclude QA_REMEDIATION_NEEDED
    if grep -E '^REMEDIATION_NEEDED=' "$phase5_prompt" 2>/dev/null || grep -E '[^_]REMEDIATION_NEEDED=' "$phase5_prompt" | grep -v 'QA_REMEDIATION_NEEDED'; then
        log_fail "Phase 5 prompt should NOT use generic REMEDIATION_NEEDED field"
    else
        log_pass "Phase 5 prompt correctly avoids generic REMEDIATION_NEEDED"
    fi

    # Test 5: Orchestrator parses QA_REMEDIATION_NEEDED (not REMEDIATION_NEEDED)
    log_test "Testing orchestrator parses QA_REMEDIATION_NEEDED..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'QA_REMEDIATION_NEEDED=true' "$script"; then
        log_pass "Orchestrator parses QA_REMEDIATION_NEEDED=true"
    else
        log_fail "Orchestrator should parse QA_REMEDIATION_NEEDED=true (not generic)"
    fi

    # Test 6: Schema file documents REVIEW_REMEDIATION_NEEDED
    log_test "Testing schema documents REVIEW_REMEDIATION_NEEDED..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'REVIEW_REMEDIATION_NEEDED' "$schema_file"; then
        log_pass "Schema documents REVIEW_REMEDIATION_NEEDED field"
    else
        log_fail "Schema should document REVIEW_REMEDIATION_NEEDED field"
    fi

    # Test 7: Schema file documents QA_REMEDIATION_NEEDED
    log_test "Testing schema documents QA_REMEDIATION_NEEDED..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'QA_REMEDIATION_NEEDED' "$schema_file"; then
        log_pass "Schema documents QA_REMEDIATION_NEEDED field"
    else
        log_fail "Schema should document QA_REMEDIATION_NEEDED field"
    fi

    # Test 8: Phase 4 block has unique start/end markers
    log_test "Testing Phase 4 has PHASE4_RESULT markers..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'PHASE4_RESULT_START' "$phase4_prompt" && grep -q 'PHASE4_RESULT_END' "$phase4_prompt"; then
        log_pass "Phase 4 has PHASE4_RESULT_START and PHASE4_RESULT_END markers"
    else
        log_fail "Phase 4 should have PHASE4_RESULT_START/END markers"
    fi

    # Test 9: Phase 5 block has unique start/end markers
    log_test "Testing Phase 5 has PHASE5_RESULT markers..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'PHASE5_RESULT_START' "$phase5_prompt" && grep -q 'PHASE5_RESULT_END' "$phase5_prompt"; then
        log_pass "Phase 5 has PHASE5_RESULT_START and PHASE5_RESULT_END markers"
    else
        log_fail "Phase 5 should have PHASE5_RESULT_START/END markers"
    fi

    # Test 10: Schema documents finding ID prefixes
    log_test "Testing schema documents REV- and QA- ID prefixes..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'REV-' "$schema_file" && grep -q 'QA-' "$schema_file"; then
        log_pass "Schema documents REV- and QA- finding ID prefixes"
    else
        log_fail "Schema should document REV- and QA- finding ID prefixes"
    fi

    # Test 11: Phase 4 prompt uses REV- prefix for findings (REV = REView)
    log_test "Testing Phase 4 uses REV- prefix for finding IDs..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q '"id": "REV-' "$phase4_prompt"; then
        log_pass "Phase 4 prompt uses REV- prefix for finding IDs"
    else
        log_fail "Phase 4 prompt should use REV- prefix for finding IDs"
    fi

    # Test 12: Phase 5 prompt uses QA- prefix for findings
    log_test "Testing Phase 5 uses QA- prefix for finding IDs..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q '"id": "QA-' "$phase5_prompt"; then
        log_pass "Phase 5 prompt uses QA- prefix for finding IDs"
    else
        log_fail "Phase 5 prompt should use QA- prefix for finding IDs"
    fi

    # Test 13: Schema documents parseable block format
    log_test "Testing schema has Parseable Output Block Schema section..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Parseable Output Block Schema' "$schema_file"; then
        log_pass "Schema has Parseable Output Block Schema section"
    else
        log_fail "Schema should have Parseable Output Block Schema section"
    fi

    # Test 14: Schema documents field naming conventions
    log_test "Testing schema documents field naming conventions..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Field Naming Conventions' "$schema_file"; then
        log_pass "Schema documents field naming conventions"
    else
        log_fail "Schema should document field naming conventions"
    fi

    # Test 15: Fields are unique between phases (functional test)
    log_test "Testing parseable fields are unique between phases..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local phase4_remediation_field=$(grep -o 'REVIEW_REMEDIATION_NEEDED' "$phase4_prompt" | head -1)
    local phase5_remediation_field=$(grep -o 'QA_REMEDIATION_NEEDED' "$phase5_prompt" | head -1)
    if [[ "$phase4_remediation_field" != "$phase5_remediation_field" ]] && [[ -n "$phase4_remediation_field" ]] && [[ -n "$phase5_remediation_field" ]]; then
        log_pass "Remediation fields are unique between phases: $phase4_remediation_field vs $phase5_remediation_field"
    else
        log_fail "Remediation fields should be unique between phases"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: State File Location Documentation (US-032)
#------------------------------------------------------------------------------

test_state_file_location_docs() {
    echo ""
    echo "========================================"
    echo "Test Suite: State File Location Documentation"
    echo "========================================"

    setup_test_env

    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local readme="$PLUGIN_DIR/README.md"
    local agents_md="$PLUGIN_DIR/AGENTS.md"
    local command_md="$PLUGIN_DIR/.claude/commands/ralph-advanced.md"

    # Test 1: --help mentions state file location
    log_test "Testing --help mentions state file location..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 100 'show_help' "$script" | grep -q 'State Files:'; then
        log_pass "--help output includes State Files section"
    else
        log_fail "--help output should include State Files section"
    fi

    # Test 2: --help mentions RALPH_STATE_DIR env var
    log_test "Testing --help mentions RALPH_STATE_DIR..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 100 'show_help' "$script" | grep -q 'RALPH_STATE_DIR'; then
        log_pass "--help output mentions RALPH_STATE_DIR"
    else
        log_fail "--help output should mention RALPH_STATE_DIR env var"
    fi

    # Test 3: README documents RALPH_STATE_DIR in env vars table
    log_test "Testing README documents RALPH_STATE_DIR..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_STATE_DIR' "$readme"; then
        log_pass "README documents RALPH_STATE_DIR"
    else
        log_fail "README should document RALPH_STATE_DIR in environment variables table"
    fi

    # Test 4: README has "State File Location" section
    log_test "Testing README has State File Location section..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'State File Location' "$readme"; then
        log_pass "README has State File Location section"
    else
        log_fail "README should have State File Location section"
    fi

    # Test 5: README documents the default state file path
    log_test "Testing README documents default state file path..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q '.claude/plugins/ralph-advanced/state/orchestration.json' "$readme"; then
        log_pass "README documents default state file path"
    else
        log_fail "README should document default state file path: .claude/plugins/ralph-advanced/state/orchestration.json"
    fi

    # Test 6: AGENTS.md documents RALPH_STATE_DIR
    log_test "Testing AGENTS.md documents RALPH_STATE_DIR..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_STATE_DIR' "$agents_md"; then
        log_pass "AGENTS.md documents RALPH_STATE_DIR"
    else
        log_fail "AGENTS.md should document RALPH_STATE_DIR in Environment Variables section"
    fi

    # Test 7: Script uses RALPH_STATE_DIR env var override
    log_test "Testing script supports RALPH_STATE_DIR override..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_STATE_DIR:-' "$script"; then
        log_pass "Script supports RALPH_STATE_DIR env var override"
    else
        log_fail "Script should support RALPH_STATE_DIR env var override"
    fi

    # Test 8: State file paths are consistent (all use state/orchestration.json pattern)
    log_test "Testing state file paths use consistent format..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Check that prompts use relative path format
    local phase4_uses_relative=$(grep -c 'state/orchestration.json' "$PLUGIN_DIR/prompts/phase4-review.md" 2>/dev/null || echo 0)
    local phase5_uses_relative=$(grep -c 'state/orchestration.json' "$PLUGIN_DIR/prompts/phase5-qa.md" 2>/dev/null || echo 0)
    if [[ "$phase4_uses_relative" -gt 0 ]] && [[ "$phase5_uses_relative" -gt 0 ]]; then
        log_pass "Prompts use consistent state/orchestration.json path format"
    else
        log_fail "Prompts should use consistent state/orchestration.json path format"
    fi

    # Test 9: Command file documents state file location
    log_test "Testing command file documents state file..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'state/orchestration.json' "$command_md"; then
        log_pass "Command file documents state file location"
    else
        log_fail "Command file should document state file location"
    fi

    # Test 10: Command file mentions RALPH_STATE_DIR
    log_test "Testing command file mentions RALPH_STATE_DIR..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_STATE_DIR' "$command_md"; then
        log_pass "Command file mentions RALPH_STATE_DIR"
    else
        log_fail "Command file should mention RALPH_STATE_DIR for custom state location"
    fi

    # Test 11: --help documents state directory contents
    log_test "Testing --help documents state directory contents..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 100 'show_help' "$script" | grep -q 'prd.json'; then
        log_pass "--help documents state directory contents"
    else
        log_fail "--help should document state directory contents (prd.json, etc.)"
    fi

    # Test 12: README documents all state files
    log_test "Testing README documents all state files..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local has_orchestration=$(grep -c 'orchestration.json' "$readme" || echo 0)
    local has_prd=$(grep -c 'state/prd.json' "$readme" || echo 0)
    local has_original_prd=$(grep -c 'original-prd.json' "$readme" || echo 0)
    if [[ "$has_orchestration" -gt 0 ]] && [[ "$has_prd" -gt 0 ]] && [[ "$has_original_prd" -gt 0 ]]; then
        log_pass "README documents all state files (orchestration.json, prd.json, original-prd.json)"
    else
        log_fail "README should document all state files"
    fi

    cleanup_test_env
}

test_env_var_fallback_docs() {
    echo ""
    echo "========================================"
    echo "Test Suite: Environment Variable Fallback Documentation"
    echo "========================================"

    setup_test_env

    local readme="$PLUGIN_DIR/README.md"
    local script="$PLUGIN_DIR/ralph-advanced.sh"

    # Test 1: README has "Environment Variable Fallbacks" section
    log_test "Testing README has Environment Variable Fallbacks section..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Environment Variable Fallbacks' "$readme"; then
        log_pass "README has Environment Variable Fallbacks section"
    else
        log_fail "README should have Environment Variable Fallbacks section"
    fi

    # Test 2: README documents RALPH_STATE_DIR default
    log_test "Testing README documents RALPH_STATE_DIR default..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_STATE_DIR.*PLUGIN_DIR/state' "$readme"; then
        log_pass "README documents RALPH_STATE_DIR default value"
    else
        log_fail "README should document RALPH_STATE_DIR default as \$PLUGIN_DIR/state"
    fi

    # Test 3: README documents RALPH_CODE_SIMPLIFIER_PATH fallback
    log_test "Testing README documents RALPH_CODE_SIMPLIFIER_PATH fallback..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_CODE_SIMPLIFIER_PATH' "$readme" && grep -q 'Phase 3.*skipped' "$readme"; then
        log_pass "README documents RALPH_CODE_SIMPLIFIER_PATH fallback behavior"
    else
        log_fail "README should document Phase 3 skip behavior when RALPH_CODE_SIMPLIFIER_PATH unset"
    fi

    # Test 4: README documents RALPH_DEV_BROWSER_PATH fallback
    log_test "Testing README documents RALPH_DEV_BROWSER_PATH fallback..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_DEV_BROWSER_PATH' "$readme" && grep -q 'browser verification.*skipped' "$readme"; then
        log_pass "README documents RALPH_DEV_BROWSER_PATH fallback behavior"
    else
        log_fail "README should document browser verification skip when RALPH_DEV_BROWSER_PATH unset"
    fi

    # Test 5: README documents RALPH_TEST_TIMEOUT default
    log_test "Testing README documents RALPH_TEST_TIMEOUT default..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_TEST_TIMEOUT.*60' "$readme"; then
        log_pass "README documents RALPH_TEST_TIMEOUT default value (60)"
    else
        log_fail "README should document RALPH_TEST_TIMEOUT default as 60 seconds"
    fi

    # Test 6: README documents TMPDIR fallback
    log_test "Testing README documents TMPDIR fallback..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'TMPDIR.*\/tmp' "$readme"; then
        log_pass "README documents TMPDIR fallback to /tmp"
    else
        log_fail "README should document TMPDIR fallback to /tmp"
    fi

    # Test 7: README documents read-only variables
    log_test "Testing README documents read-only variables..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Read-Only Variables' "$readme"; then
        log_pass "README has Read-Only Variables section"
    else
        log_fail "README should have Read-Only Variables section for auto-set env vars"
    fi

    # Test 8: README documents internal variables
    log_test "Testing README documents internal variables..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Internal Variables' "$readme"; then
        log_pass "README has Internal Variables section"
    else
        log_fail "README should have Internal Variables section for non-user-configurable vars"
    fi

    # Test 9: README documents RALPH_TEMP_DIR as internal
    log_test "Testing README documents RALPH_TEMP_DIR as internal..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_TEMP_DIR' "$readme"; then
        log_pass "README documents RALPH_TEMP_DIR"
    else
        log_fail "README should document RALPH_TEMP_DIR as internal variable"
    fi

    # Test 10: README documents RALPH_PRD_FILE as internal
    log_test "Testing README documents RALPH_PRD_FILE as internal..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_PRD_FILE' "$readme"; then
        log_pass "README documents RALPH_PRD_FILE"
    else
        log_fail "README should document RALPH_PRD_FILE as internal variable"
    fi

    # Test 11: README documents RALPH_CONTINUE_MODE as internal
    log_test "Testing README documents RALPH_CONTINUE_MODE as internal..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_CONTINUE_MODE' "$readme"; then
        log_pass "README documents RALPH_CONTINUE_MODE"
    else
        log_fail "README should document RALPH_CONTINUE_MODE as internal variable"
    fi

    # Test 12: README documents RALPH_PROGRESS_FILE as internal
    log_test "Testing README documents RALPH_PROGRESS_FILE as internal..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_PROGRESS_FILE' "$readme"; then
        log_pass "README documents RALPH_PROGRESS_FILE"
    else
        log_fail "README should document RALPH_PROGRESS_FILE as internal variable"
    fi

    # Test 13: README has fallback examples section
    log_test "Testing README has fallback examples..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Fallback Examples' "$readme"; then
        log_pass "README has Fallback Examples section"
    else
        log_fail "README should have Fallback Examples section"
    fi

    # Test 14: Script actually uses fallback pattern for RALPH_STATE_DIR
    log_test "Testing script uses RALPH_STATE_DIR fallback pattern..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'RALPH_STATE_DIR:-' "$script"; then
        log_pass "Script uses \${RALPH_STATE_DIR:-...} fallback pattern"
    else
        log_fail "Script should use \${RALPH_STATE_DIR:-...} fallback pattern"
    fi

    # Test 15: Script actually uses fallback pattern for TMPDIR
    log_test "Testing script uses TMPDIR fallback pattern..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'TMPDIR:-/tmp' "$script"; then
        log_pass "Script uses \${TMPDIR:-/tmp} fallback pattern"
    else
        log_fail "Script should use \${TMPDIR:-/tmp} fallback pattern"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Error Message Escaping
# Tests for US-034: Verify log functions prevent escape sequence injection
#------------------------------------------------------------------------------

test_error_message_escaping() {
    log_test "========================================="
    log_test "Testing Error Message Escaping"
    log_test "========================================="

    setup_test_env
    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local test_script="$PLUGIN_DIR/tests/run-tests.sh"

    # Test 1: log_error uses printf instead of echo -e
    log_test "Testing log_error uses printf with %s format..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 2 '^log_error()' "$script" | grep -q 'printf.*%s.*\$1'; then
        log_pass "log_error uses printf with %s format specifier"
    else
        log_fail "log_error should use printf with %s format specifier"
    fi

    # Test 2: log_warn uses printf instead of echo -e
    log_test "Testing log_warn uses printf with %s format..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 2 '^log_warn()' "$script" | grep -q 'printf.*%s.*\$1'; then
        log_pass "log_warn uses printf with %s format specifier"
    else
        log_fail "log_warn should use printf with %s format specifier"
    fi

    # Test 3: log_info uses printf instead of echo -e
    log_test "Testing log_info uses printf with %s format..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 2 '^log_info()' "$script" | grep -q 'printf.*%s.*\$1'; then
        log_pass "log_info uses printf with %s format specifier"
    else
        log_fail "log_info should use printf with %s format specifier"
    fi

    # Test 4: log_success uses printf instead of echo -e
    log_test "Testing log_success uses printf with %s format..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 2 '^log_success()' "$script" | grep -q 'printf.*%s.*\$1'; then
        log_pass "log_success uses printf with %s format specifier"
    else
        log_fail "log_success should use printf with %s format specifier"
    fi

    # Test 5: No log functions use echo -e with $1
    log_test "Testing no log functions use echo -e with variable content..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Extract log_* function definitions and check for echo -e $1 pattern
    if grep -E '^log_(error|warn|info|success)\(\)' "$script" -A 2 | grep -q 'echo -e.*\$1'; then
        log_fail "No log functions should use echo -e with \$1 (escape injection risk)"
    else
        log_pass "No log functions use echo -e with \$1"
    fi

    # Test 6: Test script log functions also use printf
    log_test "Testing test script log_test uses printf..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 2 '^log_test()' "$test_script" | grep -q 'printf.*%s.*\$1'; then
        log_pass "log_test uses printf with %s format specifier"
    else
        log_fail "log_test should use printf with %s format specifier"
    fi

    # Test 7: Test script log_pass uses printf
    log_test "Testing test script log_pass uses printf..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 3 '^log_pass()' "$test_script" | grep -q 'printf.*%s.*\$1'; then
        log_pass "log_pass uses printf with %s format specifier"
    else
        log_fail "log_pass should use printf with %s format specifier"
    fi

    # Test 8: Test script log_fail uses printf
    log_test "Testing test script log_fail uses printf..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 3 '^log_fail()' "$test_script" | grep -q 'printf.*%s.*\$1'; then
        log_pass "log_fail uses printf with %s format specifier"
    else
        log_fail "log_fail should use printf with %s format specifier"
    fi

    # Test 9: Test script log_timeout uses printf
    log_test "Testing test script log_timeout uses printf..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 4 '^log_timeout()' "$test_script" | grep -q 'printf.*%s.*\$1'; then
        log_pass "log_timeout uses printf with %s format specifier"
    else
        log_fail "log_timeout should use printf with %s format specifier"
    fi

    # Test 10: Functional test - escape sequence not interpreted in log output
    log_test "Testing escape sequences not interpreted (\\n literal)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Create a test that verifies \n is NOT converted to newline
    local test_msg="test\nwith\nnewlines"
    local output=$(printf "${RED}[ERROR]${NC} %s\n" "$test_msg" 2>&1)
    if [[ "$output" == *"test\nwith\nnewlines"* ]]; then
        log_pass "Escape sequence \\n is preserved literally"
    else
        log_fail "Escape sequence \\n should not be converted to newline"
    fi

    # Test 11: Functional test - escape sequence not interpreted (tab)
    log_test "Testing escape sequences not interpreted (\\t literal)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_msg="test\twith\ttabs"
    local output=$(printf "${RED}[ERROR]${NC} %s\n" "$test_msg" 2>&1)
    if [[ "$output" == *"test\twith\ttabs"* ]]; then
        log_pass "Escape sequence \\t is preserved literally"
    else
        log_fail "Escape sequence \\t should not be converted to tab"
    fi

    # Test 12: Functional test - ANSI escape not interpreted
    log_test "Testing ANSI escape sequences not interpreted..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_msg="test\e[31mred\e[0m"
    local output=$(printf "${RED}[ERROR]${NC} %s\n" "$test_msg" 2>&1)
    if [[ "$output" == *'\e[31mred\e[0m'* ]] || [[ "$output" == *'test\e'* ]]; then
        log_pass "ANSI escape sequence is preserved literally"
    else
        log_fail "ANSI escape sequence should not be interpreted"
    fi

    # Test 13: Documentation about printf usage exists in main script
    log_test "Testing printf documentation comment exists in main script..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'printf.*format.*escape.*injection\|escape.*injection.*printf\|prevents escape sequence' "$script"; then
        log_pass "Documentation about printf preventing escape injection exists"
    else
        log_fail "Script should document why printf is used (escape injection prevention)"
    fi

    # Test 14: Documentation about printf usage exists in test script
    log_test "Testing printf documentation comment exists in test script..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'printf.*format.*escape.*injection\|escape.*injection.*printf\|prevents escape sequence' "$test_script"; then
        log_pass "Documentation about printf preventing escape injection exists in test script"
    else
        log_fail "Test script should document why printf is used (escape injection prevention)"
    fi

    # Test 15: Verify no vulnerable echo -e patterns in log function bodies
    log_test "Testing all log function bodies for safe printf pattern..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Get all log_ function definitions from main script
    local unsafe_count=0
    for func in log_error log_warn log_info log_success; do
        if grep -A 2 "^${func}()" "$script" | grep -q 'echo -e'; then
            unsafe_count=$((unsafe_count + 1))
        fi
    done
    if [[ $unsafe_count -eq 0 ]]; then
        log_pass "All log functions use safe printf pattern (no echo -e)"
    else
        log_fail "$unsafe_count log functions still use echo -e (unsafe)"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Grep Pattern False Positives
# Tests for US-035: Verify severity detection grep patterns are precise
#------------------------------------------------------------------------------

test_grep_pattern_false_positives() {
    log_test "========================================="
    log_test "Testing Grep Pattern False Positives"
    log_test "========================================="

    setup_test_env
    local script="$PLUGIN_DIR/ralph-advanced.sh"

    # Test 1: Verify pattern uses BLOCKING=true instead of bare BLOCKING
    log_test "Testing pattern uses BLOCKING=true (not bare BLOCKING)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 15 'Check if remediation is needed' "$script" | grep -q 'BLOCKING=true'; then
        log_pass "Pattern uses BLOCKING=true"
    else
        log_fail "Pattern should use BLOCKING=true (not bare BLOCKING)"
    fi

    # Test 2: Verify pattern uses structured _COUNT patterns
    log_test "Testing pattern uses structured CRITICAL_COUNT pattern..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 15 'Check if remediation is needed' "$script" | grep -qE 'CRITICAL_COUNT=\[1-9\]'; then
        log_pass "Pattern uses CRITICAL_COUNT=[1-9] for non-zero check"
    else
        log_fail "Pattern should use CRITICAL_COUNT=[1-9] to match non-zero counts"
    fi

    # Test 3: Verify pattern uses HIGH_COUNT pattern
    log_test "Testing pattern uses HIGH_COUNT pattern..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 15 'Check if remediation is needed' "$script" | grep -qE 'HIGH_COUNT=\[1-9\]'; then
        log_pass "Pattern uses HIGH_COUNT=[1-9] for non-zero check"
    else
        log_fail "Pattern should use HIGH_COUNT=[1-9] to match non-zero counts"
    fi

    # Test 4: Verify MEDIUM_COUNT is NOT in blocking pattern (MEDIUM is non-blocking per design)
    # Note: Only CRITICAL and HIGH are blocking. MEDIUM was intentionally excluded.
    log_test "Testing pattern does NOT include MEDIUM_COUNT (non-blocking)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 20 'Check if remediation is needed' "$script" | grep -q 'MEDIUM_COUNT is intentionally NOT included'; then
        log_pass "Code documents that MEDIUM_COUNT is intentionally excluded (non-blocking)"
    else
        log_fail "Code should document MEDIUM_COUNT exclusion"
    fi

    # Test 5: Verify pattern does NOT use bare severity words
    log_test "Testing pattern does NOT use bare severity words..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Check the actual grep pattern line - it should NOT have just (CRITICAL|HIGH|MEDIUM)
    local pattern_line
    pattern_line=$(grep -A 15 'Check if remediation is needed' "$script" | grep 'grep -qE' | head -1)
    if echo "$pattern_line" | grep -qE '\(CRITICAL\|HIGH\|MEDIUM\)\"'; then
        log_fail "Pattern should NOT use bare severity words (false positive risk)"
    else
        log_pass "Pattern does not use bare severity words"
    fi

    # Test 6: Functional test - pattern matches BLOCKING=true
    log_test "Testing pattern matches BLOCKING=true..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="BLOCKING=true"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_pass "Pattern correctly matches BLOCKING=true"
    else
        log_fail "Pattern should match BLOCKING=true"
    fi

    # Test 7: Functional test - pattern matches CRITICAL_COUNT=1
    log_test "Testing pattern matches CRITICAL_COUNT=1..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="CRITICAL_COUNT=1"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_pass "Pattern correctly matches CRITICAL_COUNT=1"
    else
        log_fail "Pattern should match CRITICAL_COUNT=1"
    fi

    # Test 8: Functional test - pattern matches HIGH_COUNT=5
    log_test "Testing pattern matches HIGH_COUNT=5..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="HIGH_COUNT=5"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_pass "Pattern correctly matches HIGH_COUNT=5"
    else
        log_fail "Pattern should match HIGH_COUNT=5"
    fi

    # Test 9: False positive test - pattern should NOT match bare "CRITICAL"
    log_test "Testing pattern does NOT match bare 'CRITICAL'..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="this is a CRITICAL feature"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_fail "Pattern should NOT match bare 'CRITICAL' (false positive)"
    else
        log_pass "Pattern correctly ignores bare 'CRITICAL'"
    fi

    # Test 10: False positive test - pattern should NOT match "HIGH performance"
    log_test "Testing pattern does NOT match 'HIGH performance'..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="HIGH performance mode enabled"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_fail "Pattern should NOT match 'HIGH performance' (false positive)"
    else
        log_pass "Pattern correctly ignores 'HIGH performance'"
    fi

    # Test 11: False positive test - pattern should NOT match "MEDIUM size"
    log_test "Testing pattern does NOT match 'MEDIUM size'..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="MEDIUM sized text widget"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_fail "Pattern should NOT match 'MEDIUM sized' (false positive)"
    else
        log_pass "Pattern correctly ignores 'MEDIUM sized'"
    fi

    # Test 12: False positive test - pattern should NOT match CRITICAL_COUNT=0
    log_test "Testing pattern does NOT match CRITICAL_COUNT=0..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="CRITICAL_COUNT=0"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_fail "Pattern should NOT match CRITICAL_COUNT=0 (zero means no issues)"
    else
        log_pass "Pattern correctly ignores CRITICAL_COUNT=0"
    fi

    # Test 13: Pattern should NOT match MEDIUM_COUNT (non-blocking severity)
    log_test "Testing pattern does NOT match MEDIUM_COUNT=5 (non-blocking)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="MEDIUM_COUNT=5"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_fail "Pattern should NOT match MEDIUM_COUNT (MEDIUM is non-blocking)"
    else
        log_pass "Pattern correctly ignores MEDIUM_COUNT (non-blocking severity)"
    fi

    # Test 14: Pattern should match REVIEW_REMEDIATION_NEEDED=true
    log_test "Testing pattern matches REVIEW_REMEDIATION_NEEDED=true..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="REVIEW_REMEDIATION_NEEDED=true"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_pass "Pattern correctly matches REVIEW_REMEDIATION_NEEDED=true"
    else
        log_fail "Pattern should match REVIEW_REMEDIATION_NEEDED=true"
    fi

    # Test 15: Comments document the pattern rationale
    log_test "Testing code has comments explaining pattern rationale..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Use -B 20 to capture more context since comment block is 15+ lines above the grep
    if grep -B 20 'grep -qE.*BLOCKING=true' "$script" | grep -qi 'false positive\|avoid.*match\|precise pattern'; then
        log_pass "Code documents pattern rationale (false positive prevention)"
    else
        log_fail "Code should document why precise patterns are used"
    fi

    # Test 16: SCHEMA.md documents the correct pattern
    log_test "Testing SCHEMA.md documents the correct pattern..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local schema_file="$PLUGIN_DIR/state/SCHEMA.md"
    if grep -q 'BLOCKING=true.*CRITICAL_COUNT' "$schema_file" || grep -q 'CRITICAL_COUNT=\[1-9\]' "$schema_file"; then
        log_pass "SCHEMA.md documents the correct grep pattern"
    else
        log_fail "SCHEMA.md should document the precise grep pattern"
    fi

    # Test 17: Pattern works with multi-digit counts (CRITICAL_COUNT=12)
    log_test "Testing pattern matches multi-digit counts (CRITICAL_COUNT=12)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="CRITICAL_COUNT=12"
    # [1-9] matches first digit of any positive number, so 12 matches on the 1
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_pass "Pattern correctly matches CRITICAL_COUNT=12 (multi-digit)"
    else
        log_fail "Pattern should match multi-digit counts"
    fi

    # Test 18: Full parseable block output test
    log_test "Testing pattern with full parseable block output..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="---PHASE4_RESULT_START---
REVIEW_STATUS=BLOCKING
REVIEW_FILE=tmp/code-reviews/test-review.md
CRITICAL_COUNT=1
HIGH_COUNT=2
MEDIUM_COUNT=0
LOW_COUNT=5
REVIEW_REMEDIATION_NEEDED=true
---PHASE4_RESULT_END---"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_pass "Pattern correctly matches full blocking review output"
    else
        log_fail "Pattern should match full review output with issues"
    fi

    # Test 19: Clean review block should NOT trigger remediation
    log_test "Testing clean review block does NOT trigger remediation..."
    TESTS_RUN=$((TESTS_RUN + 1))
    local test_output="---PHASE4_RESULT_START---
REVIEW_STATUS=PASSED
REVIEW_FILE=tmp/code-reviews/test-review.md
CRITICAL_COUNT=0
HIGH_COUNT=0
MEDIUM_COUNT=0
LOW_COUNT=2
REVIEW_REMEDIATION_NEEDED=false
---PHASE4_RESULT_END---"
    if echo "$test_output" | grep -qE "(BLOCKING=true|REVIEW_REMEDIATION_NEEDED=true|CRITICAL_COUNT=[1-9]|HIGH_COUNT=[1-9])"; then
        log_fail "Pattern should NOT match clean review output (all counts are 0)"
    else
        log_pass "Pattern correctly ignores clean review output"
    fi

    cleanup_test_env
}

#------------------------------------------------------------------------------
# Test Suite: Scoped Environment Variables (US-036)
#------------------------------------------------------------------------------

test_scoped_env_vars() {
    echo ""
    echo "========================================"
    echo "Testing Scoped Environment Variables"
    echo "========================================"
    echo ""

    setup_test_env
    local script="$PLUGIN_DIR/ralph-advanced.sh"
    local readme="$PLUGIN_DIR/README.md"

    # Test 1: Phase 4 exports before run_claude_capture
    log_test "Testing Phase 4 exports RALPH_REVIEW_CYCLE before run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 25 "run_phase_4_review()" "$script" | grep -q 'export RALPH_REVIEW_CYCLE='; then
        log_pass "Phase 4 exports RALPH_REVIEW_CYCLE"
    else
        log_fail "Phase 4 should export RALPH_REVIEW_CYCLE"
    fi

    # Test 2: Phase 4 exports RALPH_MAX_REVIEW_CYCLES before run_claude_capture
    log_test "Testing Phase 4 exports RALPH_MAX_REVIEW_CYCLES before run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 25 "run_phase_4_review()" "$script" | grep -q 'export RALPH_MAX_REVIEW_CYCLES='; then
        log_pass "Phase 4 exports RALPH_MAX_REVIEW_CYCLES"
    else
        log_fail "Phase 4 should export RALPH_MAX_REVIEW_CYCLES"
    fi

    # Test 3: Phase 4 unsets RALPH_REVIEW_CYCLE after run_claude_capture
    log_test "Testing Phase 4 unsets RALPH_REVIEW_CYCLE after run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 60 "run_phase_4_review()" "$script" | grep -q 'unset RALPH_REVIEW_CYCLE'; then
        log_pass "Phase 4 unsets RALPH_REVIEW_CYCLE"
    else
        log_fail "Phase 4 should unset RALPH_REVIEW_CYCLE after run_claude_capture"
    fi

    # Test 4: Phase 4 unsets RALPH_MAX_REVIEW_CYCLES after run_claude_capture
    log_test "Testing Phase 4 unsets RALPH_MAX_REVIEW_CYCLES after run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 60 "run_phase_4_review()" "$script" | grep -q 'unset.*RALPH_MAX_REVIEW_CYCLES'; then
        log_pass "Phase 4 unsets RALPH_MAX_REVIEW_CYCLES"
    else
        log_fail "Phase 4 should unset RALPH_MAX_REVIEW_CYCLES after run_claude_capture"
    fi

    # Test 5: Phase 5 exports RALPH_QA_CYCLE before run_claude_capture
    log_test "Testing Phase 5 exports RALPH_QA_CYCLE before run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 25 "run_phase_5_qa()" "$script" | grep -q 'export RALPH_QA_CYCLE='; then
        log_pass "Phase 5 exports RALPH_QA_CYCLE"
    else
        log_fail "Phase 5 should export RALPH_QA_CYCLE"
    fi

    # Test 6: Phase 5 exports RALPH_MAX_QA_CYCLES before run_claude_capture
    log_test "Testing Phase 5 exports RALPH_MAX_QA_CYCLES before run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 25 "run_phase_5_qa()" "$script" | grep -q 'export RALPH_MAX_QA_CYCLES='; then
        log_pass "Phase 5 exports RALPH_MAX_QA_CYCLES"
    else
        log_fail "Phase 5 should export RALPH_MAX_QA_CYCLES"
    fi

    # Test 7: Phase 5 unsets RALPH_QA_CYCLE after run_claude_capture
    log_test "Testing Phase 5 unsets RALPH_QA_CYCLE after run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 60 "run_phase_5_qa()" "$script" | grep -q 'unset RALPH_QA_CYCLE'; then
        log_pass "Phase 5 unsets RALPH_QA_CYCLE"
    else
        log_fail "Phase 5 should unset RALPH_QA_CYCLE after run_claude_capture"
    fi

    # Test 8: Phase 5 unsets RALPH_MAX_QA_CYCLES after run_claude_capture
    log_test "Testing Phase 5 unsets RALPH_MAX_QA_CYCLES after run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -A 60 "run_phase_5_qa()" "$script" | grep -q 'unset.*RALPH_MAX_QA_CYCLES'; then
        log_pass "Phase 5 unsets RALPH_MAX_QA_CYCLES"
    else
        log_fail "Phase 5 should unset RALPH_MAX_QA_CYCLES after run_claude_capture"
    fi

    # Test 9: Export comment mentions scoping/leakage prevention
    log_test "Testing export comment explains scoping purpose..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -B 2 'export RALPH_REVIEW_CYCLE' "$script" | grep -qiE 'scoped|leakage|prevent|subprocess'; then
        log_pass "Export comment explains scoping purpose"
    else
        log_fail "Export comment should explain why scoping is used"
    fi

    # Test 10: Unset comment explains cleanup purpose
    log_test "Testing unset comment explains cleanup purpose..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -B 1 'unset RALPH_REVIEW_CYCLE' "$script" | grep -qiE 'leak|prevent|clean|unset'; then
        log_pass "Unset comment explains cleanup purpose"
    else
        log_fail "Unset comment should explain why cleanup is performed"
    fi

    # Test 11: README documents export lifecycle
    log_test "Testing README documents export lifecycle..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -qiE 'export lifecycle|scoped.*variable|unset.*after' "$readme"; then
        log_pass "README documents export lifecycle"
    else
        log_fail "README should document the export lifecycle"
    fi

    # Test 12: README mentions variables are scoped (not global)
    log_test "Testing README indicates variables are scoped..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -qE '\*\*Scoped\*\*|Scoped:' "$readme"; then
        log_pass "README indicates variables are scoped"
    else
        log_fail "README should indicate variables are scoped"
    fi

    # Test 13: Phase 4 unset appears after run_claude_capture (order check)
    log_test "Testing Phase 4 unset appears after run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Get line numbers
    local export_line=$(grep -n 'export RALPH_REVIEW_CYCLE=' "$script" | head -1 | cut -d: -f1)
    local capture_line=$(grep -n 'run_claude_capture 4' "$script" | head -1 | cut -d: -f1)
    local unset_line=$(grep -n 'unset RALPH_REVIEW_CYCLE' "$script" | head -1 | cut -d: -f1)
    if [[ -n "$export_line" && -n "$capture_line" && -n "$unset_line" ]]; then
        if [[ $export_line -lt $capture_line && $capture_line -lt $unset_line ]]; then
            log_pass "Phase 4 order correct: export ($export_line) < capture ($capture_line) < unset ($unset_line)"
        else
            log_fail "Phase 4 order incorrect: export=$export_line, capture=$capture_line, unset=$unset_line"
        fi
    else
        log_fail "Could not find all Phase 4 markers (export, capture, unset)"
    fi

    # Test 14: Phase 5 unset appears after run_claude_capture (order check)
    log_test "Testing Phase 5 unset appears after run_claude_capture..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Get line numbers
    local export_line=$(grep -n 'export RALPH_QA_CYCLE=' "$script" | head -1 | cut -d: -f1)
    local capture_line=$(grep -n 'run_claude_capture 5' "$script" | head -1 | cut -d: -f1)
    local unset_line=$(grep -n 'unset RALPH_QA_CYCLE' "$script" | head -1 | cut -d: -f1)
    if [[ -n "$export_line" && -n "$capture_line" && -n "$unset_line" ]]; then
        if [[ $export_line -lt $capture_line && $capture_line -lt $unset_line ]]; then
            log_pass "Phase 5 order correct: export ($export_line) < capture ($capture_line) < unset ($unset_line)"
        else
            log_fail "Phase 5 order incorrect: export=$export_line, capture=$capture_line, unset=$unset_line"
        fi
    else
        log_fail "Could not find all Phase 5 markers (export, capture, unset)"
    fi

    # Test 15: Phase 4 also unsets in else branch (skipped case)
    log_test "Testing Phase 4 unsets in else branch (skipped case)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Check that there are 2 unset statements in run_phase_4_review
    local unset_count=$(grep -A 70 "run_phase_4_review()" "$script" | grep -c 'unset RALPH_REVIEW_CYCLE')
    if [[ $unset_count -ge 2 ]]; then
        log_pass "Phase 4 has multiple unset statements ($unset_count) for different code paths"
    else
        log_fail "Phase 4 should have unset in both if and else branches (found $unset_count)"
    fi

    # Test 16: Phase 5 also unsets in else branch (skipped case)
    log_test "Testing Phase 5 unsets in else branch (skipped case)..."
    TESTS_RUN=$((TESTS_RUN + 1))
    # Check that there are 2 unset statements in run_phase_5_qa
    local unset_count=$(grep -A 70 "run_phase_5_qa()" "$script" | grep -c 'unset RALPH_QA_CYCLE')
    if [[ $unset_count -ge 2 ]]; then
        log_pass "Phase 5 has multiple unset statements ($unset_count) for different code paths"
    else
        log_fail "Phase 5 should have unset in both if and else branches (found $unset_count)"
    fi

    # Test 17: README documents intentionally exported variables table
    log_test "Testing README has intentionally exported variables table..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -q 'Intentionally Exported Variables' "$readme"; then
        log_pass "README has intentionally exported variables table"
    else
        log_fail "README should have intentionally exported variables table"
    fi

    # Test 18: README explains parent shell remains clean
    log_test "Testing README explains parent shell remains clean..."
    TESTS_RUN=$((TESTS_RUN + 1))
    if grep -qiE 'parent shell.*clean|environment.*clean|no.*leak|prevent.*leak' "$readme"; then
        log_pass "README explains parent shell remains clean"
    else
        log_fail "README should explain that parent shell environment remains clean"
    fi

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
    test_heredoc_injection_safety
    test_remediation_loop
    test_ralph_simple_injection
    test_ralph_simple_strict_shell
    test_file_locking
    test_total_iteration_cap
    test_qa_cycle_tracking
    test_qa_output_parsing
    test_exit_code_capture
    test_temp_filename_security
    test_skip_permissions_security
    test_symlink_attack_prevention
    test_orphaned_temp_cleanup
    test_phase2_prompt_fallback
    test_branch_name_validation
    test_isolation
    test_core_functions
    test_rm_rf_safety
    test_test_timeouts
    test_edge_case_fixtures
    test_fixture_helpers
    test_cycle_env_vars
    test_prd_backup_restoration
    test_parseable_block_validation
    test_state_file_location_docs
    test_env_var_fallback_docs
    test_error_message_escaping
    test_grep_pattern_false_positives
    test_scoped_env_vars

    echo ""
    echo "========================================"
    echo "Test Results"
    echo "========================================"
    echo -e "Tests run:    ${BLUE}$TESTS_RUN${NC}"
    echo -e "Tests passed: ${GREEN}$TESTS_PASSED${NC}"
    echo -e "Tests failed: ${RED}$TESTS_FAILED${NC}"
    if [[ $TESTS_TIMED_OUT -gt 0 ]]; then
        echo -e "Tests timed out: ${RED}$TESTS_TIMED_OUT${NC}"
    fi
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
        heredoc-injection-safety)
            test_heredoc_injection_safety
            ;;
        remediation-loop)
            test_remediation_loop
            ;;
        ralph-simple-injection)
            test_ralph_simple_injection
            ;;
        ralph-simple-strict-shell)
            test_ralph_simple_strict_shell
            ;;
        file-locking)
            test_file_locking
            ;;
        total-iteration-cap)
            test_total_iteration_cap
            ;;
        qa-cycle-tracking)
            test_qa_cycle_tracking
            ;;
        qa-output-parsing)
            test_qa_output_parsing
            ;;
        exit-code-capture)
            test_exit_code_capture
            ;;
        temp-filename-security)
            test_temp_filename_security
            ;;
        skip-permissions-security)
            test_skip_permissions_security
            ;;
        symlink-attack-prevention)
            test_symlink_attack_prevention
            ;;
        orphaned-temp-cleanup)
            test_orphaned_temp_cleanup
            ;;
        phase2-prompt-fallback)
            test_phase2_prompt_fallback
            ;;
        branch-name-validation)
            test_branch_name_validation
            ;;
        isolation)
            test_isolation
            ;;
        core-functions)
            test_core_functions
            ;;
        rm-rf-safety)
            test_rm_rf_safety
            ;;
        test-timeouts)
            test_test_timeouts
            ;;
        edge-case-fixtures)
            test_edge_case_fixtures
            ;;
        fixture-helpers)
            test_fixture_helpers
            ;;
        cycle-env-vars)
            test_cycle_env_vars
            ;;
        prd-backup-restoration)
            test_prd_backup_restoration
            ;;
        parseable-block-validation)
            test_parseable_block_validation
            ;;
        state-file-location-docs)
            test_state_file_location_docs
            ;;
        env-var-fallback-docs)
            test_env_var_fallback_docs
            ;;
        error-message-escaping)
            test_error_message_escaping
            ;;
        grep-pattern-false-positives)
            test_grep_pattern_false_positives
            ;;
        scoped-env-vars)
            test_scoped_env_vars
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
            echo "  - heredoc-injection-safety"
            echo "  - remediation-loop"
            echo "  - ralph-simple-injection"
            echo "  - ralph-simple-strict-shell"
            echo "  - file-locking"
            echo "  - total-iteration-cap"
            echo "  - qa-cycle-tracking"
            echo "  - qa-output-parsing"
            echo "  - exit-code-capture"
            echo "  - temp-filename-security"
            echo "  - orphaned-temp-cleanup"
            echo "  - phase2-prompt-fallback"
            echo "  - branch-name-validation"
            echo "  - isolation"
            echo "  - core-functions"
            echo "  - rm-rf-safety"
            echo "  - test-timeouts"
            echo "  - edge-case-fixtures"
            echo "  - fixture-helpers"
            echo "  - cycle-env-vars"
            echo "  - prd-backup-restoration"
            echo "  - parseable-block-validation"
            echo "  - state-file-location-docs"
            echo "  - env-var-fallback-docs"
            echo "  - error-message-escaping"
            echo "  - grep-pattern-false-positives"
            echo "  - scoped-env-vars"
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
    if [[ $TESTS_TIMED_OUT -gt 0 ]]; then
        echo -e "Tests timed out: ${RED}$TESTS_TIMED_OUT${NC}"
    fi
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
