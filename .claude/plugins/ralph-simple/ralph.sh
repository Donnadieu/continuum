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

  # Run Claude to convert PRD to JSON
  PRD_CONTENT=$(cat "$PRD_INPUT")
  PROMPT_CONTENT=$(cat "$CONVERT_PROMPT")

  # Combine prompt with PRD content and pipe to Claude
  echo -e "${PROMPT_CONTENT}\n\n---\n\n# PRD Content:\n\n${PRD_CONTENT}\n\nIMPORTANT: Output ONLY the raw JSON object. No markdown, no code fences, no explanation, no tables. Start with { and end with }." | \
    claude --dangerously-skip-permissions --print > "$PRD_FILE.tmp" 2>/dev/null

  # Extract JSON from output using jq to validate
  if grep -q '{' "$PRD_FILE.tmp"; then
    # Find first { and extract to matching }
    # Use awk to extract JSON block
    awk '/^{/{p=1} p{print} /^}/{if(p)exit}' "$PRD_FILE.tmp" > "$PRD_FILE.json"

    # Validate JSON with jq
    if jq empty "$PRD_FILE.json" 2>/dev/null; then
      mv "$PRD_FILE.json" "$PRD_FILE"
      rm -f "$PRD_FILE.tmp"
      echo "✅ PRD converted to prd.json"
      # Show summary
      STORY_COUNT=$(jq '.userStories | length' "$PRD_FILE")
      echo "   $STORY_COUNT user stories created"
    else
      # Try to extract JSON more aggressively - find content between first { and last }
      sed -n '/{/,/}/p' "$PRD_FILE.tmp" | head -1000 > "$PRD_FILE.json"
      if jq empty "$PRD_FILE.json" 2>/dev/null; then
        mv "$PRD_FILE.json" "$PRD_FILE"
        rm -f "$PRD_FILE.tmp"
        echo "✅ PRD converted to prd.json"
        STORY_COUNT=$(jq '.userStories | length' "$PRD_FILE")
        echo "   $STORY_COUNT user stories created"
      else
        echo "❌ Failed to extract valid JSON from output"
        echo "Raw output saved to: $PRD_FILE.tmp"
        rm -f "$PRD_FILE.json"
        exit 1
      fi
    fi
  else
    echo "❌ Failed to convert PRD - no JSON output"
    cat "$PRD_FILE.tmp"
    rm -f "$PRD_FILE.tmp"
    exit 1
  fi
fi
PROGRESS_FILE="$SCRIPT_DIR/progress.txt"
ARCHIVE_DIR="$SCRIPT_DIR/archive"
LAST_BRANCH_FILE="$SCRIPT_DIR/.last-branch"

# Archive previous run if branch changed
if [ -f "$PRD_FILE" ] && [ -f "$LAST_BRANCH_FILE" ]; then
  CURRENT_BRANCH=$(jq -r '.branchName // empty' "$PRD_FILE" 2>/dev/null || echo "")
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
  CURRENT_BRANCH=$(jq -r '.branchName // empty' "$PRD_FILE" 2>/dev/null || echo "")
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
