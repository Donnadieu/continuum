# Plan: Rewrite Git History for Proper Attribution and Signing

## Summary

Rewrite all 301 commits to:
1. Change author from `Developer <developer@continuum.ai>` to `Omar Donnadieu M <donnadieu.86@gmail.com>` (184 commits affected)
2. Strip Claude attribution (`Co-Authored-By: Claude`, `🤖 Generated with...`) from commit messages
3. GPG-sign all commits with key `02222777F326E42FBC8B2468ABAFD67086BDA7E0`
4. Preserve all file contents exactly as-is

## Current State

- **Total commits**: 301
- **Author breakdown**:
  - 184 from `developer@continuum.ai` → CHANGE
  - 32 from `omar.donnadieu@andela.com` → CHANGE
  - 20 from Replit noreply → CHANGE
  - 2 from `donnadieu.86@gmail.com` → KEEP (already correct)
- **First commit**: `002ef73 Initial commit`
- **Git config**: Local config in `.git/config` is visible inside container (GPG signing configured)

## User Decisions

- **Email handling**: Change ALL emails to `donnadieu.86@gmail.com` (236 commits)
- **Message handling**: Strip Claude attribution, keep rest of messages unchanged

## Why Not Use /commit Command

The `/commit` command analyzes the current diff to generate messages. During history rewrite, there's no diff - we're only changing metadata. We'll strip Claude attribution patterns instead of regenerating messages.

## Approach: git filter-branch

Using `git filter-branch` since `git-filter-repo` is not installed. This will:
1. Rewrite author/committer for matching emails
2. Filter commit messages to remove Claude attribution
3. Re-sign each commit

## Safety Measures

1. **Create backup branch**: `git branch backup-before-rewrite`
2. **Push backup to remote**: `git push origin backup-before-rewrite`
3. **Verify after rewrite**: Compare file trees to ensure no changes
4. **Test script on single commit first** before running on full history

## Execution Steps

### Step 1: Create Backups (from host, not container)
```bash
git branch backup-before-rewrite
git push origin backup-before-rewrite
```

### Step 2: Create the Rewrite Script
Create `rewrite-history.sh`:
```bash
#!/bin/bash
export GPG_TTY=$(tty)

git filter-branch -f --env-filter '
# Change ALL emails to the new identity (except already correct ones)
if [ "$GIT_AUTHOR_EMAIL" != "donnadieu.86@gmail.com" ]; then
    export GIT_AUTHOR_NAME="Omar Donnadieu M"
    export GIT_AUTHOR_EMAIL="donnadieu.86@gmail.com"
fi
if [ "$GIT_COMMITTER_EMAIL" != "donnadieu.86@gmail.com" ]; then
    export GIT_COMMITTER_NAME="Omar Donnadieu M"
    export GIT_COMMITTER_EMAIL="donnadieu.86@gmail.com"
fi
' --msg-filter '
sed -e "/^🤖 Generated with \[Claude Code\]/d" \
    -e "/^Co-Authored-By: Claude/d" \
    -e "/^$/N;/^\n$/d"
' --commit-filter '
git commit-tree -S "$@"
' -- --all
```

### Step 3: Run from Host (not container)
Must run from host because:
- GPG keys are on host
- GPG passphrase prompt needs real TTY
- Container GPG mount is read-only

```bash
cd ~/Repos/continuum
export GPG_TTY=$(tty)
chmod +x rewrite-history.sh
./rewrite-history.sh
```

### Step 4: Verify No File Changes
```bash
# Compare file tree with backup
git diff backup-before-rewrite --stat
# Should show nothing - only metadata changed
```

### Step 5: Force Push (DESTRUCTIVE)
```bash
git push --force-with-lease origin --all
```

### Step 6: Cleanup
```bash
# Remove filter-branch backup refs
rm -rf .git/refs/original/
git reflog expire --expire=now --all
git gc --prune=now
```

## Files to Create

- `/workspace/rewrite-history.sh` - The history rewrite script

## Verification

1. `git log --format="%ae" | sort | uniq -c` - Should show ONLY `donnadieu.86@gmail.com`
2. `git log --format="%b" | grep -E "Claude|🤖"` - Should return nothing
3. `git log --show-signature -1` - Should show valid GPG signature
4. `git diff backup-before-rewrite` - Should be empty (no file changes)
5. `git log --oneline | wc -l` - Should still be 301 commits

## Risks

- **Force push rewrites remote history** - Anyone with local clones will need to re-clone
- **GPG signing may fail mid-process** - Script will stop, can resume
- **Backup branch is essential** - Can restore if anything goes wrong

## Rollback Plan

If anything goes wrong:
```bash
git checkout backup-before-rewrite
git branch -D main  # or current branch
git checkout -b main
git push --force origin main
```
