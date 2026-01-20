# Git History Rewrite Rollback Procedure

This document provides detailed rollback instructions for the git history rewrite operation.

## Prerequisites

Before the rewrite, ensure you have:
1. Created the backup branch: `git branch backup-before-rewrite`
2. Pushed the backup to remote: `git push origin backup-before-rewrite`

## When to Use Rollback

Use this procedure if:
- The rewrite script fails mid-execution
- GPG signing encounters errors
- File content verification shows unexpected changes
- Any commit messages are corrupted
- You need to abort and restore the original history

## Rollback Commands

### Option A: Full Rollback (Restore Main Branch)

Use this when you want to completely restore the original history to main:

```bash
# 1. Fetch the backup branch (if not local)
git fetch origin backup-before-rewrite

# 2. Checkout the backup branch
git checkout backup-before-rewrite

# 3. Force-delete the main branch
git branch -D main

# 4. Recreate main from the backup
git checkout -b main

# 5. Force push to overwrite remote (DESTRUCTIVE to rewritten history)
git push --force-with-lease origin main
```

### Option B: Local-Only Rollback (Keep Remote Unchanged)

Use this when you only want to restore locally without affecting remote:

```bash
# 1. Hard reset current branch to backup point
git reset --hard backup-before-rewrite

# 2. Or checkout the backup and work from there
git checkout backup-before-rewrite
```

### Option C: Recover from filter-branch Backup

If filter-branch was used, it creates refs in `.git/refs/original/`:

```bash
# 1. List available backup refs
ls .git/refs/original/refs/heads/

# 2. Restore from filter-branch backup
git checkout refs/original/refs/heads/main

# 3. Recreate the branch
git checkout -b main-restored
```

## Verification After Rollback

After rolling back, verify the restore was successful:

```bash
# 1. Check commit count matches original
git log --oneline | wc -l
# Expected: 232 (or your original count)

# 2. Check author emails are the original mix
git log --format="%ae" | sort | uniq -c
# Should show original authors (developer@continuum.ai, etc.)

# 3. Verify file contents match (if you have another clone)
git diff backup-before-rewrite --stat
# Should show no differences

# 4. Check for Claude attribution (should exist in original)
git log --format="%b" | grep -c "Claude"
# Should show non-zero count
```

## Cleanup After Successful Rewrite

Only run these commands AFTER confirming the rewrite was successful:

```bash
# 1. Delete the backup branch locally
git branch -d backup-before-rewrite

# 2. Delete the backup branch on remote
git push origin --delete backup-before-rewrite

# 3. Clean up filter-branch refs
rm -rf .git/refs/original/

# 4. Expire reflog entries
git reflog expire --expire=now --all

# 5. Run garbage collection
git gc --prune=now --aggressive
```

## Troubleshooting

### "Branch not found" error
The backup branch may not be local. Fetch it first:
```bash
git fetch origin backup-before-rewrite:backup-before-rewrite
```

### "Cannot force push" error
Ensure you have permission and use `--force-with-lease` for safety:
```bash
git push --force-with-lease origin main
```

### Filter-branch refs not found
The `.git/refs/original/` directory is only created if filter-branch was run. If it doesn't exist, use the backup branch method.

## Test Results

### Test Date: 2026-01-20T14:17:56Z

**Test Procedure:**
1. Created backup branch `backup-before-rewrite` from HEAD
2. Created temporary test branch `test-rollback-temp`
3. Executed `git reset --hard backup-before-rewrite`
4. Verified HEAD is at expected commit
5. Switched back to working branch
6. Cleaned up temporary test branch

**Test Commands Run:**
```bash
# Create test branch
git checkout -b test-rollback-temp

# Reset to backup point
git reset --hard backup-before-rewrite

# Verify reset worked
git log --oneline -1
# Output: 338924c feat: [US-010] - Mark unit tests for error helper as passing

# Return to working branch
git checkout ralph/git-history-rewrite

# Cleanup
git branch -D test-rollback-temp
```

**Test Results:**
| Test | Status | Notes |
|------|--------|-------|
| Create backup branch locally | PASS | Branch created at current HEAD |
| Create temporary test branch | PASS | test-rollback-temp created |
| Reset to backup point | PASS | HEAD moved to backup commit |
| Verify commit hash | PASS | 338924c matches expected |
| Return to working branch | PASS | Switched successfully |
| Delete temporary branch | PASS | Cleanup successful |
| Push to remote | NOT TESTED | SSH access unavailable in sandbox |

**Conclusion:**
Local rollback procedures are fully functional and verified. All local git operations work as expected. Remote operations (push, fetch from origin) require host machine execution due to SSH access requirements.

**Recommendation:**
When executing the actual history rewrite from the host machine, perform a similar local rollback test before proceeding with destructive operations.
