#!/bin/bash
# Ralph Wiggum - Long-running AI agent loop (Bundled for ralph-advanced)
# Usage: ./ralph.sh [prd.json path] [max_iterations]
#
# This is a bundled version of ralph-simple for the ralph-advanced orchestrator.
# Key differences from original:
# - Designed to be invoked with prd.json path directly (no PRD markdown conversion)
# - Supports --continue flag for re-entry after code review (skips branch creation)
# - Uses modified prompt.md with /commit command and compound-engineering

set -euo pipefail

# Cleanup function for error handling
cleanup() {
  local exit_code=$?
  # Unset exported environment variables
  unset RALPH_PRD_FILE RALPH_CONTINUE_MODE RALPH_PROGRESS_FILE RALPH_SKIP_PERMISSIONS 2>/dev/null || true
  exit "$exit_code"
}

# Set trap for cleanup on error, interrupt, or termination
trap cleanup EXIT INT TERM

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROGRESS_FILE="$SCRIPT_DIR/progress.txt"

# Parse arguments
PRD_FILE=""
MAX_ITERATIONS=10
CONTINUE_MODE=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --continue)
      CONTINUE_MODE=true
      shift
      ;;
    --max-iterations)
      # Use ${2:-} to safely access potentially unset $2 with set -u
      if [[ -z "${2:-}" ]]; then
        echo "❌ --max-iterations requires a value"
        exit 1
      fi
      MAX_ITERATIONS="$2"
      shift 2
      ;;
    *.json)
      PRD_FILE="$1"
      shift
      ;;
    [0-9]*)
      # Validate it's a pure integer to prevent injection
      if [[ "$1" =~ ^[0-9]+$ ]]; then
        MAX_ITERATIONS="$1"
      else
        echo "Invalid number: $1"
        exit 1
      fi
      shift
      ;;
    *)
      echo "Unknown argument: $1"
      exit 1
      ;;
  esac
done

# Default PRD file location (use state/prd.json for consistency with orchestrator)
if [ -z "$PRD_FILE" ]; then
  # Check for state/prd.json first (orchestrator pattern)
  if [ -f "state/prd.json" ]; then
    PRD_FILE="state/prd.json"
  else
    # Fallback to script directory for standalone use
    PRD_FILE="$SCRIPT_DIR/prd.json"
  fi
fi

# Validate PRD file
if [ ! -f "$PRD_FILE" ]; then
  echo "❌ PRD file not found: $PRD_FILE"
  exit 1
fi

# Helper function to get JSON field
get_json_field() {
  local file="$1"
  local field="$2"
  if command -v jq > /dev/null 2>&1; then
    jq -r ".$field // empty" "$file" 2>/dev/null
  elif command -v python3 > /dev/null 2>&1; then
    # Use sys.argv to safely pass file path without shell injection
    python3 - "$file" "$field" <<'PYEOF'
import json
import sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
    print(data.get(sys.argv[2], ''))
except (FileNotFoundError, json.JSONDecodeError, IndexError):
    pass
PYEOF
  else
    # Use || true to handle case where grep doesn't find a match (pipefail would fail otherwise)
    grep -o "\"$field\"[[:space:]]*:[[:space:]]*\"[^\"]*\"" "$file" 2>/dev/null | head -1 | sed 's/.*: *"\([^"]*\)".*/\1/' || true
  fi
}

# Validate git branch name using git's built-in validator
# Returns 0 if valid, 1 if invalid
validate_branch_name() {
  local branch="$1"
  [[ -n "$branch" ]] && git check-ref-format --branch "$branch" >/dev/null 2>&1
}

# Get branch name from PRD
BRANCH_NAME=$(get_json_field "$PRD_FILE" "branchName")
if [ -z "$BRANCH_NAME" ]; then
  printf '%s\n' "❌ No branchName found in PRD"
  exit 1
fi

# Validate branch name
if ! validate_branch_name "$BRANCH_NAME"; then
  printf '%s\n' "❌ Invalid branch name in PRD: $BRANCH_NAME"
  echo "   Run: git check-ref-format --branch 'your-branch' to test"
  exit 1
fi

# H-6: Reject semantically dangerous branch names
if [[ "$BRANCH_NAME" == refs/* ]]; then
  printf '%s\n' "❌ Branch name cannot start with 'refs/': $BRANCH_NAME"
  exit 1
fi

# Handle branch - in continue mode, just switch to it; otherwise create it
CURRENT_BRANCH=$(git branch --show-current 2>/dev/null || echo "")
if [ "$CURRENT_BRANCH" != "$BRANCH_NAME" ]; then
  if $CONTINUE_MODE; then
    # Continue mode: branch should already exist, just switch to it
    if git show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
      echo "Switching to existing branch: $BRANCH_NAME"
      git checkout "$BRANCH_NAME"
    else
      echo "❌ Continue mode but branch does not exist: $BRANCH_NAME"
      echo "   Run without --continue to create the branch"
      exit 1
    fi
  else
    # Normal mode: create branch if it doesn't exist
    if git show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
      echo "Switching to existing branch: $BRANCH_NAME"
      git checkout "$BRANCH_NAME"
    else
      echo "Creating new branch: $BRANCH_NAME"
      git checkout -b "$BRANCH_NAME"
    fi
  fi
else
  echo "Already on branch: $BRANCH_NAME"
fi

# Initialize or continue progress file
if [ ! -f "$PROGRESS_FILE" ]; then
  echo "# Ralph Progress Log" > "$PROGRESS_FILE"
  echo "Started: $(date)" >> "$PROGRESS_FILE"
  echo "---" >> "$PROGRESS_FILE"
elif ! $CONTINUE_MODE; then
  # Only reset progress if NOT in continue mode
  # In continue mode, append to existing progress
  :
fi

if $CONTINUE_MODE; then
  echo ""
  echo "═══════════════════════════════════════════════════════"
  echo "  Continuing Ralph Session (Remediation Mode)"
  echo "═══════════════════════════════════════════════════════"
  echo "Branch: $BRANCH_NAME"
  echo "PRD: $PRD_FILE"
  echo "Max iterations: $MAX_ITERATIONS"
  echo ""
else
  echo ""
  echo "═══════════════════════════════════════════════════════"
  echo "  Starting Ralph Session"
  echo "═══════════════════════════════════════════════════════"
  echo "Branch: $BRANCH_NAME"
  echo "PRD: $PRD_FILE"
  echo "Max iterations: $MAX_ITERATIONS"
  echo ""
fi

for i in $(seq 1 "$MAX_ITERATIONS"); do
  echo ""
  echo "═══════════════════════════════════════════════════════"
  echo "  Ralph Iteration $i of $MAX_ITERATIONS"
  echo "═══════════════════════════════════════════════════════"

  # Run Claude Code with the ralph prompt
  # Pass the PRD path and continue mode as environment variables
  export RALPH_PRD_FILE="$PRD_FILE"
  export RALPH_CONTINUE_MODE="$CONTINUE_MODE"
  export RALPH_PROGRESS_FILE="$PROGRESS_FILE"

  # Respect permission flag from parent orchestrator
  # H-1 FIX: Require cryptographic token verification for skip-permissions
  # This prevents bypass via environment variable spoofing - token file can only
  # be created by the orchestrator which controls the secure temp directory
  if [[ "${RALPH_SKIP_PERMISSIONS:-false}" == "true" ]]; then
    # Verify token file exists and is readable (created by orchestrator)
    if [[ -z "${RALPH_AUTH_TOKEN_FILE:-}" ]] || [[ ! -f "${RALPH_AUTH_TOKEN_FILE:-}" ]] || [[ ! -r "${RALPH_AUTH_TOKEN_FILE:-}" ]]; then
      printf '%s\n' "❌ ERROR: RALPH_SKIP_PERMISSIONS requires valid orchestrator token"
      printf '%s\n' "   The token file is created by ralph-advanced.sh to verify caller identity."
      printf '%s\n' "   Run via ralph-advanced.sh with --skip-permissions flag instead."
      printf '%s\n' "   Direct invocation with RALPH_SKIP_PERMISSIONS=true is not allowed."
      exit 1
    fi
    # Verify token contents match expected value from orchestrator
    if [[ -z "${RALPH_AUTH_TOKEN:-}" ]]; then
      printf '%s\n' "❌ ERROR: RALPH_AUTH_TOKEN not set by orchestrator"
      exit 1
    fi
    file_token=$(cat "${RALPH_AUTH_TOKEN_FILE}" 2>/dev/null) || {
      printf '%s\n' "❌ ERROR: Failed to read token file"
      exit 1
    }
    if [[ "$file_token" != "${RALPH_AUTH_TOKEN}" ]]; then
      printf '%s\n' "❌ ERROR: Token verification failed - invalid orchestrator token"
      exit 1
    fi
    # Additional check: PID must also be set (belt and suspenders)
    if [[ -z "${RALPH_ORCHESTRATOR_PID:-}" ]]; then
      printf '%s\n' "❌ ERROR: RALPH_SKIP_PERMISSIONS requires orchestrator context"
      printf '%s\n' "   Run via ralph-advanced.sh with --skip-permissions flag instead"
      exit 1
    fi
    OUTPUT=$(cat "$SCRIPT_DIR/prompt.md" | claude --dangerously-skip-permissions --print 2>&1 | tee /dev/stderr) || true
  else
    OUTPUT=$(cat "$SCRIPT_DIR/prompt.md" | claude --allowedTools "Read,Write,Edit,MultiEdit,Glob,Grep,Bash,Task,TodoRead,TodoWrite" --print 2>&1 | tee /dev/stderr) || true
  fi

  # Check for completion signal
  if echo "$OUTPUT" | grep -q "<promise>COMPLETE</promise>"; then
    echo ""
    echo "Ralph completed all tasks!"
    echo "Completed at iteration $i of $MAX_ITERATIONS"
    exit 0
  fi

  echo "Iteration $i complete. Continuing..."
  sleep 2
done

echo ""
echo "Ralph reached max iterations ($MAX_ITERATIONS) without completing all tasks."
echo "Check $PROGRESS_FILE for status."
exit 1
