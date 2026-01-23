#!/bin/bash
# Ralph Wiggum - Long-running AI agent loop (Claude Code version)
# Usage: ./ralph.sh [prd.md] [max_iterations]
#        ./ralph.sh [max_iterations]
#
# ⚠️  SECURITY WARNING: This script uses --dangerously-skip-permissions
# which bypasses Claude's permission checks. Use with caution.

set -euo pipefail

# H-1 FIX: Warn users about --dangerously-skip-permissions usage
printf '%s\n' "⚠️  WARNING: ralph-simple uses --dangerously-skip-permissions"
printf '%s\n' "   This bypasses Claude's permission checks for all operations."
printf '%s\n' ""

# Cleanup function for error handling
cleanup() {
  local exit_code=$?
  # Clean up any temp files created during this run
  if [[ -n "${TMP_PRD_FILE:-}" ]] && [[ -f "$TMP_PRD_FILE" ]]; then
    rm -f "$TMP_PRD_FILE"
  fi
  exit "$exit_code"
}

# Set trap for cleanup on error, interrupt, or termination
trap cleanup EXIT INT TERM

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PRD_FILE="$SCRIPT_DIR/prd.json"

# Parse arguments - detect if first arg is a markdown file
# Use ${1:-} to handle unset $1 safely with set -u
if [[ "${1:-}" == *.md ]]; then
  PRD_INPUT="$1"
  MAX_ITERATIONS=${2:-10}
else
  PRD_INPUT=""
  MAX_ITERATIONS=${1:-10}
fi

# Convert PRD markdown to prd.json if provided
if [ -n "$PRD_INPUT" ]; then
  if [ ! -f "$PRD_INPUT" ]; then
    echo "❌ PRD file not found: $PRD_INPUT"
    exit 1
  fi

  echo "Converting PRD to prd.json..."

  # Create conversion prompt
  CONVERT_PROMPT="$SCRIPT_DIR/.claude/commands/ralph.md"
  if [ ! -f "$CONVERT_PROMPT" ]; then
    echo "❌ Conversion prompt not found: $CONVERT_PROMPT"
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
  if [ -n "$CLEANED_JSON" ]; then
    echo "$CLEANED_JSON" > "$PRD_FILE"
  fi

  # Validate the result
  if [ -f "$PRD_FILE" ] && [ -s "$PRD_FILE" ]; then
    if command -v jq > /dev/null 2>&1; then
      if jq '.' "$PRD_FILE" > /dev/null 2>&1; then
        jq '.' "$PRD_FILE" > "$PRD_FILE.tmp" && mv "$PRD_FILE.tmp" "$PRD_FILE"
        echo "✅ PRD converted to prd.json"
        STORY_COUNT=$(jq '.userStories | length' "$PRD_FILE")
        echo "   $STORY_COUNT user stories created"
      else
        echo "❌ prd.json is not valid JSON"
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
        echo "✅ PRD converted to prd.json"
        STORY_COUNT=$(python3 - "$PRD_FILE" <<'PYEOF'
import json
import sys
print(len(json.load(open(sys.argv[1]))['userStories']))
PYEOF
)
        echo "   $STORY_COUNT user stories created"
      else
        echo "❌ prd.json is not valid JSON"
        exit 1
      fi
    else
      # grep returns exit code 1 when pattern is not found, which would trigger set -e
      if grep -q '"userStories"' "$PRD_FILE" 2>/dev/null; then
        echo "✅ PRD converted to prd.json"
        echo "   (install jq for story count)"
      else
        echo "❌ prd.json appears invalid"
        exit 1
      fi
    fi
  else
    echo "❌ Claude did not produce valid JSON output"
    echo "   Check if claude CLI is working: echo 'hello' | claude --print"
    exit 1
  fi
fi
PROGRESS_FILE="$SCRIPT_DIR/progress.txt"
ARCHIVE_DIR="$SCRIPT_DIR/archive"
LAST_BRANCH_FILE="$SCRIPT_DIR/.last-branch"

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

# Archive previous run if branch changed
if [ -f "$PRD_FILE" ] && [ -f "$LAST_BRANCH_FILE" ]; then
  CURRENT_BRANCH=$(get_json_field "$PRD_FILE" "branchName")
  LAST_BRANCH=$(cat "$LAST_BRANCH_FILE" 2>/dev/null || echo "")

  if [ -n "$CURRENT_BRANCH" ] && [ -n "$LAST_BRANCH" ] && [ "$CURRENT_BRANCH" != "$LAST_BRANCH" ]; then
    # Archive the previous run
    DATE=$(date +%Y-%m-%d)
    # Strip "ralph/" prefix from branch name for folder
    FOLDER_NAME=$(echo "$LAST_BRANCH" | sed 's|^ralph/||')
    ARCHIVE_FOLDER="$ARCHIVE_DIR/$DATE-$FOLDER_NAME"

    echo "Archiving previous run: $LAST_BRANCH"
    mkdir -p "$ARCHIVE_FOLDER"
    [ -f "$PRD_FILE" ] && cp "$PRD_FILE" "$ARCHIVE_FOLDER/"
    [ -f "$PROGRESS_FILE" ] && cp "$PROGRESS_FILE" "$ARCHIVE_FOLDER/"
    echo "   Archived to: $ARCHIVE_FOLDER"

    # Reset progress file for new run
    echo "# Ralph Progress Log" > "$PROGRESS_FILE"
    echo "Started: $(date)" >> "$PROGRESS_FILE"
    echo "---" >> "$PROGRESS_FILE"
  fi
fi

# Track current branch and validate
if [ -f "$PRD_FILE" ]; then
  CURRENT_BRANCH=$(get_json_field "$PRD_FILE" "branchName")
  if [ -n "$CURRENT_BRANCH" ]; then
    # Validate branch name before using it
    if ! validate_branch_name "$CURRENT_BRANCH"; then
      echo "❌ Invalid branch name in PRD: $CURRENT_BRANCH"
      echo "   Run: git check-ref-format --branch 'your-branch' to test"
      exit 1
    fi
    echo "$CURRENT_BRANCH" > "$LAST_BRANCH_FILE"
  fi
fi

# Initialize progress file if it doesn't exist
if [ ! -f "$PROGRESS_FILE" ]; then
  echo "# Ralph Progress Log" > "$PROGRESS_FILE"
  echo "Started: $(date)" >> "$PROGRESS_FILE"
  echo "---" >> "$PROGRESS_FILE"
fi

echo "Starting Ralph - Max iterations: $MAX_ITERATIONS"

for i in $(seq 1 $MAX_ITERATIONS); do
  echo ""
  echo "═══════════════════════════════════════════════════════"
  echo "  Ralph Iteration $i of $MAX_ITERATIONS"
  echo "═══════════════════════════════════════════════════════"

  # Run Claude Code with the ralph prompt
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
