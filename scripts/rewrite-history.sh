#!/bin/bash
# Git History Rewrite Script
# ===========================
# Rewrites git history to:
# 1. Change all author/committer emails to donnadieu.86@gmail.com
# 2. Change all author/committer names to Omar Donnadieu M
# 3. Remove Claude AI attribution lines from commit messages
# 4. GPG-sign all commits
# 5. Preserve original timestamps and file contents
#
# USAGE:
#   Run from the repository root on the HOST machine (not container):
#   ./scripts/rewrite-history.sh
#
# PREREQUISITES:
#   - GPG key 02222777F326E42FBC8B2468ABAFD67086BDA7E0 must be available
#   - backup-before-rewrite branch should exist (run US-001 first)
#
# WARNING: This rewrites git history. Ensure backup exists before running!

set -e

# Configuration
NEW_NAME="Omar Donnadieu M"
NEW_EMAIL="donnadieu.86@gmail.com"
GPG_KEY="02222777F326E42FBC8B2468ABAFD67086BDA7E0"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}=== Git History Rewrite Script ===${NC}"
echo ""

# Check we're in a git repository
if ! git rev-parse --is-inside-work-tree > /dev/null 2>&1; then
    echo -e "${RED}ERROR: Not in a git repository${NC}"
    exit 1
fi

# Check backup branch exists
if ! git rev-parse --verify backup-before-rewrite > /dev/null 2>&1; then
    echo -e "${RED}ERROR: Backup branch 'backup-before-rewrite' does not exist${NC}"
    echo "Create it first: git branch backup-before-rewrite"
    echo "Then push to remote: git push origin backup-before-rewrite"
    exit 1
fi

# Check GPG key is available
if ! gpg --list-secret-keys "$GPG_KEY" > /dev/null 2>&1; then
    echo -e "${YELLOW}WARNING: GPG key $GPG_KEY not found in secret keyring${NC}"
    echo "GPG signing may fail. Continue? (y/N)"
    read -r response
    if [[ ! "$response" =~ ^[Yy]$ ]]; then
        echo "Aborted."
        exit 1
    fi
fi

# Set GPG_TTY for passphrase prompt
export GPG_TTY=$(tty)

echo "Configuration:"
echo "  New Name: $NEW_NAME"
echo "  New Email: $NEW_EMAIL"
echo "  GPG Key: $GPG_KEY"
echo ""

# Count commits before
COMMIT_COUNT=$(git rev-list --count HEAD)
echo "Total commits to process: $COMMIT_COUNT"
echo ""

# Confirm before proceeding
echo -e "${YELLOW}WARNING: This will rewrite ALL git history.${NC}"
echo "Make sure backup-before-rewrite is pushed to remote!"
echo ""
echo "Continue? (y/N)"
read -r response
if [[ ! "$response" =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 0
fi

echo ""
echo -e "${GREEN}Starting history rewrite...${NC}"
echo ""

# Run git filter-branch with:
# --env-filter: Change author/committer identity
# --msg-filter: Remove Claude attribution lines
# --commit-filter: GPG-sign each commit
git filter-branch -f \
    --env-filter '
        # Change author if not already correct
        if [ "$GIT_AUTHOR_EMAIL" != "'"$NEW_EMAIL"'" ]; then
            export GIT_AUTHOR_NAME="'"$NEW_NAME"'"
            export GIT_AUTHOR_EMAIL="'"$NEW_EMAIL"'"
        fi
        # Change committer if not already correct
        if [ "$GIT_COMMITTER_EMAIL" != "'"$NEW_EMAIL"'" ]; then
            export GIT_COMMITTER_NAME="'"$NEW_NAME"'"
            export GIT_COMMITTER_EMAIL="'"$NEW_EMAIL"'"
        fi
    ' \
    --msg-filter '
        # Remove Claude attribution lines from commit messages
        # - Lines starting with "Co-Authored-By: Claude"
        # - Lines containing "Generated with [Claude Code]"
        # Also clean up any resulting double blank lines
        sed -e "/^Co-Authored-By: Claude/d" \
            -e "/Generated with \[Claude Code\]/d" \
            -e "/^$/N;/^\n$/d"
    ' \
    --commit-filter '
        # GPG-sign each commit
        git commit-tree -S "$@"
    ' \
    -- --all

echo ""
echo -e "${GREEN}=== History rewrite complete ===${NC}"
echo ""

# Verification
echo "Verification:"
echo ""

# Check all emails are now correct
echo "1. Email verification:"
UNIQUE_EMAILS=$(git log --format="%ae" | sort | uniq -c)
echo "$UNIQUE_EMAILS"
echo ""

# Check for remaining Claude patterns
echo "2. Claude attribution check:"
CLAUDE_PATTERNS=$(git log --format="%B" | grep -E "(Co-Authored-By: Claude|Generated with \[Claude Code\])" || echo "None found - GOOD!")
echo "$CLAUDE_PATTERNS"
echo ""

# Check latest commit signature
echo "3. GPG signature verification (latest commit):"
git log --show-signature -1 --oneline 2>&1 | head -5
echo ""

# Check no file changes
echo "4. File diff against backup:"
FILE_CHANGES=$(git diff backup-before-rewrite --stat 2>/dev/null || echo "Cannot compare - backup not accessible")
if [ -z "$FILE_CHANGES" ]; then
    echo "No file changes - GOOD!"
else
    echo "$FILE_CHANGES"
fi
echo ""

# Count commits after
COMMIT_COUNT_AFTER=$(git rev-list --count HEAD)
echo "5. Commit count:"
echo "   Before: $COMMIT_COUNT"
echo "   After:  $COMMIT_COUNT_AFTER"
if [ "$COMMIT_COUNT" = "$COMMIT_COUNT_AFTER" ]; then
    echo "   Status: GOOD (no commits lost)"
else
    echo -e "   ${RED}WARNING: Commit count changed!${NC}"
fi
echo ""

echo -e "${GREEN}=== Done ===${NC}"
echo ""
echo "Next steps:"
echo "1. Review the verification output above"
echo "2. If everything looks good, force push: git push --force-with-lease origin --all"
echo "3. Then cleanup: rm -rf .git/refs/original/ && git reflog expire --expire=now --all && git gc --prune=now"
