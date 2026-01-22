#!/usr/bin/env bash
#
# ralph-advanced.sh - Main orchestration script for Ralph Advanced plugin
#
# Workflow orchestrator that chains existing tools (Ralph Simple, Code Simplifier,
# Code Review) into an automated development pipeline.
#
# Usage: ./ralph-advanced.sh [OPTIONS] <input-file>
#
# Options:
#   --max-iterations N     Maximum iterations per phase (default: 50)
#   --max-review-cycles N  Maximum code review cycles (default: 5)
#   --max-qa-cycles N      Maximum QA cycles (default: 3)
#   --skip-simplify        Skip Phase 3 (Code Simplifier)
#   --skip-qa              Skip Phase 5 (QA Assessment)
#   --resume               Resume from last saved state
#   -h, --help             Show this help message
#

set -euo pipefail

# Check Bash version (associative arrays require Bash 4+)
if [[ "${BASH_VERSINFO[0]}" -lt 4 ]]; then
    echo "Error: This script requires Bash 4.0 or higher." >&2
    echo "Current version: $BASH_VERSION" >&2
    exit 1
fi

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE_DIR="$SCRIPT_DIR/state"
STATE_FILE="$STATE_DIR/orchestration.json"
PROMPTS_DIR="$SCRIPT_DIR/prompts"

# Cleanup function for error trap
cleanup_on_error() {
    local exit_code=$?
    if [[ $exit_code -ne 0 ]]; then
        log_error "Script exited with error code: $exit_code"
        if [[ -f "$STATE_FILE" ]]; then
            # Update state to reflect failure (use atomic write)
            local timestamp
            timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
            local temp_file
            temp_file=$(mktemp 2>/dev/null || echo "/tmp/ralph-cleanup-$$")
            if python3 - "$STATE_FILE" "$timestamp" "$temp_file" << 'PYEOF' 2>/dev/null
import json
import sys
try:
    state_file = sys.argv[1]
    timestamp = sys.argv[2]
    temp_file = sys.argv[3]
    with open(state_file, 'r') as f:
        state = json.load(f)
    if state.get('phase_status', {}).get(state.get('current_phase', '')) == 'running':
        state['phase_status'][state['current_phase']] = 'failed'
    state['updated_at'] = timestamp
    state['error'] = 'Script terminated unexpectedly'
    with open(temp_file, 'w') as f:
        json.dump(state, f, indent=4)
except:
    sys.exit(1)
PYEOF
            then
                mv "$temp_file" "$STATE_FILE" 2>/dev/null || true
            fi
            rm -f "$temp_file" 2>/dev/null || true
        fi
    fi
}

trap cleanup_on_error EXIT

# Default options
MAX_ITERATIONS=50
MAX_REVIEW_CYCLES=5
MAX_QA_CYCLES=3
SKIP_SIMPLIFY=false
SKIP_QA=false
RESUME=false
INPUT_FILE=""
RESUME_PHASE=""

# Phases (ordered)
PHASES=("prd" "implement" "simplify" "review" "qa")
declare -A PHASE_INDEX=( ["prd"]=0 ["implement"]=1 ["simplify"]=2 ["review"]=3 ["qa"]=4 )

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

#------------------------------------------------------------------------------
# Utility Functions
#------------------------------------------------------------------------------

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

show_help() {
    cat << EOF
Ralph Advanced - Workflow Orchestrator

Usage: $(basename "$0") [OPTIONS] <input-file>

Options:
  --max-iterations N     Maximum iterations per phase (default: 50)
  --max-review-cycles N  Maximum code review cycles (default: 5)
  --max-qa-cycles N      Maximum QA cycles (default: 3)
  --skip-simplify        Skip Phase 3 (Code Simplifier)
  --skip-qa              Skip Phase 5 (QA Assessment)
  --resume               Resume from last saved state
  -h, --help             Show this help message

Phases:
  1. PRD         - Convert input to prd.json via interactive questions
  2. Implement   - Run Ralph Simple loop to implement user stories
  3. Simplify    - Run code-simplifier plugin (optional)
  4. Review      - Run 4-agent code review with remediation loop
  5. QA          - Run QA assessment and verification

Resume:
  When using --resume, the orchestrator:
  - Loads the existing state from state/orchestration.json
  - Determines the resume point based on phase status
  - Continues from where it left off (or retries failed phases)
  - Restores configuration (skip flags, max cycles) from saved state

Example:
  $(basename "$0") feature-idea.md
  $(basename "$0") --skip-simplify --max-review-cycles 3 feature.md
  $(basename "$0") --resume

EOF
}

#------------------------------------------------------------------------------
# Prerequisites Check
#------------------------------------------------------------------------------

check_prerequisites() {
    local warnings=0

    log_info "Checking prerequisites..."

    # Check for claude CLI
    if ! command -v claude &> /dev/null; then
        log_error "claude CLI not found. Please install Claude Code."
        exit 1
    fi

    # Check for git
    if ! command -v git &> /dev/null; then
        log_error "git not found. Please install git."
        exit 1
    fi

    # Check for python3 (required for state management)
    if ! command -v python3 &> /dev/null; then
        log_error "python3 not found. Please install Python 3."
        exit 1
    fi

    # Check if we're in a git repository
    if ! git rev-parse --is-inside-work-tree &> /dev/null; then
        log_error "Not inside a git repository."
        exit 1
    fi

    # Check for code-simplifier plugin (warn if unavailable, don't fail)
    if [[ "$SKIP_SIMPLIFY" == "false" ]]; then
        local simplifier_paths=(
            ".claude/plugins/code-simplifier"
            "$HOME/.claude/plugins/code-simplifier"
        )
        local found_simplifier=false

        for path in "${simplifier_paths[@]}"; do
            if [[ -d "$path" ]]; then
                found_simplifier=true
                break
            fi
        done

        if [[ "$found_simplifier" == "false" ]]; then
            log_warn "code-simplifier plugin not found. Phase 3 will be skipped."
            log_warn "Install from: code-simplifier@claude-plugins-official"
            SKIP_SIMPLIFY=true
            warnings=$((warnings + 1))
        fi
    fi

    # Ensure state directory exists
    mkdir -p "$STATE_DIR"

    if [[ $warnings -gt 0 ]]; then
        log_warn "$warnings warning(s) found during prerequisite check."
    else
        log_success "All prerequisites satisfied."
    fi
}

#------------------------------------------------------------------------------
# State Management
#------------------------------------------------------------------------------

init_state() {
    local input_file="$1"
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    # Use Python for safe JSON construction to prevent injection
    python3 - "$STATE_FILE" "$input_file" "$timestamp" "$MAX_REVIEW_CYCLES" "$MAX_QA_CYCLES" "$SKIP_SIMPLIFY" "$SKIP_QA" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
input_file = sys.argv[2]
timestamp = sys.argv[3]
max_review_cycles = int(sys.argv[4])
max_qa_cycles = int(sys.argv[5])
skip_simplify = sys.argv[6].lower() == "true"
skip_qa = sys.argv[7].lower() == "true"

state = {
    "input_file": input_file,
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
    "max_review_cycles": max_review_cycles,
    "max_qa_cycles": max_qa_cycles,
    "skip_simplify": skip_simplify,
    "skip_qa": skip_qa,
    "feature_branch": None,
    "started_at": timestamp,
    "updated_at": timestamp,
    "completed_at": None,
    "error": None
}

with open(state_file, 'w') as f:
    json.dump(state, f, indent=4)
PYEOF
    log_info "Initialized state file: $STATE_FILE"
}

load_state() {
    if [[ ! -f "$STATE_FILE" ]]; then
        log_error "No state file found. Cannot resume."
        log_error "Start a new run without --resume flag."
        exit 1
    fi

    # Validate JSON syntax and required fields (pass path as argument to avoid injection)
    local validation_result
    validation_result=$(python3 - "$STATE_FILE" << 'PYEOF'
import json
import sys

try:
    state_file = sys.argv[1]
    with open(state_file, 'r') as f:
        state = json.load(f)

    # Check required fields
    required_fields = [
        'input_file', 'current_phase', 'phase_status',
        'review_cycle', 'started_at', 'updated_at'
    ]
    missing = [f for f in required_fields if f not in state]
    if missing:
        print(f"INVALID:Missing fields: {', '.join(missing)}")
        sys.exit(0)

    # Check phase_status has all phases
    required_phases = ['prd', 'implement', 'simplify', 'review', 'qa']
    if 'phase_status' in state:
        missing_phases = [p for p in required_phases if p not in state['phase_status']]
        if missing_phases:
            print(f"INVALID:Missing phase statuses: {', '.join(missing_phases)}")
            sys.exit(0)

    # Check current_phase is valid
    valid_phases = required_phases + ['completed']
    if state.get('current_phase') not in valid_phases:
        print(f"INVALID:Invalid current_phase: {state.get('current_phase')}")
        sys.exit(0)

    print("VALID")
except json.JSONDecodeError as e:
    print(f"INVALID:JSON parse error: {e}")
except Exception as e:
    print(f"INVALID:Unexpected error: {e}")
PYEOF
)

    if [[ "$validation_result" != "VALID" ]]; then
        local error_msg="${validation_result#INVALID:}"
        log_warn "State file is corrupted: $error_msg"
        log_warn "Backing up corrupted state to: $STATE_FILE.corrupted"
        cp "$STATE_FILE" "$STATE_FILE.corrupted"
        rm -f "$STATE_FILE"
        log_error "State has been reset. Please restart without --resume flag."
        exit 1
    fi

    # Restore configuration from state
    SKIP_SIMPLIFY=$(get_state "skip_simplify" 2>/dev/null || echo "false")
    SKIP_QA=$(get_state "skip_qa" 2>/dev/null || echo "false")
    MAX_REVIEW_CYCLES=$(get_state "max_review_cycles" 2>/dev/null || echo "5")
    MAX_QA_CYCLES=$(get_state "max_qa_cycles" 2>/dev/null || echo "3")
    INPUT_FILE=$(get_state "input_file")

    log_info "Loaded state from: $STATE_FILE"
    log_info "  Input file: $INPUT_FILE"
    log_info "  Current phase: $(get_state 'current_phase')"
    log_info "  Review cycle: $(get_state 'review_cycle')"
}

determine_resume_point() {
    local current_phase
    current_phase=$(get_state "current_phase")

    # Check if already completed
    if [[ "$current_phase" == "completed" ]]; then
        log_success "Orchestration already completed."
        log_info "To start a new run, delete $STATE_FILE and run without --resume."
        exit 0
    fi

    local phase_status
    phase_status=$(get_state "phase_status.$current_phase")

    case "$phase_status" in
        "running"|"failed")
            # Retry the current phase
            RESUME_PHASE="$current_phase"
            log_info "Resuming from phase '$current_phase' (status: $phase_status)"
            ;;
        "needs_remediation")
            # Go back to implement phase
            RESUME_PHASE="implement"
            log_info "Phase '$current_phase' needs remediation, resuming from 'implement'"
            ;;
        "completed"|"completed_with_warnings"|"skipped")
            # Move to next phase
            local phase_idx=${PHASE_INDEX[$current_phase]}
            local next_idx=$((phase_idx + 1))
            if [[ $next_idx -ge ${#PHASES[@]} ]]; then
                log_success "All phases completed."
                update_state "current_phase" '"completed"'
                exit 0
            fi
            RESUME_PHASE="${PHASES[$next_idx]}"
            log_info "Phase '$current_phase' completed, resuming from '${PHASES[$next_idx]}'"
            ;;
        "pending")
            # Start this phase
            RESUME_PHASE="$current_phase"
            log_info "Resuming from phase '$current_phase' (not yet started)"
            ;;
        *)
            log_warn "Unknown phase status: $phase_status, restarting from '$current_phase'"
            RESUME_PHASE="$current_phase"
            ;;
    esac
}

update_state() {
    local key="$1"
    local value="$2"
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    # Use atomic write pattern: write to temp file, then mv
    local temp_file
    temp_file=$(mktemp)

    python3 - "$STATE_FILE" "$key" "$value" "$timestamp" "$temp_file" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
key = sys.argv[2]
value_str = sys.argv[3]
timestamp = sys.argv[4]
temp_file = sys.argv[5]

with open(state_file, 'r') as f:
    state = json.load(f)

# Parse value (handles JSON values like "string", true, false, numbers)
try:
    value = json.loads(value_str)
except json.JSONDecodeError:
    value = value_str

# Handle nested keys like "phase_status.prd"
keys = key.split('.')
target = state
for k in keys[:-1]:
    target = target[k]
target[keys[-1]] = value

state['updated_at'] = timestamp

with open(temp_file, 'w') as f:
    json.dump(state, f, indent=4)
PYEOF

    # Atomic move
    mv "$temp_file" "$STATE_FILE"
}

get_state() {
    local key="$1"
    python3 - "$STATE_FILE" "$key" << 'PYEOF'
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
}

#------------------------------------------------------------------------------
# Phase Execution
#------------------------------------------------------------------------------

run_phase() {
    local phase="$1"
    local prompt_file="$PROMPTS_DIR/phase${phase}-${PHASES[$((phase-1))]}.md"

    log_info "Starting Phase $phase: ${PHASES[$((phase-1))]}"

    # Update state
    update_state "current_phase" "\"${PHASES[$((phase-1))]}\""
    update_state "phase_status.${PHASES[$((phase-1))]}" "\"running\""

    # Check if prompt file exists
    if [[ ! -f "$prompt_file" ]]; then
        # For phases without prompts yet, use a placeholder
        log_warn "Prompt file not found: $prompt_file"
        prompt_file=""
    fi

    # Run Claude session for this phase
    local exit_code=0
    if [[ -n "$prompt_file" ]]; then
        if ! claude --dangerously-skip-permissions -p "$(cat "$prompt_file")" 2>&1; then
            exit_code=$?
        fi
    else
        log_warn "Skipping phase $phase - no prompt file available"
    fi

    if [[ $exit_code -eq 0 ]]; then
        update_state "phase_status.${PHASES[$((phase-1))]}" "\"completed\""
        log_success "Phase $phase completed successfully."
    else
        update_state "phase_status.${PHASES[$((phase-1))]}" "\"failed\""
        update_state "error" "\"Phase $phase failed with exit code $exit_code\""
        log_error "Phase $phase failed with exit code $exit_code"
        return $exit_code
    fi
}

run_phase_1_prd() {
    log_info "=== Phase 1: PRD Generation ==="

    update_state "current_phase" '"prd"'
    update_state "phase_status.prd" '"running"'

    local input_file
    input_file=$(get_state "input_file")

    local prompt_file="$PROMPTS_DIR/phase1-prd.md"

    if [[ -f "$prompt_file" ]]; then
        if claude --dangerously-skip-permissions -p "$(cat "$prompt_file")

Input file: $input_file"; then
            update_state "phase_status.prd" '"completed"'
            log_success "Phase 1 (PRD) completed."
        else
            update_state "phase_status.prd" '"failed"'
            log_error "Phase 1 (PRD) failed."
            return 1
        fi
    else
        log_warn "Phase 1 prompt not found: $prompt_file"
        update_state "phase_status.prd" '"skipped"'
    fi
}

run_phase_2_implement() {
    log_info "=== Phase 2: Implementation ==="

    update_state "current_phase" '"implement"'
    update_state "phase_status.implement" '"running"'

    # Run Ralph Simple loop
    local ralph_script="$SCRIPT_DIR/ralph-simple/ralph.sh"

    if [[ -f "$ralph_script" ]]; then
        if bash "$ralph_script" --max-iterations "$MAX_ITERATIONS"; then
            update_state "phase_status.implement" '"completed"'
            log_success "Phase 2 (Implementation) completed."
        else
            update_state "phase_status.implement" '"failed"'
            log_error "Phase 2 (Implementation) failed."
            return 1
        fi
    else
        log_warn "Ralph Simple script not found: $ralph_script"
        # Fall back to prompt-based implementation
        local prompt_file="$PROMPTS_DIR/phase2-implement.md"
        if [[ -f "$prompt_file" ]]; then
            if claude --dangerously-skip-permissions -p "$(cat "$prompt_file")"; then
                update_state "phase_status.implement" '"completed"'
                log_success "Phase 2 (Implementation) completed."
            else
                update_state "phase_status.implement" '"failed"'
                log_error "Phase 2 (Implementation) failed."
                return 1
            fi
        else
            update_state "phase_status.implement" '"skipped"'
            log_warn "Phase 2 skipped - no implementation script found."
        fi
    fi
}

run_phase_3_simplify() {
    log_info "=== Phase 3: Code Simplification ==="

    if [[ "$SKIP_SIMPLIFY" == "true" ]]; then
        log_info "Phase 3 skipped (--skip-simplify flag or code-simplifier unavailable)."
        update_state "phase_status.simplify" '"skipped"'
        return 0
    fi

    update_state "current_phase" '"simplify"'
    update_state "phase_status.simplify" '"running"'

    local prompt_file="$PROMPTS_DIR/phase3-simplify.md"

    if [[ -f "$prompt_file" ]]; then
        if claude --dangerously-skip-permissions -p "$(cat "$prompt_file")"; then
            update_state "phase_status.simplify" '"completed"'
            log_success "Phase 3 (Simplify) completed."
        else
            update_state "phase_status.simplify" '"failed"'
            log_error "Phase 3 (Simplify) failed."
            return 1
        fi
    else
        log_warn "Phase 3 prompt not found: $prompt_file"
        update_state "phase_status.simplify" '"skipped"'
    fi
}

run_phase_4_review() {
    log_info "=== Phase 4: Code Review ==="

    update_state "current_phase" '"review"'
    update_state "phase_status.review" '"running"'

    local review_cycle
    review_cycle=$(get_state "review_cycle")
    review_cycle=$((review_cycle + 1))
    update_state "review_cycle" "$review_cycle"

    local max_cycles
    max_cycles=$(get_state "max_review_cycles")

    log_info "Review cycle $review_cycle of $max_cycles"

    local prompt_file="$PROMPTS_DIR/phase4-review.md"

    if [[ -f "$prompt_file" ]]; then
        local review_output
        review_output=$(claude --dangerously-skip-permissions -p "$(cat "$prompt_file")" 2>&1) || true

        echo "$review_output"

        # Check if remediation is needed (CRITICAL/HIGH/MEDIUM findings)
        if echo "$review_output" | grep -qE "(CRITICAL|HIGH|MEDIUM)"; then
            if [[ $review_cycle -ge $max_cycles ]]; then
                log_warn "Max review cycles ($max_cycles) reached. Proceeding with warnings."
                update_state "phase_status.review" '"completed_with_warnings"'
            else
                log_info "Issues found. Generating remediation PRD and looping back to Phase 2."
                # The phase4-review prompt should handle creating remediation PRD
                # and the orchestrator will loop back to Phase 2
                update_state "phase_status.review" '"needs_remediation"'
                return 2  # Special return code for remediation loop
            fi
        else
            update_state "phase_status.review" '"completed"'
            log_success "Phase 4 (Review) completed - no significant issues found."
        fi
    else
        log_warn "Phase 4 prompt not found: $prompt_file"
        update_state "phase_status.review" '"skipped"'
    fi
}

run_phase_5_qa() {
    log_info "=== Phase 5: QA Assessment ==="

    if [[ "$SKIP_QA" == "true" ]]; then
        log_info "Phase 5 skipped (--skip-qa flag)."
        update_state "phase_status.qa" '"skipped"'
        return 0
    fi

    update_state "current_phase" '"qa"'
    update_state "phase_status.qa" '"running"'

    local prompt_file="$PROMPTS_DIR/phase5-qa.md"

    if [[ -f "$prompt_file" ]]; then
        local qa_output
        qa_output=$(claude --dangerously-skip-permissions -p "$(cat "$prompt_file")" 2>&1) || true

        echo "$qa_output"

        # Check if QA findings need remediation
        if echo "$qa_output" | grep -qE "(QA_FAIL|NEEDS_FIX)"; then
            log_info "QA issues found. Looping back to Phase 2 for fixes."
            update_state "phase_status.qa" '"needs_remediation"'
            return 2  # Special return code for remediation loop
        else
            update_state "phase_status.qa" '"completed"'
            log_success "Phase 5 (QA) completed - all checks passed."
        fi
    else
        log_warn "Phase 5 prompt not found: $prompt_file"
        update_state "phase_status.qa" '"skipped"'
    fi
}

#------------------------------------------------------------------------------
# Main Orchestration Loop
#------------------------------------------------------------------------------

run_orchestration() {
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    log_info "Starting Ralph Advanced orchestration..."
    log_info "Max iterations: $MAX_ITERATIONS"
    log_info "Max review cycles: $MAX_REVIEW_CYCLES"
    log_info "Max QA cycles: $MAX_QA_CYCLES"
    log_info "Skip simplify: $SKIP_SIMPLIFY"
    log_info "Skip QA: $SKIP_QA"

    # Determine starting phase
    local start_phase_idx=0
    if [[ -n "$RESUME_PHASE" ]]; then
        start_phase_idx=${PHASE_INDEX[$RESUME_PHASE]}
        log_info "Resuming from phase: $RESUME_PHASE (index: $start_phase_idx)"
    fi

    # Phase 1: PRD (only if starting from beginning or resuming at prd)
    if [[ $start_phase_idx -le 0 ]]; then
        run_phase_1_prd || return 1
    else
        log_info "Skipping Phase 1 (PRD) - already completed"
    fi

    # Main implementation/review loop
    local continue_loop=true
    local loop_start_phase=$start_phase_idx
    if [[ $loop_start_phase -lt 1 ]]; then
        loop_start_phase=1  # Minimum is implement phase
    fi

    while [[ "$continue_loop" == "true" ]]; do
        # Phase 2: Implementation (if resuming at or before implement)
        if [[ $loop_start_phase -le 1 ]]; then
            run_phase_2_implement || return 1
        else
            log_info "Skipping Phase 2 (Implementation) - already completed"
        fi

        # Phase 3: Simplify (optional, if resuming at or before simplify)
        if [[ $loop_start_phase -le 2 ]]; then
            run_phase_3_simplify || return 1
        else
            log_info "Skipping Phase 3 (Simplify) - already completed"
        fi

        # Phase 4: Review (if resuming at or before review)
        local review_result=0
        if [[ $loop_start_phase -le 3 ]]; then
            run_phase_4_review || review_result=$?
        else
            log_info "Skipping Phase 4 (Review) - already completed"
        fi

        if [[ $review_result -eq 2 ]]; then
            # Remediation needed - loop back to Phase 2
            log_info "Looping back to Phase 2 for remediation..."
            loop_start_phase=1  # Reset to implement phase for next iteration
            continue
        elif [[ $review_result -ne 0 ]]; then
            return 1
        fi

        # Phase 5: QA (optional, if resuming at or before qa)
        local qa_result=0
        if [[ $loop_start_phase -le 4 ]]; then
            run_phase_5_qa || qa_result=$?
        fi

        if [[ $qa_result -eq 2 ]]; then
            # QA issues found - loop back to Phase 2
            log_info "Looping back to Phase 2 for QA fixes..."
            loop_start_phase=1  # Reset to implement phase for next iteration
            continue
        elif [[ $qa_result -ne 0 ]]; then
            return 1
        fi

        # All phases completed successfully
        continue_loop=false
    done

    # Mark completion
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    update_state "current_phase" '"completed"'
    update_state "completed_at" "\"$timestamp\""

    log_success "========================================"
    log_success "Ralph Advanced orchestration complete!"
    log_success "========================================"
    log_info "Branch is ready for PR."
}

#------------------------------------------------------------------------------
# Argument Parsing
#------------------------------------------------------------------------------

parse_args() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            --max-iterations)
                MAX_ITERATIONS="$2"
                shift 2
                ;;
            --max-review-cycles)
                MAX_REVIEW_CYCLES="$2"
                shift 2
                ;;
            --max-qa-cycles)
                MAX_QA_CYCLES="$2"
                shift 2
                ;;
            --skip-simplify)
                SKIP_SIMPLIFY=true
                shift
                ;;
            --skip-qa)
                SKIP_QA=true
                shift
                ;;
            --resume)
                RESUME=true
                shift
                ;;
            -h|--help)
                show_help
                exit 0
                ;;
            -*)
                log_error "Unknown option: $1"
                show_help
                exit 1
                ;;
            *)
                INPUT_FILE="$1"
                shift
                ;;
        esac
    done
}

#------------------------------------------------------------------------------
# Main Entry Point
#------------------------------------------------------------------------------

main() {
    parse_args "$@"

    # Validate input
    if [[ "$RESUME" == "false" && -z "$INPUT_FILE" ]]; then
        log_error "No input file specified."
        show_help
        exit 1
    fi

    if [[ "$RESUME" == "false" && ! -f "$INPUT_FILE" ]]; then
        log_error "Input file not found: $INPUT_FILE"
        exit 1
    fi

    # Check prerequisites
    check_prerequisites

    # Initialize or load state
    if [[ "$RESUME" == "true" ]]; then
        load_state
        determine_resume_point
    else
        init_state "$INPUT_FILE"
    fi

    # Run orchestration
    run_orchestration
}

main "$@"
