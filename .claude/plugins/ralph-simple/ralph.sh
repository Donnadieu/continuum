#!/bin/bash
# Ralph Wiggum - Long-running AI agent loop (Claude Code version)
# Usage: ./ralph.sh [prd.md] [max_iterations]
#        ./ralph.sh [max_iterations]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PRD_FILE="$SCRIPT_DIR/prd.json"

# Parse arguments - detect if first arg is a markdown file
if [[ "$1" == *.md ]]; then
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

  # Record prd.json timestamp before conversion (if exists)
  OLD_MTIME=""
  if [ -f "$PRD_FILE" ]; then
    # Linux uses -c, macOS uses -f
    OLD_MTIME=$(stat -c %Y "$PRD_FILE" 2>/dev/null || stat -f %m "$PRD_FILE" 2>/dev/null)
  fi

  # Run Claude to convert PRD - it will write prd.json directly
  PRD_CONTENT=$(cat "$PRD_INPUT")
  PROMPT_CONTENT=$(cat "$CONVERT_PROMPT")

  echo -e "${PROMPT_CONTENT}\n\n---\n\n# PRD Content:\n\n${PRD_CONTENT}" | \
    claude --dangerously-skip-permissions --print > /dev/null 2>&1

  # Check if prd.json was created/updated
  if [ -f "$PRD_FILE" ]; then
    # Linux uses -c, macOS uses -f
    NEW_MTIME=$(stat -c %Y "$PRD_FILE" 2>/dev/null || stat -f %m "$PRD_FILE" 2>/dev/null)
    if [ "$NEW_MTIME" != "$OLD_MTIME" ] || [ -z "$OLD_MTIME" ]; then
      # Validate JSON - try jq first, fall back to python
      if command -v jq > /dev/null 2>&1; then
        if jq '.' "$PRD_FILE" > /dev/null 2>&1; then
          echo "✅ PRD converted to prd.json"
          STORY_COUNT=$(jq '.userStories | length' "$PRD_FILE")
          echo "   $STORY_COUNT user stories created"
        else
          echo "❌ prd.json is not valid JSON"
          exit 1
        fi
      elif command -v python3 > /dev/null 2>&1; then
        if python3 -c "import json; json.load(open('$PRD_FILE'))" 2>/dev/null; then
          echo "✅ PRD converted to prd.json"
          STORY_COUNT=$(python3 -c "import json; print(len(json.load(open('$PRD_FILE'))['userStories']))")
          echo "   $STORY_COUNT user stories created"
        else
          echo "❌ prd.json is not valid JSON"
          exit 1
        fi
      else
        # No validator available, just check file exists and has content
        if [ -s "$PRD_FILE" ] && grep -q '"userStories"' "$PRD_FILE"; then
          echo "✅ PRD converted to prd.json"
          echo "   (install jq for story count)"
        else
          echo "❌ prd.json appears invalid"
          exit 1
        fi
      fi
    else
      echo "❌ Claude did not update prd.json"
      exit 1
    fi
  else
    echo "❌ Claude did not create prd.json"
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
    python3 -c "import json; print(json.load(open('$file')).get('$field', ''))" 2>/dev/null
  else
    grep -o "\"$field\"[[:space:]]*:[[:space:]]*\"[^\"]*\"" "$file" | head -1 | sed 's/.*: *"\([^"]*\)".*/\1/'
  fi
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

# Track current branch
if [ -f "$PRD_FILE" ]; then
  CURRENT_BRANCH=$(get_json_field "$PRD_FILE" "branchName")
  if [ -n "$CURRENT_BRANCH" ]; then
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
