#!/bin/bash
# Sync bundled components with their external sources
# Run this before publishing or after updating external sources
#
# Usage: ./sync-bundle.sh [--verify-only]
#
# The ralph-advanced plugin bundles several components that should be kept
# identical to their external versions. This script syncs them.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$PLUGIN_DIR/../../.." && pwd)"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Parse arguments
VERIFY_ONLY=false
if [[ "${1:-}" == "--verify-only" ]]; then
  VERIFY_ONLY=true
fi

echo "Ralph Advanced Bundle Sync"
echo "=========================="
echo ""
echo "Plugin directory: $PLUGIN_DIR"
echo "Repository root:  $REPO_ROOT"
echo ""

# Track errors
ERRORS=0

# Function to sync a file
sync_file() {
  local source="$1"
  local target="$2"
  local name="$3"

  if [[ ! -f "$source" ]]; then
    printf "${RED}ERROR${NC}: Source file not found: %s\n" "$source"
    ERRORS=$((ERRORS + 1))
    return 1
  fi

  if $VERIFY_ONLY; then
    # Verify mode: check if files are identical
    if [[ ! -f "$target" ]]; then
      printf "${RED}MISSING${NC}: %s (target does not exist)\n" "$name"
      ERRORS=$((ERRORS + 1))
    elif ! diff -q "$source" "$target" > /dev/null 2>&1; then
      printf "${RED}DIFFERS${NC}: %s\n" "$name"
      diff --color=always "$source" "$target" | head -20 || true
      echo "..."
      ERRORS=$((ERRORS + 1))
    else
      printf "${GREEN}OK${NC}: %s\n" "$name"
    fi
  else
    # Sync mode: ensure target directory exists before copying
    mkdir -p "$(dirname "$target")"
    cp "$source" "$target"
    printf "${GREEN}SYNCED${NC}: %s\n" "$name"
  fi
}

# Function to sync a directory
sync_dir() {
  local source="$1"
  local target="$2"
  local name="$3"

  if [[ ! -d "$source" ]]; then
    printf "${RED}ERROR${NC}: Source directory not found: %s\n" "$source"
    ERRORS=$((ERRORS + 1))
    return 1
  fi

  if $VERIFY_ONLY; then
    # Verify mode: check files without creating directories
    for file in "$source"/*; do
      if [[ -f "$file" ]]; then
        local filename=$(basename "$file")
        sync_file "$file" "$target/$filename" "$name/$filename"
      fi
    done
  else
    # Sync mode: ensure target directory exists
    mkdir -p "$target"

    # Sync all files in the directory
    for file in "$source"/*; do
      if [[ -f "$file" ]]; then
        local filename=$(basename "$file")
        sync_file "$file" "$target/$filename" "$name/$filename"
      fi
    done
  fi
}

echo "Syncing Commands..."
echo "-------------------"

# Commands
sync_file "$REPO_ROOT/.claude/commands/code-review.md" \
          "$PLUGIN_DIR/.claude/commands/code-review.md" \
          "commands/code-review.md"

sync_file "$REPO_ROOT/.claude/commands/commit.md" \
          "$PLUGIN_DIR/.claude/commands/commit.md" \
          "commands/commit.md"

echo ""
echo "Syncing Skills..."
echo "-----------------"

# Skills
sync_file "$REPO_ROOT/.claude/skills/prd/SKILL.md" \
          "$PLUGIN_DIR/.claude/skills/prd/SKILL.md" \
          "skills/prd/SKILL.md"

sync_file "$REPO_ROOT/.claude/skills/compound-engineering/SKILL.md" \
          "$PLUGIN_DIR/.claude/skills/compound-engineering/SKILL.md" \
          "skills/compound-engineering/SKILL.md"

sync_file "$REPO_ROOT/.claude/skills/dev-browser/SKILL.md" \
          "$PLUGIN_DIR/.claude/skills/dev-browser/SKILL.md" \
          "skills/dev-browser/SKILL.md"

echo ""
echo "Syncing Ralph Simple..."
echo "-----------------------"

# Ralph Simple (specific files, not the whole directory)
sync_file "$REPO_ROOT/.claude/plugins/ralph-simple/ralph.sh" \
          "$PLUGIN_DIR/ralph-simple/ralph.sh" \
          "ralph-simple/ralph.sh"

sync_file "$REPO_ROOT/.claude/plugins/ralph-simple/prompt.md" \
          "$PLUGIN_DIR/ralph-simple/prompt.md" \
          "ralph-simple/prompt.md"

echo ""
echo "=========================="

if [[ $ERRORS -gt 0 ]]; then
  if $VERIFY_ONLY; then
    printf "${RED}Verification failed${NC}: %d files differ\n" "$ERRORS"
    echo ""
    echo "Run without --verify-only to sync files:"
    echo "  $0"
  else
    printf "${RED}Sync completed with %d errors${NC}\n" "$ERRORS"
  fi
  exit 1
else
  if $VERIFY_ONLY; then
    printf "${GREEN}Verification passed${NC}: All files are identical\n"
  else
    printf "${GREEN}Bundle synced successfully${NC}\n"
  fi
fi
