#!/bin/bash
# Ralph Wiggum - Long-running AI agent loop (Bundled for ralph-advanced)
# Usage: ./ralph.sh [prd.json path] [max_iterations]
#
# This is a bundled version of ralph-simple for the ralph-advanced orchestrator.
# Key differences from original:
# - Designed to be invoked with prd.json path directly (no PRD markdown conversion)
# - Supports --continue flag for re-entry after code review (skips branch creation)
# - Uses modified prompt.md with /commit command and compound-engineering

set -e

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
    python3 -c "import json; print(json.load(open('$file')).get('$field', ''))" 2>/dev/null
  else
    grep -o "\"$field\"[[:space:]]*:[[:space:]]*\"[^\"]*\"" "$file" | head -1 | sed 's/.*: *"\([^"]*\)".*/\1/'
  fi
}

# Get branch name from PRD
BRANCH_NAME=$(get_json_field "$PRD_FILE" "branchName")
if [ -z "$BRANCH_NAME" ]; then
  echo "❌ No branchName found in PRD"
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

  OUTPUT=$(cat "$SCRIPT_DIR/prompt.md" | claude --dangerously-skip-permissions --print 2>&1 | tee /dev/stderr) || true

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
