#!/bin/bash
# Test script for rewrite-history.sh
# ==================================
# Validates the rewrite script meets acceptance criteria without
# actually running the destructive rewrite operation.
#
# This script checks:
# 1. Script exists and is executable
# 2. Script contains required configuration
# 3. Script uses correct git filter-branch syntax
# 4. Script handles all acceptance criteria
#
# USAGE:
#   ./scripts/test-rewrite-script.sh

SCRIPT_PATH="./scripts/rewrite-history.sh"
PASS=0
FAIL=0

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
NC='\033[0m'

echo "=== Testing rewrite-history.sh ==="
echo ""

check() {
    local desc="$1"
    local result="$2"
    if [ "$result" = "0" ]; then
        echo -e "${GREEN}PASS${NC}: $desc"
        PASS=$((PASS + 1))
    else
        echo -e "${RED}FAIL${NC}: $desc"
        FAIL=$((FAIL + 1))
    fi
}

# Test 1: Script exists
if [ -f "$SCRIPT_PATH" ]; then
    check "Script exists" 0
else
    check "Script exists" 1
    echo "Cannot continue tests without script"
    exit 1
fi

# Test 2: Script is executable
if [ -x "$SCRIPT_PATH" ]; then
    check "Script is executable" 0
else
    check "Script is executable" 1
fi

# Test 3: Defines NEW_NAME variable correctly
if grep -q 'NEW_NAME="Omar Donnadieu M"' "$SCRIPT_PATH"; then
    check "Script defines NEW_NAME='Omar Donnadieu M'" 0
else
    check "Script defines NEW_NAME='Omar Donnadieu M'" 1
fi

# Test 4: Defines NEW_EMAIL variable correctly
if grep -q 'NEW_EMAIL="donnadieu.86@gmail.com"' "$SCRIPT_PATH"; then
    check "Script defines NEW_EMAIL='donnadieu.86@gmail.com'" 0
else
    check "Script defines NEW_EMAIL='donnadieu.86@gmail.com'" 1
fi

# Test 5: Uses GIT_AUTHOR_NAME with NEW_NAME variable
if grep -q 'GIT_AUTHOR_NAME=.*NEW_NAME' "$SCRIPT_PATH"; then
    check "Script sets GIT_AUTHOR_NAME from NEW_NAME" 0
else
    check "Script sets GIT_AUTHOR_NAME from NEW_NAME" 1
fi

# Test 6: Uses GIT_COMMITTER_NAME with NEW_NAME variable
if grep -q 'GIT_COMMITTER_NAME=.*NEW_NAME' "$SCRIPT_PATH"; then
    check "Script sets GIT_COMMITTER_NAME from NEW_NAME" 0
else
    check "Script sets GIT_COMMITTER_NAME from NEW_NAME" 1
fi

# Test 6b: Uses GIT_AUTHOR_EMAIL with NEW_EMAIL variable
if grep -q 'GIT_AUTHOR_EMAIL=.*NEW_EMAIL' "$SCRIPT_PATH"; then
    check "Script sets GIT_AUTHOR_EMAIL from NEW_EMAIL" 0
else
    check "Script sets GIT_AUTHOR_EMAIL from NEW_EMAIL" 1
fi

# Test 6c: Uses GIT_COMMITTER_EMAIL with NEW_EMAIL variable
if grep -q 'GIT_COMMITTER_EMAIL=.*NEW_EMAIL' "$SCRIPT_PATH"; then
    check "Script sets GIT_COMMITTER_EMAIL from NEW_EMAIL" 0
else
    check "Script sets GIT_COMMITTER_EMAIL from NEW_EMAIL" 1
fi

# Test 7: Removes Co-Authored-By: Claude patterns
if grep -q 'Co-Authored-By: Claude' "$SCRIPT_PATH"; then
    check "Script removes 'Co-Authored-By: Claude' lines" 0
else
    check "Script removes 'Co-Authored-By: Claude' lines" 1
fi

# Test 8: Removes Generated with [Claude Code] patterns
if grep -q 'Generated with \[Claude Code\]' "$SCRIPT_PATH"; then
    check "Script removes 'Generated with [Claude Code]' lines" 0
else
    check "Script removes 'Generated with [Claude Code]' lines" 1
fi

# Test 9: GPG-signs commits with correct key
if grep -q '02222777F326E42FBC8B2468ABAFD67086BDA7E0' "$SCRIPT_PATH"; then
    check "Script references correct GPG key" 0
else
    check "Script references correct GPG key" 1
fi

# Test 10: Uses git commit-tree -S for GPG signing
if grep -q 'git commit-tree -S' "$SCRIPT_PATH"; then
    check "Script GPG-signs each commit with 'git commit-tree -S'" 0
else
    check "Script GPG-signs each commit with 'git commit-tree -S'" 1
fi

# Test 11: Uses git filter-branch
if grep -q 'git filter-branch' "$SCRIPT_PATH"; then
    check "Script uses git filter-branch" 0
else
    check "Script uses git filter-branch" 1
fi

# Test 12: Uses --env-filter for identity changes
if grep -q '\-\-env-filter' "$SCRIPT_PATH"; then
    check "Script uses --env-filter for identity changes" 0
else
    check "Script uses --env-filter for identity changes" 1
fi

# Test 13: Uses --msg-filter for message cleanup
if grep -q '\-\-msg-filter' "$SCRIPT_PATH"; then
    check "Script uses --msg-filter for message cleanup" 0
else
    check "Script uses --msg-filter for message cleanup" 1
fi

# Test 14: Uses --commit-filter for GPG signing
if grep -q '\-\-commit-filter' "$SCRIPT_PATH"; then
    check "Script uses --commit-filter for GPG signing" 0
else
    check "Script uses --commit-filter for GPG signing" 1
fi

# Test 15: Checks for backup branch before running
if grep -q 'backup-before-rewrite' "$SCRIPT_PATH"; then
    check "Script checks for backup branch" 0
else
    check "Script checks for backup branch" 1
fi

# Test 16: Sets GPG_TTY for passphrase prompts
if grep -q 'GPG_TTY=$(tty)' "$SCRIPT_PATH"; then
    check "Script sets GPG_TTY for passphrase prompts" 0
else
    check "Script sets GPG_TTY for passphrase prompts" 1
fi

# Test 17: Includes verification steps
if grep -q 'git log --show-signature' "$SCRIPT_PATH"; then
    check "Script includes GPG verification step" 0
else
    check "Script includes GPG verification step" 1
fi

# Test 18: Includes file diff check
if grep -q 'git diff backup-before-rewrite' "$SCRIPT_PATH"; then
    check "Script includes file diff verification" 0
else
    check "Script includes file diff verification" 1
fi

echo ""
echo "=== Results ==="
echo "Passed: $PASS"
echo "Failed: $FAIL"
echo ""

if [ "$FAIL" -eq 0 ]; then
    echo -e "${GREEN}All tests passed!${NC}"
    exit 0
else
    echo -e "${RED}Some tests failed${NC}"
    exit 1
fi
