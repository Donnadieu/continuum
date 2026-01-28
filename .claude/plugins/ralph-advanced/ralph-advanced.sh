#!/usr/bin/env bash
#
# ralph-advanced.sh - Main orchestration script for Ralph Advanced plugin
#
# Workflow orchestrator that chains existing tools (Ralph Simple, Code Simplifier,
# Code Review) into an automated development pipeline with linear phase execution.
#
# Usage: ./ralph-advanced.sh [OPTIONS] <input-file>
#
# Options:
#   --max-iterations N       Maximum iterations per phase (default: 50)
#   --max-qa-remediations N  Maximum QA remediation attempts (default: 1)
#   --max-review-remediations N  Maximum review remediation attempts (default: 1)
#   --skip-simplify          Skip Phase 3 (Code Simplifier)
#   --skip-qa                Skip Phase 4 (QA Assessment)
#   --resume                 Resume from last saved state
#   -h, --help               Show this help message
#

set -euo pipefail

# Bash 3.2+ compatible (no associative arrays)

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# STATE_DIR can be overridden via environment variable for test isolation
# Tests should set RALPH_STATE_DIR to an isolated temp directory
STATE_DIR="${RALPH_STATE_DIR:-$SCRIPT_DIR/state}"
STATE_FILE="$STATE_DIR/orchestration.json"
LOCK_FILE="$STATE_DIR/.orchestration.lock"
# Lock timeout configurable via environment variable (default: 5 seconds)
# Increase for NFS or slow systems: export RALPH_LOCK_TIMEOUT=15
LOCK_TIMEOUT="${RALPH_LOCK_TIMEOUT:-5}"

# Check if flock is available (not available on macOS by default)
# If flock is unavailable, we use mkdir-based locking as a fallback
if command -v flock >/dev/null 2>&1; then
    FLOCK_AVAILABLE=1
else
    FLOCK_AVAILABLE=0
fi

# Check for timeout command (not available on macOS by default)
# On macOS, gtimeout is available via: brew install coreutils
if command -v timeout >/dev/null 2>&1; then
    TIMEOUT_CMD="timeout"
elif command -v gtimeout >/dev/null 2>&1; then
    TIMEOUT_CMD="gtimeout"
else
    TIMEOUT_CMD=""
fi
# M-7 FIX: Validate LOCK_TIMEOUT is a positive integer
if ! [[ "$LOCK_TIMEOUT" =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: RALPH_LOCK_TIMEOUT must be a positive integer (got: $LOCK_TIMEOUT)" >&2
    exit 1
fi
PROMPTS_DIR="$SCRIPT_DIR/prompts"

# State schema version for forward compatibility and migrations
# Increment when adding new required fields or changing field semantics
# Version 2.0: Added confirm phase, confirm_cycle, confirmed_findings, review_findings_file
# Version 3.0: Added remediation tracking fields, accepted_risks, user_manual_fixes
STATE_SCHEMA_VERSION="3.0"

# Cleanup orphaned temp files from previous runs (e.g., after SIGKILL)
# Called at startup to prevent disk space accumulation
# Configurable via environment variable (default: 24 hours = 86400 seconds)
ORPHAN_MAX_AGE_SECONDS="${RALPH_ORPHAN_MAX_AGE_SECONDS:-86400}"
# M-11 FIX: Validate ORPHAN_MAX_AGE_SECONDS is a positive integer
if ! [[ "$ORPHAN_MAX_AGE_SECONDS" =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: RALPH_ORPHAN_MAX_AGE_SECONDS must be a positive integer (got: $ORPHAN_MAX_AGE_SECONDS)" >&2
    exit 1
fi

cleanup_orphaned_temp_files() {
    local temp_base="${TMPDIR:-/tmp}"
    local current_time
    current_time=$(date +%s)
    local cleaned_count=0

    # Find all ralph-advanced temp directories
    # Use find with -maxdepth 1 to only look in the temp directory itself
    while IFS= read -r -d '' orphan_dir; do
        # Skip if it's our current temp dir (shouldn't exist yet at startup, but safety check)
        if [[ -n "${RALPH_TEMP_DIR:-}" ]] && [[ "$orphan_dir" == "$RALPH_TEMP_DIR" ]]; then
            continue
        fi

        # Get modification time of the directory
        local dir_mtime
        if [[ "$(uname)" == "Darwin" ]]; then
            # macOS: use stat with -f format
            dir_mtime=$(stat -f %m "$orphan_dir" 2>/dev/null) || continue
        else
            # Linux: use stat with -c format
            dir_mtime=$(stat -c %Y "$orphan_dir" 2>/dev/null) || continue
        fi

        # Calculate age in seconds
        local age=$((current_time - dir_mtime))

        # Clean up if older than max age
        if [[ $age -ge $ORPHAN_MAX_AGE_SECONDS ]]; then
            local age_hours=$((age / 3600))
            log_info "Cleaning orphaned temp directory (${age_hours}h old): $orphan_dir"
            if rm -rf "$orphan_dir" 2>/dev/null; then
                cleaned_count=$((cleaned_count + 1))
            else
                log_warn "Failed to remove orphaned directory: $orphan_dir"
            fi
        fi
    done < <(find "$temp_base" -maxdepth 1 -type d -name "ralph-advanced.*" -print0 2>/dev/null)

    if [[ $cleaned_count -gt 0 ]]; then
        log_info "Cleaned $cleaned_count orphaned temp director(y/ies) from previous runs"
    fi
}

# Create secure temporary directory with unpredictable name
# The template ensures uniqueness and the -d flag creates a directory
# Permissions are set to 700 (only owner can access)
RALPH_TEMP_DIR=""
create_secure_temp_dir() {
    if [[ -n "$RALPH_TEMP_DIR" ]] && [[ -d "$RALPH_TEMP_DIR" ]]; then
        return 0  # Already created
    fi

    # Use mktemp with template for unpredictable directory name
    # XXXXXXXXXX provides 10 random characters
    RALPH_TEMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/ralph-advanced.XXXXXXXXXX") || {
        log_error "Failed to create secure temporary directory"
        exit 1
    }

    # Ensure secure permissions (owner only)
    chmod 700 "$RALPH_TEMP_DIR" || {
        log_error "Failed to set permissions on temporary directory"
        rm -rf "$RALPH_TEMP_DIR" 2>/dev/null || true
        exit 1
    }
}

# Create a secure temporary file within the temp directory
# Usage: local temp_file=$(create_secure_temp_file "prefix")
create_secure_temp_file() {
    local prefix="${1:-temp}"

    # Ensure temp directory exists
    create_secure_temp_dir

    # Create temp file with unpredictable name
    local temp_file
    temp_file=$(mktemp "${RALPH_TEMP_DIR}/${prefix}.XXXXXXXXXX") || {
        log_error "Failed to create secure temporary file"
        return 1
    }

    echo "$temp_file"
}

# Mark state as failed on unexpected termination
# Called by cleanup_on_error when exit code is non-zero
# H-2 FIX: Create temp file in STATE_DIR (same filesystem as state file) for atomic mv
mark_state_failed() {
    [[ -f "$STATE_FILE" ]] || return 0

    local timestamp temp_file
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    # Create temp file in same directory as STATE_FILE for atomic mv operation
    temp_file=$(mktemp "${STATE_DIR}/ralph-cleanup.XXXXXXXXXX" 2>/dev/null) || return 0

    python3 - "$STATE_FILE" "$timestamp" "$temp_file" << 'PYEOF' 2>/dev/null && mv "$temp_file" "$STATE_FILE" 2>/dev/null
import json, sys
try:
    with open(sys.argv[1], 'r') as f:
        state = json.load(f)
    if state.get('phase_status', {}).get(state.get('current_phase', '')) == 'running':
        state['phase_status'][state['current_phase']] = 'failed'
    state['updated_at'] = sys.argv[2]
    state['error'] = 'Script terminated unexpectedly'
    with open(sys.argv[3], 'w') as f:
        json.dump(state, f, indent=4)
except Exception: sys.exit(1)
PYEOF
    rm -f "$temp_file" 2>/dev/null || true
}

# Cleanup function for error trap
cleanup_on_error() {
    local exit_code=$?

    # H-7 FIX: Mark state failed WHILE still holding lock to prevent race with new instance
    if [[ $exit_code -ne 0 ]]; then
        log_error "Script exited with error code: $exit_code"
        mark_state_failed
    fi

    # Clean up temp directory before releasing lock
    if [[ -n "${RALPH_TEMP_DIR:-}" ]] && [[ -d "$RALPH_TEMP_DIR" ]]; then
        rm -rf "$RALPH_TEMP_DIR" 2>/dev/null || true
    fi

    # Release lock LAST
    release_lock
}

trap cleanup_on_error EXIT

# Default options
MAX_ITERATIONS=50
MAX_REVIEW_CYCLES=5
MAX_QA_CYCLES=3
MAX_TOTAL_ITERATIONS=20
MAX_QA_REMEDIATIONS=1
MAX_REVIEW_REMEDIATIONS=1
SKIP_SIMPLIFY=false
SKIP_QA=false
SKIP_PERMISSIONS=false
RESUME=false
INPUT_FILE=""
RESUME_PHASE=""

# Phase-specific allowed tools (used when SKIP_PERMISSIONS is false)
# These are the minimum tools needed for each phase to function
PHASE_1_TOOLS="Read,Write,Edit,Glob,Grep,Bash,AskUserQuestion"
PHASE_2_TOOLS="Read,Write,Edit,Glob,Grep,Bash,Task"
PHASE_3_TOOLS="Read,Write,Edit,Glob,Grep,Bash"
PHASE_4_TOOLS="Read,Write,Edit,Glob,Grep,Bash,WebFetch"
PHASE_5_TOOLS="Read,Write,Edit,Glob,Grep,Bash,Task"
PHASE_6_TOOLS="Read,Write,Edit,Glob,Grep,Bash,AskUserQuestion"

# Phases (ordered)
PHASES=("prd" "implement" "simplify" "qa" "review" "confirm")

# Bash 3.2 compatible: function to get phase index (replaces associative array)
get_phase_index() {
    local phase="$1"
    case "$phase" in
        prd)       echo 0 ;;
        implement) echo 1 ;;
        simplify)  echo 2 ;;
        qa)        echo 3 ;;
        review)    echo 4 ;;
        confirm)   echo 5 ;;
        *)         echo -1 ;;
    esac
}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

#------------------------------------------------------------------------------
# Utility Functions
#------------------------------------------------------------------------------

# Note: Using printf with %s for message content prevents escape sequence injection
# and log injection attacks. The color codes are in the format string, user content
# is safely passed as an argument which prevents interpretation of \n, \e, etc.

log_info() {
    printf "${BLUE}[INFO]${NC} %s\n" "$1"
}

log_success() {
    printf "${GREEN}[SUCCESS]${NC} %s\n" "$1"
}

log_warn() {
    printf "${YELLOW}[WARN]${NC} %s\n" "$1"
}

log_error() {
    printf "${RED}[ERROR]${NC} %s\n" "$1" >&2
}

#------------------------------------------------------------------------------
# File Locking Functions
#------------------------------------------------------------------------------

# Acquire exclusive lock on state file with timeout
# Usage: acquire_lock
# Returns: 0 on success, 1 on timeout (another instance running)
# H-4 FIX: Write PID and timestamp atomically after acquiring lock
#
# H-2 FIX NOTE: The PID:timestamp is written AFTER lock acquisition. If the process
# crashes between acquiring the lock and writing the content, the lock file may have
# stale/missing advisory info. This does NOT affect lock correctness - flock is the
# authoritative mechanism. The PID:timestamp is purely for debugging purposes.
acquire_lock() {
    # Ensure lock directory exists
    mkdir -p "$(dirname "$LOCK_FILE")"

    if [[ "$FLOCK_AVAILABLE" -eq 1 ]]; then
        # Create lock file if it doesn't exist
        touch "$LOCK_FILE"

        # Open lock file descriptor 9
        exec 9>"$LOCK_FILE"

        # Try to acquire exclusive lock with timeout
        # flock is the AUTHORITATIVE lock mechanism - all else is advisory
        if flock -x -w "$LOCK_TIMEOUT" 9; then
            # H-4 FIX: Write PID and timestamp to lock file for debugging
            # NOTE: This is ADVISORY ONLY - flock provides the actual lock guarantee
            # Format: PID:TIMESTAMP (e.g., "12345:1706012345")
            local lock_timestamp
            lock_timestamp=$(date +%s)
            echo "$$:$lock_timestamp" > "$LOCK_FILE"
            return 0
        else
            return 1
        fi
    else
        # Fallback: mkdir-based locking for systems without flock (e.g., macOS)
        # mkdir is atomic on POSIX systems
        local lock_dir="${LOCK_FILE}.d"
        local deadline=$(($(date +%s) + LOCK_TIMEOUT))

        while [[ $(date +%s) -lt $deadline ]]; do
            if mkdir "$lock_dir" 2>/dev/null; then
                # Write PID and timestamp for debugging
                local lock_timestamp
                lock_timestamp=$(date +%s)
                echo "$$:$lock_timestamp" > "$LOCK_FILE"
                return 0
            fi
            sleep 0.1 2>/dev/null || sleep 1  # sleep 0.1 may not work on all systems
        done
        return 1
    fi
}

# Release lock (close file descriptor)
# Usage: release_lock
# H-3 FIX: Clear lock file content before releasing to prevent stale PID debugging confusion
release_lock() {
    # Truncate lock file content before releasing (prevents stale PID/timestamp in file)
    # This is advisory cleanup - flock release is what actually unlocks
    : > "$LOCK_FILE" 2>/dev/null || true

    if [[ "$FLOCK_AVAILABLE" -eq 1 ]]; then
        # Close file descriptor 9 if open
        exec 9>&- 2>/dev/null || true
    else
        # Fallback: remove lock directory for mkdir-based locking
        local lock_dir="${LOCK_FILE}.d"
        rmdir "$lock_dir" 2>/dev/null || true
    fi
}

# Check if another instance is running (non-blocking lock check)
# H-1 FIX: Improved stale lock detection with timestamp validation
# Usage: check_instance_running
# Returns: 0 if another instance is running, 1 if not
#
# H-1 FIX NOTE: This function uses flock as the AUTHORITATIVE lock check (line ~297).
# The PID/timestamp parsing and kill -0 check below are PURELY ADVISORY for logging.
# There is a theoretical TOCTOU window between the flock check and kill -0, but:
#   1. The flock result is the ONLY thing that determines the return value for the
#      "lock is held" case (we always return 0 if flock fails to acquire)
#   2. The PID check only affects logging, not the lock decision
#   3. In the rare PID reuse scenario, we might log incorrect info but lock is still correct
# The stale lock detection (kill -0 fails) returns 1 because if the process is dead,
# flock will succeed when we try to acquire, making the lock available.
check_instance_running() {
    if [[ "$FLOCK_AVAILABLE" -eq 1 ]]; then
        # Ensure lock file exists
        if [[ ! -f "$LOCK_FILE" ]]; then
            return 1
        fi

        # H-1 FIX: Use flock as the AUTHORITATIVE lock check
        # The flock syscall is atomic and doesn't have TOCTOU races
        # Try non-blocking exclusive lock
        if flock -xn "$LOCK_FILE" -c "exit 0" 2>/dev/null; then
            return 1  # Lock acquired = no other instance
        fi

        # Lock is held by the kernel - flock failed to acquire
        # IMPORTANT: At this point we KNOW someone holds the lock (flock is authoritative)
        # The PID/timestamp check below is ADVISORY ONLY for debugging/logging purposes
        # We trust flock's atomicity, not our PID check, for the actual lock state
        local lock_content
        lock_content=$(head -1 "$LOCK_FILE" 2>/dev/null)

        # Parse PID:TIMESTAMP format (fallback to old PID-only format)
        # NOTE: This info may be stale or incorrect - it's advisory only
        local lock_pid lock_timestamp
        if [[ "$lock_content" =~ ^([0-9]+):([0-9]+)$ ]]; then
            lock_pid="${BASH_REMATCH[1]}"
            lock_timestamp="${BASH_REMATCH[2]}"
        elif [[ "$lock_content" =~ ^[0-9]+$ ]]; then
            lock_pid="$lock_content"
            lock_timestamp=""
        else
            lock_pid=""
            lock_timestamp=""
        fi

        # ADVISORY CHECK: Try to determine if the lock holder is still alive
        # This does NOT affect lock correctness - only provides diagnostic info
        # There's a TOCTOU window here, but it only affects logging accuracy
        if [[ -n "$lock_pid" ]]; then
            if ! kill -0 "$lock_pid" 2>/dev/null; then
                # Advisory info suggests process is dead - likely stale lock
                # H-1 FIX: Log timestamp info if available for debugging
                if [[ -n "$lock_timestamp" ]]; then
                    local age=$(($(date +%s) - lock_timestamp))
                    log_warn "Stale lock detected (PID $lock_pid dead, lock age: ${age}s)"
                else
                    log_warn "Stale lock detected (PID $lock_pid no longer exists)"
                fi
                # The process holding the flock is dead, so acquire_lock will succeed
                # We return 1 (no valid instance) so caller can proceed to acquire
                return 1
            fi
        fi

        return 0  # Lock held by live process = another instance running
    else
        # Fallback: mkdir-based locking check
        local lock_dir="${LOCK_FILE}.d"
        if [[ ! -d "$lock_dir" ]]; then
            return 1  # No lock directory = no instance running
        fi

        # Check if the lock holder is still alive via PID in lock file
        if [[ -f "$LOCK_FILE" ]]; then
            local lock_content
            lock_content=$(head -1 "$LOCK_FILE" 2>/dev/null)
            local lock_pid
            if [[ "$lock_content" =~ ^([0-9]+):([0-9]+)$ ]]; then
                lock_pid="${BASH_REMATCH[1]}"
            elif [[ "$lock_content" =~ ^[0-9]+$ ]]; then
                lock_pid="$lock_content"
            else
                lock_pid=""
            fi

            if [[ -n "$lock_pid" ]] && ! kill -0 "$lock_pid" 2>/dev/null; then
                # Process is dead - stale lock, clean it up
                log_warn "Stale lock detected (PID $lock_pid no longer exists), cleaning up"
                rmdir "$lock_dir" 2>/dev/null || true
                return 1
            fi
        fi

        return 0  # Lock directory exists and process may be running
    fi
}

# Execute a function while holding the state lock
# Usage: with_state_lock <function_name> [args...]
# Returns: Function's exit code, or 1 if lock acquisition failed
with_state_lock() {
    local func="$1"
    shift

    if ! acquire_lock; then
        log_error "Could not acquire state lock within ${LOCK_TIMEOUT}s."
        log_error "Another Ralph Advanced instance may be running."
        log_error "If no other instance is running, remove: $LOCK_FILE"
        return 1
    fi

    local result=0
    "$func" "$@" || result=$?

    release_lock
    return $result
}

# H-6: Default timeout for Claude invocations (1 hour)
CLAUDE_TIMEOUT="${CLAUDE_TIMEOUT:-3600}"

# Build claude command args for a given phase
# Usage: get_claude_args <phase_number>
# Sets CLAUDE_ARGS array with appropriate permission flags
get_claude_args() {
    local phase="$1"
    local tools_var="PHASE_${phase}_TOOLS"
    local allowed_tools="${!tools_var:-Read,Write,Edit,Glob,Grep,Bash}"

    if [[ "$SKIP_PERMISSIONS" == "true" ]]; then
        CLAUDE_ARGS=(--dangerously-skip-permissions)
    else
        CLAUDE_ARGS=(--allowedTools "$allowed_tools")
    fi
}

# Run claude with appropriate permissions
# Usage: run_claude <phase_number> <prompt_content>
run_claude() {
    local phase="$1"
    local prompt="$2"
    get_claude_args "$phase"
    # Use pipe + --print pattern (same as ralph.sh) for reliable execution
    echo "$prompt" | claude "${CLAUDE_ARGS[@]}" --print 2>&1 | tee /dev/stderr
}

# Run claude with timeout and capture output
# Usage: run_claude_capture <phase_number> <prompt_content>
# Sets CLAUDE_OUTPUT variable and prints to stdout
run_claude_capture() {
    local phase="$1"
    local prompt="$2"
    local exit_code=0

    get_claude_args "$phase"

    if [[ -n "$TIMEOUT_CMD" ]]; then
        # Use timeout/gtimeout command
        CLAUDE_OUTPUT=$("$TIMEOUT_CMD" --signal=TERM "$CLAUDE_TIMEOUT" claude "${CLAUDE_ARGS[@]}" -p "$prompt" 2>&1) || exit_code=$?

        if [[ $exit_code -eq 124 ]]; then
            log_error "Claude timed out after ${CLAUDE_TIMEOUT}s in Phase $phase"
            log_error "Increase timeout with: export CLAUDE_TIMEOUT=7200"
            return 1
        fi
    else
        # Fallback: run without timeout on systems without timeout/gtimeout (e.g., macOS)
        # Note: Install coreutils for timeout support: brew install coreutils
        CLAUDE_OUTPUT=$(claude "${CLAUDE_ARGS[@]}" -p "$prompt" 2>&1) || exit_code=$?
    fi

    echo "$CLAUDE_OUTPUT"
}

# Confirm dangerous operation
# MEDIUM FIX: Check if stdin is a terminal to prevent piped "yes" bypass
confirm_skip_permissions() {
    log_warn "⚠️  WARNING: --skip-permissions bypasses all permission checks!"
    log_warn "This allows Claude to:"
    log_warn "  - Execute ANY shell command without confirmation"
    log_warn "  - Modify ANY file on your system"
    log_warn "  - Make network requests without approval"
    log_warn ""

    # Security check: require interactive terminal for confirmation
    # This prevents bypass via: yes | ./ralph-advanced.sh --skip-permissions
    if [[ ! -t 0 ]]; then
        log_error "Cannot confirm --skip-permissions: stdin is not a terminal"
        log_error "For non-interactive use, consider using --allowedTools (default mode) instead"
        exit 1
    fi

    echo -n -e "${YELLOW}Are you sure you want to proceed? [y/N]: ${NC}"
    read -r response
    case "$response" in
        [yY][eE][sS]|[yY])
            log_info "Permission bypass confirmed by user."
            return 0
            ;;
        *)
            log_error "Aborted by user."
            exit 1
            ;;
    esac
}

show_help() {
    cat << EOF
Ralph Advanced - Workflow Orchestrator

Usage: $(basename "$0") [OPTIONS] <input-file>

Options:
  --max-iterations N       Maximum iterations per phase (default: 50)
  --max-qa-remediations N  Maximum QA remediation attempts in Phase 4 (default: 1)
  --max-review-remediations N  Maximum review remediation attempts in Phase 5 (default: 1)
  --skip-simplify          Skip Phase 3 (Code Simplifier)
  --skip-qa                Skip Phase 4 (QA Assessment)
  --skip-permissions       ⚠️  DANGEROUS: Bypass all permission checks (requires confirmation)
  --resume                 Resume from last saved state
  -h, --help               Show this help message

Security:
  By default, Ralph Advanced uses --allowedTools to restrict Claude to phase-specific
  tools. This ensures Claude can only use the minimum tools needed for each phase.

  The --skip-permissions flag bypasses ALL permission checks. Only use this if:
  - You understand the security implications
  - You trust the input file completely
  - You're running in an isolated environment

  Phase tools (when --skip-permissions is NOT used):
  - Phase 1 (PRD):       Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion
  - Phase 2 (Implement): Read, Write, Edit, Glob, Grep, Bash, Task
  - Phase 3 (Simplify):  Read, Write, Edit, Glob, Grep, Bash
  - Phase 4 (QA):        Read, Write, Edit, Glob, Grep, Bash, WebFetch
  - Phase 5 (Review):    Read, Write, Edit, Glob, Grep, Bash, Task
  - Phase 6 (Confirm):   Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion

Phases (linear execution, no automatic remediation loops):
  1. PRD         - Convert input to prd.json via interactive questions
  2. Implement   - Run Ralph Simple loop to implement user stories
  3. Simplify    - Run code-simplifier plugin (optional)
  4. QA          - Run QA assessment and save findings for Phase 6
  5. Review      - Run 4-agent code review and save findings for Phase 6
  6. Confirm     - User confirmation of findings with targeted fixes

Resume:
  When using --resume, the orchestrator:
  - Loads the existing state from state/orchestration.json
  - Determines the resume point based on phase status
  - Continues from where it left off (or retries failed phases)
  - Restores configuration (skip flags) from saved state

State Files:
  State file location: \$PLUGIN_DIR/state/orchestration.json
  Where \$PLUGIN_DIR is the directory containing ralph-advanced.sh

  Override state directory with RALPH_STATE_DIR environment variable:
    export RALPH_STATE_DIR=/path/to/custom/state
    $(basename "\$0") feature.md

  State directory contents:
    orchestration.json      - Workflow state (phases, timestamps)
    prd.json                - Active PRD
    qa-findings.json        - QA findings for Phase 6
    review-findings.json    - Review findings for Phase 6
    targeted-fix-prd.json   - User-confirmed fixes PRD

Example:
  $(basename "$0") feature-idea.md
  $(basename "$0") --skip-simplify feature.md
  $(basename "$0") --resume
  $(basename "$0") --skip-permissions feature.md  # ⚠️  Requires confirmation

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
            "${RALPH_CODE_SIMPLIFIER_PATH:-}"
            ".claude/plugins/code-simplifier"
            "$HOME/.claude/plugins/code-simplifier"
            "$HOME/.claude/plugins/cache/claude-plugins-official/code-simplifier/1.0.0"
            ".claude/skills/code-simplifier"
            "$HOME/.claude/skills/code-simplifier"
        )
        local found_simplifier=false

        for path in "${simplifier_paths[@]}"; do
            if [[ -n "$path" && -d "$path" ]]; then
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

# Internal init_state implementation (called with lock held)
_init_state_impl() {
    local input_file="$1"
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    # Use Python for safe JSON construction to prevent injection
    # H-8 FIX: Add schema_version for forward compatibility
    python3 - "$STATE_FILE" "$input_file" "$timestamp" "$MAX_REVIEW_CYCLES" "$MAX_QA_CYCLES" "$MAX_TOTAL_ITERATIONS" "$SKIP_SIMPLIFY" "$SKIP_QA" "$STATE_SCHEMA_VERSION" "$MAX_QA_REMEDIATIONS" "$MAX_REVIEW_REMEDIATIONS" << 'PYEOF'
import json
import sys

state_file = sys.argv[1]
input_file = sys.argv[2]
timestamp = sys.argv[3]
max_review_cycles = int(sys.argv[4])
max_qa_cycles = int(sys.argv[5])
max_total_iterations = int(sys.argv[6])
skip_simplify = sys.argv[7].lower() == "true"
skip_qa = sys.argv[8].lower() == "true"
schema_version = sys.argv[9]
max_qa_remediations = int(sys.argv[10])
max_review_remediations = int(sys.argv[11])

state = {
    "schema_version": schema_version,
    "input_file": input_file,
    "current_phase": "prd",
    "phase_status": {
        "prd": "pending",
        "implement": "pending",
        "simplify": "pending",
        "qa": "pending",
        "review": "pending",
        "confirm": "pending"
    },
    "review_cycle": 0,
    "qa_cycle": 0,
    "confirm_cycle": 0,
    "total_iterations": 0,
    "max_review_cycles": max_review_cycles,
    "max_qa_cycles": max_qa_cycles,
    "max_total_iterations": max_total_iterations,
    "skip_simplify": skip_simplify,
    "skip_qa": skip_qa,
    "feature_branch": None,
    "confirmed_findings": [],
    "qa_findings_file": None,
    "review_findings_file": None,
    "qa_remediation_attempt": 0,
    "review_remediation_attempt": 0,
    "max_qa_remediations": max_qa_remediations,
    "max_review_remediations": max_review_remediations,
    "qa_findings_resolved": 0,
    "qa_findings_total": 0,
    "review_findings_resolved": 0,
    "review_findings_total": 0,
    "accepted_risks": [],
    "user_manual_fixes": [],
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

init_state() {
    with_state_lock _init_state_impl "$@"
}

# Internal load_state implementation (called with lock held)
_load_state_impl() {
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
    # Schema 2.0: Added 'confirm' phase, new phase order is qa before review
    required_phases = ['prd', 'implement', 'simplify', 'qa', 'review', 'confirm']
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

    # MEDIUM FIX: Validate schema_version for forward compatibility
    # Warn if schema_version is missing (older state files) or newer than expected
    schema_version = state.get('schema_version')
    if schema_version is None:
        # Old state file without version - emit warning but continue
        print("WARNING:State file has no schema_version (pre-1.0 format)")
        sys.exit(0)

    # Check for major version incompatibility (e.g., 4.0 vs 3.0)
    try:
        current_major = int(schema_version.split('.')[0])
        expected_major = 3  # Current expected major version (schema 3.0)
        if current_major > expected_major:
            print(f"INVALID:State schema version {schema_version} is newer than supported (3.x)")
            sys.exit(0)
    except (ValueError, IndexError):
        print(f"WARNING:Invalid schema_version format: {schema_version}")
        sys.exit(0)

    print("VALID")
except json.JSONDecodeError as e:
    print(f"INVALID:JSON parse error: {e}")
except Exception as e:
    print(f"INVALID:Unexpected error: {e}")
PYEOF
)

    # Handle validation result: VALID (ok), WARNING:* (log but continue), INVALID:* (fail)
    if [[ "$validation_result" == "VALID" ]]; then
        : # Valid state, continue
    elif [[ "$validation_result" == WARNING:* ]]; then
        # Warning is non-fatal - log it and continue with the state
        local warning_msg="${validation_result#WARNING:}"
        log_warn "State file warning: $warning_msg"
        log_warn "Continuing with existing state (may need migration later)"
    else
        # Invalid state - must backup and fail
        local error_msg="${validation_result#INVALID:}"
        log_warn "State file is corrupted: $error_msg"

        # H-9 FIX: Use timestamped backups to preserve history of corruption events
        # Previous approach: $STATE_FILE.corrupted (overwritten on each corruption)
        # New approach: $STATE_FILE.corrupted.{timestamp} (preserves all backups)
        local backup_timestamp
        backup_timestamp=$(date +%Y%m%d_%H%M%S)
        local backup_file="$STATE_FILE.corrupted.$backup_timestamp"
        log_warn "Backing up corrupted state to: $backup_file"
        cp "$STATE_FILE" "$backup_file"

        rm -f "$STATE_FILE"
        log_error "State has been reset. Please restart without --resume flag."
        log_info "Corrupted state backup: $backup_file"
        exit 1
    fi

    # Restore configuration from state (use internal get to avoid nested locking)
    SKIP_SIMPLIFY=$(_get_state_impl "skip_simplify" 2>/dev/null || echo "false")
    SKIP_QA=$(_get_state_impl "skip_qa" 2>/dev/null || echo "false")
    MAX_REVIEW_CYCLES=$(_get_state_impl "max_review_cycles" 2>/dev/null || echo "5")
    MAX_QA_CYCLES=$(_get_state_impl "max_qa_cycles" 2>/dev/null || echo "3")
    MAX_TOTAL_ITERATIONS=$(_get_state_impl "max_total_iterations" 2>/dev/null || echo "20")
    INPUT_FILE=$(_get_state_impl "input_file")

    log_info "Loaded state from: $STATE_FILE"
    log_info "  Input file: $INPUT_FILE"
    log_info "  Current phase: $(_get_state_impl 'current_phase')"
    log_info "  Review cycle: $(_get_state_impl 'review_cycle')"
    log_info "  Total iterations: $(_get_state_impl 'total_iterations' 2>/dev/null || echo '0')"
}

load_state() {
    with_state_lock _load_state_impl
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
        "completed"|"completed_with_warnings"|"completed_with_findings"|"skipped")
            # Move to next phase
            local phase_idx
            phase_idx=$(get_phase_index "$current_phase")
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

# Internal update_state implementation (called with lock held)
_update_state_impl() {
    local key="$1"
    local value="$2"
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    # H-2 FIX: Use atomic write pattern with temp file in SAME directory as target
    # This ensures mv is a true atomic rename (same filesystem requirement)
    # Creating temp in TMPDIR would fail atomicity if TMPDIR is a different mount
    local temp_file
    temp_file=$(mktemp "${STATE_DIR}/orchestration.tmp.XXXXXXXXXX") || {
        log_error "Failed to create temp file for state update"
        return 1
    }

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

update_state() {
    with_state_lock _update_state_impl "$@"
}

# Internal get_state implementation (called with lock held or for internal use)
_get_state_impl() {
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

get_state() {
    with_state_lock _get_state_impl "$@"
}

#------------------------------------------------------------------------------
# Phase Execution
#
# Return codes for phase functions:
#   0 = Phase completed successfully
#   1 = Phase failed (error condition)
#   2 = Phase requires remediation (loop back to Phase 2)
#
# Exit code capture patterns:
#   CORRECT: cmd || exit_code=$?       - captures non-zero exit codes
#   CORRECT: cmd; exit_code=$?         - captures any exit code immediately
#   WRONG:   if ! cmd; then exit_code=$?  - $? is always 0 in 'then' block
#------------------------------------------------------------------------------

run_phase_1_prd() {
    log_info "=== Phase 1: PRD Generation ==="

    update_state "current_phase" '"prd"'
    update_state "phase_status.prd" '"running"'

    # Check if PRD already exists (resume scenario)
    # Note: prd.json is in ralph-simple directory relative to SCRIPT_DIR
    local prd_path="$SCRIPT_DIR/ralph-simple/prd.json"
    if [[ -f "$prd_path" ]]; then
        if python3 -c "import json; json.load(open('$prd_path'))" 2>/dev/null; then
            log_info "PRD already exists at $prd_path"
            update_state "phase_status.prd" '"completed"'
            return 0
        fi
    fi

    local prompt_file="$PROMPTS_DIR/phase1-prd.md"
    if [[ ! -f "$prompt_file" ]]; then
        log_warn "Phase 1 prompt not found: $prompt_file"
        update_state "phase_status.prd" '"skipped"'
        return 0
    fi

    local input_file
    input_file=$(get_state "input_file")
    local full_prompt="$(cat "$prompt_file")

Input file: $input_file"

    local max_rounds=20
    local first_round=true
    local user_answer=""

    for round in $(seq 1 $max_rounds); do
        log_info "PRD Generation - Round $round of $max_rounds"

        get_claude_args 1
        local output
        local exit_code=0

        if [[ "$first_round" == "true" ]]; then
            # First round: send initial prompt with --print (hidden from user)
            output=$(claude "${CLAUDE_ARGS[@]}" --print "$full_prompt" 2>&1) || exit_code=$?
            first_round=false
        else
            # Subsequent rounds: continue with user's answer using --continue --print
            output=$(claude "${CLAUDE_ARGS[@]}" --continue --print "$user_answer" 2>&1) || exit_code=$?
        fi

        # Check for Claude errors
        if [[ $exit_code -ne 0 ]]; then
            log_error "Claude command failed with exit code: $exit_code"
            log_error "Output: $output"
            update_state "phase_status.prd" '"failed"'
            return 1
        fi

        # Check if PRD was created
        if [[ -f "$prd_path" ]]; then
            if python3 -c "import json; json.load(open('$prd_path'))" 2>/dev/null; then
                update_state "phase_status.prd" '"completed"'
                log_success "Phase 1 (PRD) completed."
                echo ""
                echo "========================================"
                echo "PRD Created Successfully"
                echo "========================================"
                # Show PRD summary
                python3 - "$prd_path" << 'PYEOF'
import json
import sys
try:
    with open(sys.argv[1], 'r') as f:
        prd = json.load(f)
    print(f"Project: {prd.get('project', 'N/A')}")
    print(f"Branch: {prd.get('branchName', 'N/A')}")
    stories = prd.get('userStories', [])
    print(f"User Stories: {len(stories)}")
    for story in stories:
        print(f"  - {story.get('id', '?')}: {story.get('title', 'Untitled')}")
except Exception as e:
    print(f"Could not parse PRD: {e}")
PYEOF
                return 0
            fi
        fi

        # Show Claude's output (questions) to user
        echo ""
        echo "========================================"
        echo "Claude asks:"
        echo "========================================"
        echo "$output"
        echo "========================================"
        echo ""

        # Prompt user for answer
        echo -n "Your answer (or press Enter if PRD should be complete): "
        read -r user_answer

        # If user just presses Enter, check PRD one more time and exit or continue
        if [[ -z "$user_answer" ]]; then
            if [[ -f "$prd_path" ]]; then
                if python3 -c "import json; json.load(open('$prd_path'))" 2>/dev/null; then
                    update_state "phase_status.prd" '"completed"'
                    log_success "Phase 1 (PRD) completed."
                    return 0
                fi
            fi
            log_warn "PRD was not created yet. Please provide more input or type 'quit' to exit."
            echo -n "Your answer: "
            read -r user_answer
            if [[ "$user_answer" == "quit" || "$user_answer" == "exit" ]]; then
                log_error "User exited Phase 1 before PRD was created."
                update_state "phase_status.prd" '"failed"'
                return 1
            fi
        fi
    done

    # Final check after max rounds
    if [[ -f "$prd_path" ]]; then
        if python3 -c "import json; json.load(open('$prd_path'))" 2>/dev/null; then
            update_state "phase_status.prd" '"completed"'
            log_success "Phase 1 (PRD) completed."
            return 0
        fi
    fi

    update_state "phase_status.prd" '"failed"'
    log_error "PRD was not created after $max_rounds rounds"
    return 1
}

run_phase_2_implement() {
    log_info "=== Phase 2: Implementation ==="

    update_state "current_phase" '"implement"'
    update_state "phase_status.implement" '"running"'

    # Run Ralph Simple loop
    # Path configurable via RALPH_SIMPLE_PATH for non-standard installations
    local ralph_script="${RALPH_SIMPLE_PATH:-$SCRIPT_DIR/ralph-simple/ralph.sh}"

    if [[ -f "$ralph_script" ]]; then
        # Pass skip-permissions flag to ralph-simple via environment variable
        local -a ralph_args=("--max-iterations" "$MAX_ITERATIONS")
        local token_file=""
        if [[ "$SKIP_PERMISSIONS" == "true" ]]; then
            export RALPH_SKIP_PERMISSIONS="true"
            export RALPH_ORCHESTRATOR_PID="$$"
            # H-1 FIX: Create cryptographic token file that only orchestrator can create
            # This prevents bypass via environment variable spoofing
            token_file=$(create_secure_temp_file)
            local token
            token=$(head -c 32 /dev/urandom | base64 | tr -d '/+=' | head -c 32)
            echo "$token" > "$token_file"
            chmod 600 "$token_file"
            export RALPH_AUTH_TOKEN_FILE="$token_file"
            export RALPH_AUTH_TOKEN="$token"
        else
            export RALPH_SKIP_PERMISSIONS="false"
        fi
        local ralph_result=0
        if bash "$ralph_script" "${ralph_args[@]}"; then
            ralph_result=0
        else
            ralph_result=$?
        fi
        # Clean up token file if created
        if [[ -n "$token_file" && -f "$token_file" ]]; then
            rm -f "$token_file"
        fi
        unset RALPH_AUTH_TOKEN_FILE RALPH_AUTH_TOKEN
        if [[ $ralph_result -eq 0 ]]; then
            update_state "phase_status.implement" '"completed"'
            log_success "Phase 2 (Implementation) completed."
        else
            update_state "phase_status.implement" '"failed"'
            log_error "Phase 2 (Implementation) failed."
            return 1
        fi
    else
        log_warn "Ralph Simple script not found: $ralph_script"
        log_info "Falling back to prompt-based implementation..."

        # Fall back to prompt-based implementation
        local prompt_file="$PROMPTS_DIR/phase2-implement.md"
        local prompt_content=""

        if [[ -f "$prompt_file" ]]; then
            log_info "Using prompt file: $prompt_file"
            prompt_content=$(cat "$prompt_file")
        else
            # Explicit warning about missing prompt file
            log_warn "Phase 2 prompt file not found: $prompt_file"
            log_info "Using inline default prompt as fallback..."

            # Inline default prompt for Phase 2 implementation
            # This ensures the workflow doesn't silently skip implementation
            prompt_content="# Phase 2: Implementation (Inline Fallback)

You are executing Phase 2 of the Ralph Advanced workflow.

## Your Task

1. Read the PRD at \`.claude/plugins/ralph-advanced/ralph-simple/prd.json\`
2. Read progress at \`.claude/plugins/ralph-advanced/ralph-simple/progress.txt\` (check Codebase Patterns first)
3. Verify you're on the correct branch from PRD \`branchName\`
4. Find the highest priority user story where \`passes: false\`
5. Implement that single user story
6. Run quality checks (typecheck, lint, test)
7. Commit: \`git commit -m 'feat: [Story ID] - Story Title'\`
8. Update PRD: set \`passes: true\` for completed story
9. Append progress to \`.claude/plugins/ralph-advanced/ralph-simple/progress.txt\`
10. Repeat until ALL stories have \`passes: true\`

## Important

- Work on ONE story at a time
- Run quality checks before committing
- Keep changes focused and minimal
- Follow existing code patterns

## Stop Condition

When ALL stories have \`passes: true\`, output:
\`\`\`
<promise>COMPLETE</promise>
\`\`\`"
        fi

        if run_claude 2 "$prompt_content"; then
            update_state "phase_status.implement" '"completed"'
            log_success "Phase 2 (Implementation) completed."
        else
            update_state "phase_status.implement" '"failed"'
            log_error "Phase 2 (Implementation) failed."
            return 1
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
        if run_claude 3 "$(cat "$prompt_file")"; then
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

run_phase_5_review() {
    log_info "=== Phase 5: Code Review ==="

    update_state "current_phase" '"review"'
    update_state "phase_status.review" '"running"'

    # Increment review cycle counter
    local review_cycle
    review_cycle=$(get_state "review_cycle")
    review_cycle=$((review_cycle + 1))
    update_state "review_cycle" "$review_cycle"

    # Export CODE_REVIEW_PARSEABLE to get structured output from /code-review
    export CODE_REVIEW_PARSEABLE="true"

    log_info "Review cycle $review_cycle"

    local prompt_file="$PROMPTS_DIR/phase5-review.md"

    if [[ -f "$prompt_file" ]]; then
        local review_output
        run_claude_capture 5 "$(cat "$prompt_file")"
        review_output="$CLAUDE_OUTPUT"

        # Unset exported variables to prevent leakage to other processes
        unset CODE_REVIEW_PARSEABLE

        # Check for review findings and save to state
        # Phase 5 outputs REVIEW_STATUS=FINDINGS when issues found (saved to state/review-findings.json)
        # Phase 5 outputs REVIEW_STATUS=CLEAN when no issues found
        if echo "$review_output" | grep -qE "REVIEW_STATUS=FINDINGS"; then
            log_info "Review findings saved to state. Proceeding to Phase 6 (Confirmation)."
            # Record the findings file path in state for Phase 6
            update_state "review_findings_file" '"state/review-findings.json"'
            update_state "phase_status.review" '"completed_with_findings"'
            log_success "Phase 5 (Review) completed - findings recorded for Phase 6."
        else
            # REVIEW_STATUS=CLEAN or no issues found
            update_state "phase_status.review" '"completed"'
            log_success "Phase 5 (Review) completed - no issues found."
        fi
    else
        # Unset exported variables even when skipped
        unset CODE_REVIEW_PARSEABLE
        log_warn "Phase 5 prompt not found: $prompt_file"
        update_state "phase_status.review" '"skipped"'
    fi

    return 0
}

run_qa_fix() {
    # Fix failing tests based on qa-findings.json
    log_info "=== QA Fix: Fixing failing tests ==="

    local findings_file="$STATE_DIR/qa-findings.json"
    if [[ ! -f "$findings_file" ]]; then
        log_error "No qa-findings.json found"
        return 1
    fi

    # Build fix prompt with findings
    local fix_prompt="# QA Fix: Repair Failing Tests

You are fixing test failures identified in Phase 4 QA. Your job is to fix the failing tests so they pass.

## Findings

$(cat "$findings_file")

## Instructions

1. Read the failing test files identified in the findings
2. Understand why each test is failing (root cause analysis in findings)
3. Fix the tests to match the current implementation
4. Run tests to verify fixes work
5. **MUST COMMIT**: Use \`/commit\` to commit the fixes (message: 'fix: Repair failing tests from QA cycle')

## Important

- Fix the TESTS, not the implementation (unless implementation is clearly wrong)
- Tests may need updated mocks, assertions, or test data
- Run the full test suite after fixes to ensure no regressions
- Do NOT skip or delete tests - fix them properly
- **YOU MUST RUN /commit BEFORE outputting the result block**

When done (AFTER committing), output:
\`\`\`
---QA_FIX_RESULT_START---
FIX_STATUS=COMPLETED
TESTS_FIXED={count}
---QA_FIX_RESULT_END---
\`\`\`
"

    run_claude 4 "$fix_prompt"
    return 0
}

run_phase_4_qa() {
    log_info "=== Phase 4: QA Assessment ==="

    if [[ "$SKIP_QA" == "true" ]]; then
        log_info "Phase 4 skipped (--skip-qa flag)."
        update_state "phase_status.qa" '"skipped"'
        return 0
    fi

    update_state "current_phase" '"qa"'
    update_state "phase_status.qa" '"running"'

    # Increment QA cycle counter
    local qa_cycle
    qa_cycle=$(get_state "qa_cycle")
    qa_cycle=$((qa_cycle + 1))
    update_state "qa_cycle" "$qa_cycle"

    log_info "QA cycle $qa_cycle of $MAX_QA_CYCLES"

    local prompt_file="$PROMPTS_DIR/phase4-qa.md"

    if [[ -f "$prompt_file" ]]; then
        local qa_output
        run_claude_capture 4 "$(cat "$prompt_file")"
        qa_output="$CLAUDE_OUTPUT"

        # Check for QA findings and save to state
        # Phase 4 outputs QA_STATUS=FINDINGS when issues found (saved to state/qa-findings.json)
        # Phase 4 outputs QA_STATUS=COMPLETE when all checks pass
        # Phase 4 outputs QA_STATUS=SKIPPED when feature is not QAable
        if echo "$qa_output" | grep -qE "QA_STATUS=FINDINGS"; then
            # Record the findings file path in state
            update_state "qa_findings_file" '"state/qa-findings.json"'

            # Check if we should loop back to fix
            if [[ $qa_cycle -lt $MAX_QA_CYCLES ]]; then
                log_warn "QA found test failures (cycle $qa_cycle of $MAX_QA_CYCLES). Attempting to fix..."

                # Run fix phase
                if ! run_qa_fix; then
                    log_warn "QA fix phase failed, re-running QA anyway..."
                fi

                # Recursively run QA again to verify fixes
                log_info "Re-running QA to verify fixes..."
                run_phase_4_qa
                return $?
            else
                log_warn "Max QA cycles ($MAX_QA_CYCLES) reached. Proceeding with findings."
                update_state "phase_status.qa" '"completed_with_findings"'
                log_success "Phase 4 (QA) completed - max cycles reached, findings recorded for Phase 6."
            fi
        elif echo "$qa_output" | grep -qE "QA_STATUS=SKIPPED"; then
            log_info "Feature not QAable - proceeding to Phase 5 (Review)."
            update_state "phase_status.qa" '"skipped"'
            log_success "Phase 4 (QA) completed - skipped (not QAable)."
        else
            # QA_STATUS=COMPLETE or no issues found
            update_state "phase_status.qa" '"completed"'
            log_success "Phase 4 (QA) completed - all checks passed."
        fi
    else
        log_warn "Phase 4 prompt not found: $prompt_file"
        update_state "phase_status.qa" '"skipped"'
    fi

    return 0
}

run_phase_6_confirm() {
    log_info "=== Phase 6: User Confirmation ==="

    update_state "current_phase" '"confirm"'
    update_state "phase_status.confirm" '"running"'

    # Increment confirm cycle counter
    local confirm_cycle
    confirm_cycle=$(get_state "confirm_cycle")
    confirm_cycle=$((confirm_cycle + 1))
    update_state "confirm_cycle" "$confirm_cycle"

    log_info "Confirmation cycle $confirm_cycle"

    local prompt_file="$PROMPTS_DIR/phase6-confirm.md"

    if [[ -f "$prompt_file" ]]; then
        local confirm_output
        run_claude_capture 6 "$(cat "$prompt_file")"
        confirm_output="$CLAUDE_OUTPUT"

        # Check for confirmation status and parse results
        # Phase 6 outputs CONFIRM_STATUS=COMPLETE when no findings
        # Phase 6 outputs CONFIRM_STATUS=FIXES_APPLIED when user confirmed fixes
        # Phase 6 outputs CONFIRM_STATUS=ALL_SKIPPED when user skipped all
        # Phase 6 outputs CONFIRM_STATUS=ALL_DEFERRED when user deferred all
        if echo "$confirm_output" | grep -qE "CONFIRM_STATUS=COMPLETE"; then
            log_success "Phase 6 (Confirmation) completed - no findings to address."
            update_state "phase_status.confirm" '"completed"'
        elif echo "$confirm_output" | grep -qE "CONFIRM_STATUS=FIXES_APPLIED"; then
            log_success "Phase 6 (Confirmation) completed - user fixes applied."
            # Extract and save the confirmed findings count
            local user_fixes
            user_fixes=$(echo "$confirm_output" | grep -oE "USER_FIXES=[0-9]+" | head -1 | cut -d= -f2 || echo "0")
            log_info "User confirmed $user_fixes fix(es)"
            update_state "phase_status.confirm" '"completed"'
        elif echo "$confirm_output" | grep -qE "CONFIRM_STATUS=ALL_SKIPPED"; then
            log_info "Phase 6 (Confirmation) completed - user skipped all findings."
            update_state "phase_status.confirm" '"completed"'
        elif echo "$confirm_output" | grep -qE "CONFIRM_STATUS=ALL_DEFERRED"; then
            log_info "Phase 6 (Confirmation) completed - user deferred all findings."
            # Check if deferred file path was provided
            local deferred_file
            deferred_file=$(echo "$confirm_output" | grep -oE "DEFERRED_FILE=[^ ]+" | head -1 | cut -d= -f2 || echo "")
            if [[ -n "$deferred_file" ]]; then
                log_info "Deferred findings saved to: $deferred_file"
            fi
            update_state "phase_status.confirm" '"completed"'
        else
            # No specific status found - assume completed with warning
            log_warn "Phase 6 status not clearly detected - assuming completed"
            update_state "phase_status.confirm" '"completed_with_warnings"'
        fi
    else
        log_warn "Phase 6 prompt not found: $prompt_file"
        update_state "phase_status.confirm" '"skipped"'
    fi

    # Phase 6 always returns 0 - no remediation loops
    return 0
}

#------------------------------------------------------------------------------
# Main Orchestration Loop
#------------------------------------------------------------------------------

run_orchestration() {
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    log_info "Starting Ralph Advanced orchestration..."
    log_info "Max iterations: $MAX_ITERATIONS"
    log_info "Skip simplify: $SKIP_SIMPLIFY"
    log_info "Skip QA: $SKIP_QA"

    # Determine starting phase
    local start_phase_idx=0
    if [[ -n "$RESUME_PHASE" ]]; then
        start_phase_idx=$(get_phase_index "$RESUME_PHASE")
        log_info "Resuming from phase: $RESUME_PHASE (index: $start_phase_idx)"
    fi

    # Linear phase execution: Phase 0 (PRD) through Phase 5 (Confirm)
    # No remediation loops - findings are handled in Phase 6 via user confirmation

    # Phase 0: PRD
    if [[ $start_phase_idx -le 0 ]]; then
        run_phase_1_prd || return 1
    else
        log_info "Skipping Phase 1 (PRD) - already completed"
    fi

    # Phase 2: Implementation
    if [[ $start_phase_idx -le 1 ]]; then
        run_phase_2_implement || return 1
    else
        log_info "Skipping Phase 2 (Implementation) - already completed"
    fi

    # Phase 3: Simplify (optional)
    if [[ $start_phase_idx -le 2 ]]; then
        run_phase_3_simplify || return 1
    else
        log_info "Skipping Phase 3 (Simplify) - already completed"
    fi

    # Phase 4: QA (optional)
    if [[ $start_phase_idx -le 3 ]]; then
        run_phase_4_qa || return 1
    else
        log_info "Skipping Phase 4 (QA) - already completed"
    fi

    # Phase 5: Review
    if [[ $start_phase_idx -le 4 ]]; then
        run_phase_5_review || return 1
    else
        log_info "Skipping Phase 5 (Review) - already completed"
    fi

    # Phase 6: Confirmation
    if [[ $start_phase_idx -le 5 ]]; then
        run_phase_6_confirm || return 1
    else
        log_info "Skipping Phase 6 (Confirmation) - already completed"
    fi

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
                # H-8 FIX: Check if argument is provided before validating
                # M-1 FIX: Reject zero - must be positive (>0)
                if [[ -z "${2:-}" ]] || ! [[ "$2" =~ ^[1-9][0-9]*$ ]]; then
                    log_error "--max-iterations requires a positive integer (>0)"
                    exit 1
                fi
                MAX_ITERATIONS="$2"
                shift 2
                ;;
            --max-review-cycles)
                # H-8 FIX: Check if argument is provided before validating
                # M-1 FIX: Reject zero - must be positive (>0)
                if [[ -z "${2:-}" ]] || ! [[ "$2" =~ ^[1-9][0-9]*$ ]]; then
                    log_error "--max-review-cycles requires a positive integer (>0)"
                    exit 1
                fi
                MAX_REVIEW_CYCLES="$2"
                shift 2
                ;;
            --max-qa-cycles)
                # H-8 FIX: Check if argument is provided before validating
                # M-1 FIX: Reject zero - must be positive (>0)
                if [[ -z "${2:-}" ]] || ! [[ "$2" =~ ^[1-9][0-9]*$ ]]; then
                    log_error "--max-qa-cycles requires a positive integer (>0)"
                    exit 1
                fi
                MAX_QA_CYCLES="$2"
                shift 2
                ;;
            --max-total-iterations)
                # H-8 FIX: Check if argument is provided before validating
                # M-1 FIX: Reject zero - must be positive (>0)
                if [[ -z "${2:-}" ]] || ! [[ "$2" =~ ^[1-9][0-9]*$ ]]; then
                    log_error "--max-total-iterations requires a positive integer (>0)"
                    exit 1
                fi
                MAX_TOTAL_ITERATIONS="$2"
                shift 2
                ;;
            --max-qa-remediations)
                # Check if argument is provided before validating
                # Must be positive (>0)
                if [[ -z "${2:-}" ]] || ! [[ "$2" =~ ^[1-9][0-9]*$ ]]; then
                    log_error "--max-qa-remediations requires a positive integer (>0)"
                    exit 1
                fi
                MAX_QA_REMEDIATIONS="$2"
                shift 2
                ;;
            --max-review-remediations)
                # Check if argument is provided before validating
                # Must be positive (>0)
                if [[ -z "${2:-}" ]] || ! [[ "$2" =~ ^[1-9][0-9]*$ ]]; then
                    log_error "--max-review-remediations requires a positive integer (>0)"
                    exit 1
                fi
                MAX_REVIEW_REMEDIATIONS="$2"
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
            --skip-permissions)
                SKIP_PERMISSIONS=true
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

    # Clean up orphaned temp files from previous runs (e.g., after SIGKILL)
    # This runs before creating new temp files to prevent disk space accumulation
    cleanup_orphaned_temp_files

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

    # Check if another instance is already running
    if check_instance_running; then
        log_error "Another Ralph Advanced instance is already running."
        log_error "Wait for it to complete or remove: $LOCK_FILE"
        exit 1
    fi

    # Confirm dangerous permission bypass if requested
    if [[ "$SKIP_PERMISSIONS" == "true" ]]; then
        confirm_skip_permissions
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
