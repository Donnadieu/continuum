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
#   --skip-simplify        Skip Phase 3 (Code Simplifier)
#   --skip-qa              Skip Phase 5 (QA Assessment)
#   --resume               Resume from last saved state
#   -h, --help             Show this help message
#

set -euo pipefail

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE_DIR="$SCRIPT_DIR/state"
STATE_FILE="$STATE_DIR/orchestration.json"
PROMPTS_DIR="$SCRIPT_DIR/prompts"

# Default options
MAX_ITERATIONS=50
MAX_REVIEW_CYCLES=5
SKIP_SIMPLIFY=false
SKIP_QA=false
RESUME=false
INPUT_FILE=""

# Phases
PHASES=("prd" "implement" "simplify" "review" "qa")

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
            ((warnings++))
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

    cat > "$STATE_FILE" << EOF
{
    "input_file": "$input_file",
    "current_phase": "prd",
    "phase_status": {
        "prd": "pending",
        "implement": "pending",
        "simplify": "pending",
        "review": "pending",
        "qa": "pending"
    },
    "review_cycle": 0,
    "max_review_cycles": $MAX_REVIEW_CYCLES,
    "skip_simplify": $SKIP_SIMPLIFY,
    "skip_qa": $SKIP_QA,
    "started_at": "$timestamp",
    "updated_at": "$timestamp",
    "completed_at": null,
    "error": null
}
EOF
    log_info "Initialized state file: $STATE_FILE"
}

load_state() {
    if [[ ! -f "$STATE_FILE" ]]; then
        log_error "No state file found. Cannot resume."
        log_error "Start a new run without --resume flag."
        exit 1
    fi

    # Validate JSON
    if ! python3 -c "import json; json.load(open('$STATE_FILE'))" 2>/dev/null; then
        log_error "State file is corrupted. Resetting..."
        rm -f "$STATE_FILE"
        exit 1
    fi

    log_info "Loaded state from: $STATE_FILE"
}

update_state() {
    local key="$1"
    local value="$2"
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    python3 << EOF
import json

with open('$STATE_FILE', 'r') as f:
    state = json.load(f)

# Handle nested keys like "phase_status.prd"
keys = '$key'.split('.')
target = state
for k in keys[:-1]:
    target = target[k]
target[keys[-1]] = $value

state['updated_at'] = '$timestamp'

with open('$STATE_FILE', 'w') as f:
    json.dump(state, f, indent=4)
EOF
}

get_state() {
    local key="$1"
    python3 << EOF
import json

with open('$STATE_FILE', 'r') as f:
    state = json.load(f)

# Handle nested keys
keys = '$key'.split('.')
value = state
for k in keys:
    value = value[k]
print(value)
EOF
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
    log_info "Skip simplify: $SKIP_SIMPLIFY"
    log_info "Skip QA: $SKIP_QA"

    # Phase 1: PRD
    run_phase_1_prd || return 1

    # Main implementation/review loop
    local continue_loop=true
    while [[ "$continue_loop" == "true" ]]; do
        # Phase 2: Implementation
        run_phase_2_implement || return 1

        # Phase 3: Simplify (optional)
        run_phase_3_simplify || return 1

        # Phase 4: Review
        local review_result=0
        run_phase_4_review || review_result=$?

        if [[ $review_result -eq 2 ]]; then
            # Remediation needed - loop back to Phase 2
            log_info "Looping back to Phase 2 for remediation..."
            continue
        elif [[ $review_result -ne 0 ]]; then
            return 1
        fi

        # Phase 5: QA (optional)
        local qa_result=0
        run_phase_5_qa || qa_result=$?

        if [[ $qa_result -eq 2 ]]; then
            # QA issues found - loop back to Phase 2
            log_info "Looping back to Phase 2 for QA fixes..."
            continue
        elif [[ $qa_result -ne 0 ]]; then
            return 1
        fi

        # All phases completed successfully
        continue_loop=false
    done

    # Mark completion
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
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
    else
        init_state "$INPUT_FILE"
    fi

    # Run orchestration
    run_orchestration
}

main "$@"
