---
allowed-tools: Bash, Read, Write, LS
---

# Epic Close

Mark an epic as complete when all tasks are done.

## Usage

```
/pm:epic-close <epic_name>
```

## Instructions

### 1. Verify All Tasks Complete

Check all task files in `.claude/epics/$ARGUMENTS/`:

- Verify all have `status: closed` in frontmatter
- If any open tasks found: "❌ Cannot close epic. Open tasks remain: {list}"

### 2. Check for Active Worktree

```bash
# Check if worktree still exists
if git worktree list | grep -q "epic-$ARGUMENTS"; then
  echo "⚠️ Worktree still exists: ../epic-$ARGUMENTS"
  echo "Run /pm:epic-merge $ARGUMENTS to merge and cleanup first"
  echo "Or remove manually: git worktree remove ../epic-$ARGUMENTS"
fi
```

### 3. Update Epic Status

Get current datetime: `date -u +"%Y-%m-%dT%H:%M:%SZ"`

Update epic.md frontmatter:

```yaml
status: completed
progress: 100%
updated: {current_datetime}
completed: {current_datetime}
```

### 4. Update PRD Status

If epic references a PRD, update its status to "complete".

### 5. Close Epic on GitHub

If epic has GitHub issue:

```bash
gh issue close {epic_issue_number} --comment "✅ Epic completed - all tasks done"
```

### 6. Cleanup Worktree (if exists)

```bash
# Remove worktree if still present
if git worktree list | grep -q "epic-$ARGUMENTS"; then
  git worktree remove ../epic-$ARGUMENTS
  echo "✅ Worktree removed: ../epic-$ARGUMENTS"
fi

# Delete branch if exists
if git branch --list "epic/$ARGUMENTS" | grep -q "epic/$ARGUMENTS"; then
  git branch -d epic/$ARGUMENTS
  git push origin --delete epic/$ARGUMENTS 2>/dev/null || true
  echo "✅ Branch deleted: epic/$ARGUMENTS"
fi

# Prune stale references
git worktree prune
```

### 7. Archive Option

Ask user: "Archive completed epic? (yes/no)"

If yes:

- Move epic directory to `.claude/epics/.archived/{epic_name}/`
- Create archive summary with completion date

### 8. Output

```
✅ Epic closed: $ARGUMENTS
  Tasks completed: {count}
  Duration: {days_from_created_to_completed}
  Worktree: {removed|not present}
  Branch: {deleted|not present}

{If archived}: Archived to .claude/epics/.archived/

Next epic: Run /pm:next to see priority work
```

## Important Notes

Only close epics with all tasks complete.
Preserve all data when archiving.
Update related PRD status.
Clean up worktree and branch if they exist.
