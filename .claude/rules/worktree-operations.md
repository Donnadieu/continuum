# Worktree Operations

Git worktree strategy for epic development and parallel agent execution.

## Worktree Strategy Overview

Uses worktrees to isolate epic work from the main repository:

- **Main repo**: `/path/to/repo` - Stays on main branch, clean working tree
- **Epic worktree**: `/path/to/epic-{name}` - Dedicated directory for epic work
- **All parallel agents**: Work in the same epic worktree (file-level isolation)

## Why Worktrees Over Branches?

| Aspect | Branch-Based | Worktree-Based |
|--------|--------------|----------------|
| Main repo | Gets dirty during epic work | Stays clean on main |
| Parallel agents | Must switch branches | Work simultaneously in same dir |
| Conflicts | Branch switching can lose state | No switching, no state loss |
| Visibility | `git status` shows epic changes | `git status` shows only main changes |
| Cleanup | Delete branches | Remove worktree + delete branch |

## Worktree Lifecycle

### 1. Creating an Epic Worktree

Start from a clean, updated main branch:

```bash
# Ensure main is up to date
git checkout main
git pull origin main

# Create worktree with new branch
git worktree add ../epic-{name} -b epic/{name}

# Push branch to remote
cd ../epic-{name}
git push -u origin epic/{name}

echo "Created worktree: ../epic-{name} on branch epic/{name}"
```

### 2. Working in the Worktree

All epic work happens in the worktree directory:

```bash
# Navigate to worktree
cd ../epic-{name}

# Make changes (all agents work here)
# ... edit files ...

# Commit with issue reference
git add {files}
git commit -m "Issue #{number}: {specific change}"

# Push to remote
git push origin epic/{name}
```

### 3. Parallel Agent Coordination

Multiple agents work in the same worktree simultaneously:

```bash
# Agent A modifies backend files
cd ../epic-{name}
# Modifies: backend/api/*, backend/models/*

# Agent B modifies frontend files (simultaneously)
cd ../epic-{name}
# Modifies: frontend/components/*, frontend/pages/*

# No conflicts - working on different files!
```

### 4. Merging Worktree to Main

When epic is complete:

```bash
# Return to main repo
cd /path/to/repo

# Ensure main is up to date
git checkout main
git pull origin main

# Merge epic branch (use --no-ff to preserve history)
git merge epic/{name} --no-ff -m "Merge epic: {name}"

# Push to main
git push origin main
```

### 5. Cleanup

After successful merge:

```bash
# Remove worktree
git worktree remove ../epic-{name}

# Delete branch locally
git branch -d epic/{name}

# Delete branch remotely
git push origin --delete epic/{name}

# Prune any stale worktree references
git worktree prune
```

## Worktree Naming Convention

### Epic Worktrees

- Format: `../epic-{feature-name}`
- Located in parent directory of main repo
- Examples:
  - `../epic-user-authentication`
  - `../epic-payment-integration`
  - `../epic-dashboard-redesign`

### Branch Names

- Format: `epic/{feature-name}`
- Same name as worktree but with `epic/` prefix
- Examples:
  - `epic/user-authentication`
  - `epic/payment-integration`
  - `epic/dashboard-redesign`

## Parallel Work Coordination

### File-Level Isolation

Agents working on different files never conflict:

```
Epic Worktree: ../epic-auth/
├── Agent A works on: backend/api/*.rb
├── Agent B works on: frontend/components/*.tsx
└── Agent C works on: test/integration/*.spec.ts

All agents commit independently. No merge conflicts.
```

### Handling Shared Files

When agents need to modify the same file:

**Option 1: Sequential work**

- Agent A completes and commits first
- Agent B pulls, then makes their changes

**Option 2: Explicit coordination**

- Agents communicate which files they're modifying
- One agent waits for the other to commit

**Never**: Attempt automatic merge conflict resolution

### Synchronization

Agents should sync regularly:

```bash
# Pull latest changes from remote
cd ../epic-{name}
git pull origin epic/{name}

# Check for uncommitted changes from other agents
git status
```

## Common Operations

### Check Active Worktrees

```bash
git worktree list
```

Output:
```
/path/to/repo          abc1234 [main]
/path/to/epic-feature  def5678 [epic/feature]
```

### Check Worktree Status

```bash
cd ../epic-{name}
git status
```

### Switching Between Worktrees

```bash
# Go to main repo
cd /path/to/repo

# Go to epic worktree
cd ../epic-{name}
```

### View Worktree Commits

```bash
cd ../epic-{name}
git log --oneline -10
```

## Error Handling

### Worktree Already Exists

```bash
# Check existing worktrees
git worktree list

# Remove stale worktree
git worktree remove ../epic-{name}

# Or prune all stale references
git worktree prune

# Then create new worktree
git worktree add ../epic-{name} -b epic/{name}
```

### Branch Already Exists

```bash
# If branch exists, use it with existing worktree
git worktree add ../epic-{name} epic/{name}

# Or delete and recreate
git branch -D epic/{name}
git worktree add ../epic-{name} -b epic/{name}
```

### Uncommitted Changes in Worktree

```bash
cd ../epic-{name}

# Stash changes
git stash

# Or commit them
git add .
git commit -m "WIP: uncommitted changes"
```

### Merge Conflicts

```bash
# During merge to main
git merge epic/{name}

# If conflicts:
git status  # Shows conflicted files

# Resolve manually, then:
git add {resolved-files}
git commit

# Or abort:
git merge --abort
```

## Best Practices

1. **One worktree per epic** - Don't create nested worktrees
2. **Keep main clean** - Never work directly in main repo during epic development
3. **Commit frequently** - Smaller commits are easier to track and merge
4. **Push regularly** - Backs up work and enables visibility
5. **Use meaningful commit messages** - Reference issue numbers
6. **Coordinate on shared files** - Communicate with other agents
7. **Clean up after merge** - Remove worktrees and delete branches
8. **Never force push** - Causes synchronization issues
9. **Pull before starting work** - Get latest changes
10. **Check status before committing** - Verify what's being committed

## Quick Reference

### Create Worktree
```bash
git worktree add ../epic-{name} -b epic/{name}
```

### List Worktrees
```bash
git worktree list
```

### Remove Worktree
```bash
git worktree remove ../epic-{name}
```

### Prune Stale References
```bash
git worktree prune
```

### Full Cleanup After Merge
```bash
git worktree remove ../epic-{name}
git branch -d epic/{name}
git push origin --delete epic/{name}
git worktree prune
```
