#!/bin/bash
# Ralph Wiggum - Long-running AI agent loop (Claude Code version)
# Usage: ./ralph.sh [prd.md|prd.json] [max_iterations]
#        ./ralph.sh [max_iterations]
#        ./ralph.sh --continue [max_iterations]
#
# Environment Variables:
#   RALPH_PRD_FILE          - Path to PRD file (overrides default)
#   RALPH_CONTINUE_MODE     - "true" to skip branch creation
#   RALPH_PROGRESS_FILE     - Path to progress file (overrides default)
#   RALPH_SKIP_PERMISSIONS  - "true" to use --dangerously-skip-permissions (requires token auth)
#   RALPH_AUTH_TOKEN_FILE   - Token file created by orchestrator
#   RALPH_AUTH_TOKEN        - Token value for verification
#   RALPH_ORCHESTRATOR_PID  - Orchestrator PID for context verification
#
# Security Note:
#   When RALPH_SKIP_PERMISSIONS is not set, uses --allowedTools for safer execution.
#   When RALPH_SKIP_PERMISSIONS=true, requires cryptographic token verification.

set -euo pipefail

# Cleanup function for error handling
cleanup() {
  local exit_code=$?
  # Clean up any temp files created during this run
  if [[ -n "${TMP_PRD_FILE:-}" ]] && [[ -f "$TMP_PRD_FILE" ]]; then
    rm -f "$TMP_PRD_FILE"
  fi
  # Unset exported environment variables
  unset RALPH_PRD_FILE RALPH_CONTINUE_MODE RALPH_PROGRESS_FILE 2>/dev/null || true
  exit "$exit_code"
}

# Set trap for cleanup on error, interrupt, or termination
trap cleanup EXIT INT TERM

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Parse arguments
PRD_INPUT=""
MAX_ITERATIONS=10
CONTINUE_MODE="${RALPH_CONTINUE_MODE:-false}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --continue)
      CONTINUE_MODE=true
      shift
      ;;
    --max-iterations)
      # Use ${2:-} to safely access potentially unset $2 with set -u
      if [[ -z "${2:-}" ]]; then
        echo "ERROR: --max-iterations requires a value"
        exit 1
      fi
      MAX_ITERATIONS="$2"
      shift 2
      ;;
    *.md|*.json)
      PRD_INPUT="$1"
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
      echo "Usage: $0 [prd.md|prd.json] [max_iterations]"
      echo "       $0 --continue [max_iterations]"
      exit 1
      ;;
  esac
done

# Determine PRD file path
PRD_FILE="${RALPH_PRD_FILE:-}"
if [[ -z "$PRD_FILE" ]]; then
  if [[ -n "$PRD_INPUT" ]]; then
    if [[ "$PRD_INPUT" == *.json ]]; then
      # JSON file - use directly
      PRD_FILE="$PRD_INPUT"
    else
      # Markdown file - will convert to JSON
      PRD_FILE="$SCRIPT_DIR/prd.json"
    fi
  elif [[ -f "state/prd.json" ]]; then
    # Orchestrator pattern
    PRD_FILE="state/prd.json"
  else
    # Default location
    PRD_FILE="$SCRIPT_DIR/prd.json"
  fi
fi

# Progress file path
PROGRESS_FILE="${RALPH_PROGRESS_FILE:-$SCRIPT_DIR/progress.txt}"
ARCHIVE_DIR="$SCRIPT_DIR/archive"
LAST_BRANCH_FILE="$SCRIPT_DIR/.last-branch"

# Archive previous run to timestamped folder
# Usage: archive_previous_run [feature_name]
# If feature_name not provided, extracts from PRD branchName or uses "unknown"
archive_previous_run() {
  local feature_name="${1:-}"

  # If no feature name provided, try to get from PRD
  if [[ -z "$feature_name" ]] && [[ -f "$PRD_FILE" ]]; then
    local branch_name
    branch_name=$(get_json_field "$PRD_FILE" "branchName")
    # Strip "ralph/" prefix if present
    feature_name="${branch_name#ralph/}"
  fi

  # Default to "unknown" if still empty
  feature_name="${feature_name:-unknown}"

  # Create timestamped archive folder
  local timestamp
  timestamp=$(date +%Y-%m-%d-%H%M%S)
  local archive_folder="$ARCHIVE_DIR/${timestamp}-${feature_name}"

  mkdir -p "$archive_folder"

  # Move state files to archive (PRD and progress)
  local files_archived=0
  if [[ -f "$PRD_FILE" ]]; then
    cp "$PRD_FILE" "$archive_folder/"
    ((files_archived++)) || true
  fi
  if [[ -f "$PROGRESS_FILE" ]]; then
    cp "$PROGRESS_FILE" "$archive_folder/"
    ((files_archived++)) || true
  fi

  if [[ $files_archived -gt 0 ]]; then
    echo "✅ Archived previous run to: $archive_folder"
    echo "   Files archived: $files_archived"
  else
    echo "⚠️  No files to archive"
  fi

  return 0
}

# Convert PRD markdown to prd.json if provided
if [[ -n "$PRD_INPUT" ]] && [[ "$PRD_INPUT" == *.md ]]; then
  if [[ ! -f "$PRD_INPUT" ]]; then
    echo "ERROR: PRD file not found: $PRD_INPUT"
    exit 1
  fi

  echo "Converting PRD to prd.json..."

  # Create conversion prompt
  CONVERT_PROMPT="$SCRIPT_DIR/.claude/commands/ralph.md"
  if [[ ! -f "$CONVERT_PROMPT" ]]; then
    echo "ERROR: Conversion prompt not found: $CONVERT_PROMPT"
    exit 1
  fi

  # Run Claude to convert PRD - capture JSON output directly
  PRD_CONTENT=$(cat "$PRD_INPUT")
  PROMPT_CONTENT=$(cat "$CONVERT_PROMPT")

  # Build the conversion prompt - ask for raw JSON output only
  FULL_PROMPT="You are converting a PRD to JSON format. Output ONLY valid JSON, no markdown code fences, no explanation.

${PROMPT_CONTENT}

---

# PRD Content:

${PRD_CONTENT}

---

OUTPUT ONLY THE JSON. No \`\`\`json fences. No explanation. Just the raw JSON object starting with { and ending with }."

  # Capture Claude's output
  JSON_OUTPUT=$(echo "$FULL_PROMPT" | claude --dangerously-skip-permissions --print 2>/dev/null) || true

  # Extract JSON from output (in case there's any wrapper text)
  if command -v python3 > /dev/null 2>&1; then
    CLEANED_JSON=$(python3 -c "
import sys
import re
text = sys.stdin.read()
# Remove markdown code fences if present
text = re.sub(r'\`\`\`json\s*', '', text)
text = re.sub(r'\`\`\`\s*', '', text)
# Find JSON object
match = re.search(r'\{.*\}', text, re.DOTALL)
if match:
    print(match.group(0))
" <<< "$JSON_OUTPUT")
  else
    # Fallback: strip code fences and extract JSON
    # Use || true to handle case where grep doesn't find a match (pipefail would fail otherwise)
    CLEANED_JSON=$(echo "$JSON_OUTPUT" | sed 's/```json//g' | sed 's/```//g' | tr -d '\n' | grep -o '{.*}' || true)
  fi

  # Write to prd.json if we got valid output
  if [[ -n "$CLEANED_JSON" ]]; then
    echo "$CLEANED_JSON" > "$PRD_FILE"
  fi

  # Validate the result
  if [[ -f "$PRD_FILE" ]] && [[ -s "$PRD_FILE" ]]; then
    if command -v jq > /dev/null 2>&1; then
      if jq '.' "$PRD_FILE" > /dev/null 2>&1; then
        jq '.' "$PRD_FILE" > "$PRD_FILE.tmp" && mv "$PRD_FILE.tmp" "$PRD_FILE"
        echo "PRD converted to prd.json"
        STORY_COUNT=$(jq '.userStories | length' "$PRD_FILE")
        echo "  $STORY_COUNT user stories created"
      else
        echo "ERROR: prd.json is not valid JSON"
        exit 1
      fi
    elif command -v python3 > /dev/null 2>&1; then
      # Use heredoc with sys.argv to avoid shell injection
      if python3 - "$PRD_FILE" <<'PYEOF' 2>/dev/null
import json
import sys
json.load(open(sys.argv[1]))
PYEOF
      then
        echo "PRD converted to prd.json"
        STORY_COUNT=$(python3 - "$PRD_FILE" <<'PYEOF'
import json
import sys
print(len(json.load(open(sys.argv[1]))['userStories']))
PYEOF
)
        echo "  $STORY_COUNT user stories created"
      else
        echo "ERROR: prd.json is not valid JSON"
        exit 1
      fi
    else
      # grep returns exit code 1 when pattern is not found, which would trigger set -e
      if grep -q '"userStories"' "$PRD_FILE" 2>/dev/null; then
        echo "PRD converted to prd.json"
        echo "  (install jq for story count)"
      else
        echo "ERROR: prd.json appears invalid"
        exit 1
      fi
    fi
  else
    echo "ERROR: Claude did not produce valid JSON output"
    echo "  Check if claude CLI is working: echo 'hello' | claude --print"
    exit 1
  fi
fi

# Validate PRD file exists
if [[ ! -f "$PRD_FILE" ]]; then
  echo "ERROR: PRD file not found: $PRD_FILE"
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

# Count stories with passes: false in PRD
# Returns the count (0 means all complete, -1 means error reading/parsing PRD)
count_failing_stories() {
  local file="$1"

  # First check file exists and is readable
  if [[ ! -f "$file" ]] || [[ ! -r "$file" ]]; then
    echo "-1"
    return
  fi

  if command -v jq > /dev/null 2>&1; then
    jq '[.userStories[] | select(.passes != true)] | length' "$file" 2>/dev/null || echo "-1"
  elif command -v python3 > /dev/null 2>&1; then
    python3 - "$file" <<'PYEOF'
import json
import sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
    stories = data.get('userStories') or []  # Handle None explicitly
    failing = [s for s in stories if not s.get('passes', False)]
    print(len(failing))
except (FileNotFoundError, json.JSONDecodeError, IndexError, KeyError, TypeError):
    print("-1")
PYEOF
  else
    # Fallback: count stories where passes is not explicitly true
    # Count total stories and subtract passing ones (consistent with jq/python logic)
    local total passing
    total=$(grep -c '"id"[[:space:]]*:' "$file" 2>/dev/null) || { echo "-1"; return; }
    passing=$(grep -c '"passes"[[:space:]]*:[[:space:]]*true' "$file" 2>/dev/null) || passing=0
    echo $((total - passing))
  fi
}

# Validate git branch name using git's built-in validator
# Also rejects shell metacharacters that could be injection vectors
# Returns 0 if valid, 1 if invalid
validate_branch_name() {
  local branch="$1"
  # Must be non-empty and pass git's validator
  [[ -n "$branch" ]] && git check-ref-format --branch "$branch" >/dev/null 2>&1 || return 1

  # Security: Reject shell metacharacters that could be injection vectors
  # Even though git allows these, they're dangerous when branch names are used in shell commands
  # H-6 security hardening: reject backticks, $(), and other shell metacharacters
  if [[ "$branch" == *'`'* ]] || [[ "$branch" == *'$('* ]] || [[ "$branch" == *'${'* ]]; then
    return 1
  fi

  return 0
}

# Check for in-progress run detection (only in non-continue mode)
# An in-progress run is detected when:
# 1. PRD file exists with stories that have passes: false
# 2. Progress file exists with content beyond header
# 3. We're not in continue mode
check_in_progress_run() {
  # Skip if in continue mode
  if [[ "$CONTINUE_MODE" == "true" ]]; then
    return 1
  fi

  # Check if PRD exists
  if [[ ! -f "$PRD_FILE" ]]; then
    return 1
  fi

  # Check if progress file exists and has entries beyond header
  if [[ ! -f "$PROGRESS_FILE" ]]; then
    return 1
  fi

  # Check for actual progress entries (lines starting with "## ")
  if ! grep -q "^## " "$PROGRESS_FILE" 2>/dev/null; then
    return 1
  fi

  # Check if there are incomplete stories
  local failing_count
  failing_count=$(count_failing_stories "$PRD_FILE")
  if [[ "$failing_count" == "-1" ]] || [[ "$failing_count" == "0" ]]; then
    # Can't read PRD or all stories complete - not in-progress
    return 1
  fi

  # We have an in-progress run
  return 0
}

# Prompt user about in-progress run
prompt_in_progress_run() {
  local branch_name
  local start_time
  local failing_count

  branch_name=$(get_json_field "$PRD_FILE" "branchName")
  # Extract start time from progress file (second line after header)
  start_time=$(sed -n '2p' "$PROGRESS_FILE" 2>/dev/null | sed 's/Started: //')
  failing_count=$(count_failing_stories "$PRD_FILE")

  echo ""
  echo "⚠️  In-progress run detected!"
  echo "   Branch: $branch_name"
  echo "   Started: $start_time"
  echo "   Remaining stories: $failing_count"
  echo ""
  read -r -p "Start new run and archive previous? [y/N] " response
  case "$response" in
    [yY][eE][sS]|[yY])
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

# Handle in-progress run detection
if check_in_progress_run; then
  if prompt_in_progress_run; then
    echo "Archiving previous run..."
    archive_previous_run
    # Reset progress file for new run
    echo "# Ralph Progress Log" > "$PROGRESS_FILE"
    echo "Started: $(date)" >> "$PROGRESS_FILE"
    echo "---" >> "$PROGRESS_FILE"
  else
    echo ""
    echo "Run aborted. To continue the existing run, use:"
    echo "  $0 --continue"
    exit 0
  fi
fi

# Archive previous run if branch changed (only in non-continue mode)
if [[ -f "$PRD_FILE" ]] && [[ -f "$LAST_BRANCH_FILE" ]] && [[ "$CONTINUE_MODE" != "true" ]]; then
  CURRENT_BRANCH=$(get_json_field "$PRD_FILE" "branchName")
  LAST_BRANCH=$(cat "$LAST_BRANCH_FILE" 2>/dev/null || echo "")

  if [[ -n "$CURRENT_BRANCH" ]] && [[ -n "$LAST_BRANCH" ]] && [[ "$CURRENT_BRANCH" != "$LAST_BRANCH" ]]; then
    echo "Archiving previous run: $LAST_BRANCH"
    # Strip "ralph/" prefix from branch name for archive folder
    LAST_FEATURE="${LAST_BRANCH#ralph/}"
    archive_previous_run "$LAST_FEATURE"

    # Reset progress file for new run
    echo "# Ralph Progress Log" > "$PROGRESS_FILE"
    echo "Started: $(date)" >> "$PROGRESS_FILE"
    echo "---" >> "$PROGRESS_FILE"
  fi
fi

# Get and validate branch name from PRD
BRANCH_NAME=$(get_json_field "$PRD_FILE" "branchName")
if [[ -z "$BRANCH_NAME" ]]; then
  echo "ERROR: No branchName found in PRD"
  exit 1
fi

# Validate branch name
if ! validate_branch_name "$BRANCH_NAME"; then
  echo "ERROR: Invalid branch name in PRD: $BRANCH_NAME"
  echo "  Run: git check-ref-format --branch 'your-branch' to test"
  exit 1
fi

# Reject semantically dangerous branch names
if [[ "$BRANCH_NAME" == refs/* ]]; then
  echo "ERROR: Branch name cannot start with 'refs/': $BRANCH_NAME"
  exit 1
fi

# Track current branch
echo "$BRANCH_NAME" > "$LAST_BRANCH_FILE"

# Handle branch
CURRENT_GIT_BRANCH=$(git branch --show-current 2>/dev/null || echo "")
if [[ "$CURRENT_GIT_BRANCH" != "$BRANCH_NAME" ]]; then
  if [[ "$CONTINUE_MODE" == "true" ]]; then
    # Continue mode: branch should already exist, just switch to it
    if git show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
      echo "Switching to existing branch: $BRANCH_NAME"
      git checkout "$BRANCH_NAME"
    else
      echo "ERROR: Continue mode but branch does not exist: $BRANCH_NAME"
      echo "  Run without --continue to create the branch"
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
if [[ ! -f "$PROGRESS_FILE" ]]; then
  echo "# Ralph Progress Log" > "$PROGRESS_FILE"
  echo "Started: $(date)" >> "$PROGRESS_FILE"
  echo "---" >> "$PROGRESS_FILE"
fi

# Display session info
if [[ "$CONTINUE_MODE" == "true" ]]; then
  echo ""
  echo "======================================================="
  echo "  Continuing Ralph Session (Remediation Mode)"
  echo "======================================================="
else
  echo ""
  echo "======================================================="
  echo "  Starting Ralph Session"
  echo "======================================================="
fi
echo "Branch: $BRANCH_NAME"
echo "PRD: $PRD_FILE"
echo "Progress: $PROGRESS_FILE"
echo "Max iterations: $MAX_ITERATIONS"
echo ""

# Main iteration loop
for i in $(seq 1 "$MAX_ITERATIONS"); do
  echo ""
  echo "======================================================="
  echo "  Ralph Iteration $i of $MAX_ITERATIONS"
  echo "======================================================="

  # Build prompt with context header (Claude can't read shell env vars)
  PROMPT_WITH_CONTEXT="# Context
Working Directory: $SCRIPT_DIR
Continue Mode: $CONTINUE_MODE

---

$(cat "$SCRIPT_DIR/prompt.md")"

  # Determine permission mode
  if [[ "${RALPH_SKIP_PERMISSIONS:-false}" == "true" ]]; then
    # Verify token file exists and is readable (created by orchestrator)
    if [[ -z "${RALPH_AUTH_TOKEN_FILE:-}" ]] || [[ ! -f "${RALPH_AUTH_TOKEN_FILE:-}" ]] || [[ ! -r "${RALPH_AUTH_TOKEN_FILE:-}" ]]; then
      printf '%s\n' "ERROR: RALPH_SKIP_PERMISSIONS requires valid orchestrator token"
      printf '%s\n' "  The token file is created by ralph-advanced.sh to verify caller identity."
      printf '%s\n' "  Run via ralph-advanced.sh with --skip-permissions flag instead."
      printf '%s\n' "  Direct invocation with RALPH_SKIP_PERMISSIONS=true is not allowed."
      exit 1
    fi
    # Verify token contents match expected value from orchestrator
    if [[ -z "${RALPH_AUTH_TOKEN:-}" ]]; then
      printf '%s\n' "ERROR: RALPH_AUTH_TOKEN not set by orchestrator"
      exit 1
    fi
    file_token=$(cat "${RALPH_AUTH_TOKEN_FILE}" 2>/dev/null) || {
      printf '%s\n' "ERROR: Failed to read token file"
      exit 1
    }
    if [[ "$file_token" != "${RALPH_AUTH_TOKEN}" ]]; then
      printf '%s\n' "ERROR: Token verification failed - invalid orchestrator token"
      exit 1
    fi
    # Additional check: PID must also be set (belt and suspenders)
    if [[ -z "${RALPH_ORCHESTRATOR_PID:-}" ]]; then
      printf '%s\n' "ERROR: RALPH_SKIP_PERMISSIONS requires orchestrator context"
      printf '%s\n' "  Run via ralph-advanced.sh with --skip-permissions flag instead"
      exit 1
    fi
    OUTPUT=$(echo "$PROMPT_WITH_CONTEXT" | claude --dangerously-skip-permissions --print 2>&1 | tee /dev/stderr) || true
  else
    OUTPUT=$(echo "$PROMPT_WITH_CONTEXT" | claude --allowedTools "Read,Write,Edit,MultiEdit,Glob,Grep,Bash,Task,TodoRead,TodoWrite" --print 2>&1 | tee /dev/stderr) || true
  fi

  # Check for completion signal
  if echo "$OUTPUT" | grep -q "<promise>COMPLETE</promise>"; then
    # Verify all stories actually pass before accepting completion
    FAILING_COUNT=$(count_failing_stories "$PRD_FILE")
    if [[ "$FAILING_COUNT" -eq -1 ]]; then
      echo ""
      echo "ERROR: Could not read or parse PRD file: $PRD_FILE"
      echo "  Cannot verify completion. Continuing..."
    elif [[ "$FAILING_COUNT" -eq 0 ]]; then
      echo ""
      echo "Ralph completed all tasks!"
      echo "Completed at iteration $i of $MAX_ITERATIONS"
      exit 0
    else
      echo ""
      echo "WARNING: LLM signaled completion but $FAILING_COUNT stories still have passes: false"
      echo "  Ignoring premature completion signal and continuing..."
    fi
  fi

  echo "Iteration $i complete. Continuing..."
  sleep 2
done

echo ""
echo "Ralph reached max iterations ($MAX_ITERATIONS) without completing all tasks."
echo "Check $PROGRESS_FILE for status."
exit 1
