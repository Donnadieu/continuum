# Branch Operations

Git branch strategy for epic development and parallel agent execution.

## Branch Strategy Overview

Uses a hierarchical branch structure for organizing work:

- **Epic branches**: `epic/{name}` - Main branch for an entire epic
- **Stream branches**: `epic/{name}/stream-a`, `epic/{name}/stream-b`, etc. - Parallel work streams within an epic
- **Working directory**: Single main repository (no separate directories)

## Branch Lifecycle

### 1. Creating an Epic Branch

Always start from a clean, updated main branch:

```bash
# Ensure main is up to date
git checkout main
git pull origin main

# Create epic branch
git checkout -b epic/{name}

# Push to remote
git push -u origin epic/{name}
```

### 2. Working on Epic Branch

For single-agent work or sequential tasks:

```bash
# Switch to epic branch
git checkout epic/{name}

# Make changes
# ... edit files ...

# Commit with issue reference
git add {files}
git commit -m "Issue #{number}: {specific change}"

# Push to remote
git push origin epic/{name}
```

### 3. Creating Stream Branches (for parallel work)

When multiple agents work in parallel:

```bash
# Start from epic branch
git checkout epic/{name}
git pull origin epic/{name}

# Create stream branch for Agent A
git checkout -b epic/{name}/stream-a
git push -u origin epic/{name}/stream-a

# Return to epic branch for Agent B
git checkout epic/{name}
git checkout -b epic/{name}/stream-b
git push -u origin epic/{name}/stream-b

# Continue for additional streams...
```

### 4. Working on Stream Branches

Each agent works on their assigned stream:

```bash
# Agent switches to their stream
git checkout epic/{name}/stream-a

# Make changes
# ... edit files ...

# Commit atomically
git add src/api/users.ts src/api/users.test.ts
git commit -m "Issue #1234: Add user CRUD endpoints"

# Push to remote
git push origin epic/{name}/stream-a
```

### 5. Merging Stream Branches

After streams are complete, merge back to epic branch:

```bash
# Switch to epic branch
git checkout epic/{name}
git pull origin epic/{name}

# Merge first stream
git merge epic/{name}/stream-a --no-ff -m "Merge stream-a: Database layer"

# Merge second stream
git merge epic/{name}/stream-b --no-ff -m "Merge stream-b: API layer"

# Resolve any conflicts (human intervention)
# ... resolve conflicts if needed ...

# Push merged result
git push origin epic/{name}

# Delete stream branches locally
git branch -d epic/{name}/stream-a epic/{name}/stream-b

# Delete stream branches remotely
git push origin --delete epic/{name}/stream-a epic/{name}/stream-b
```

### 6. Merging Epic to Main

When epic is complete and tested:

```bash
# Switch to main
git checkout main
git pull origin main

# Merge epic with no-fast-forward (preserves history)
git merge epic/{name} --no-ff -m "Merge epic: {name}"

# Push to main
git push origin main

# Delete epic branch locally
git branch -d epic/{name}

# Delete epic branch remotely
git push origin --delete epic/{name}
```

## Branch Naming Conventions

### Epic Branches

- Format: `epic/{feature-name}`
- Examples:
  - `epic/user-authentication`
  - `epic/payment-integration`
  - `epic/dashboard-redesign`
- Use kebab-case for feature names
- Be descriptive but concise

### Stream Branches

- Format: `epic/{feature-name}/stream-{identifier}`
- Identifiers: `a`, `b`, `c`, etc. OR descriptive names
- Examples:
  - `epic/user-authentication/stream-a`
  - `epic/user-authentication/stream-database`
  - `epic/user-authentication/stream-api`
- Descriptive names preferred for clarity

## Parallel Work Coordination

### File-Level Parallelism

Agents working on different files never conflict:

```bash
# Agent A works on database
git checkout epic/auth/stream-a
# Modifies: src/db/*, migrations/*

# Agent B works on API (simultaneously)
git checkout epic/auth/stream-b
# Modifies: src/api/*

# No conflicts when merging!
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

### Synchronization Points

Agents should sync regularly:

```bash
# Before starting new work
git checkout epic/{name}/stream-a
git pull origin epic/{name}/stream-a

# Check epic branch for updates from other streams
git fetch origin epic/{name}
git log HEAD..origin/epic/{name}

# Periodically (every 30 minutes)
git pull origin epic/{name}/stream-a
```

## Commit Guidelines

### Commit Message Format

All commits must follow this pattern:

```
Issue #{number}: {specific change description}
```

Examples:

- `Issue #1234: Add user authentication schema`
- `Issue #1235: Implement login endpoint`
- `Issue #1236: Add authentication tests`

### Atomic Commits

Keep commits focused and small:

**Good - Single purpose:**

```bash
git add src/api/users.ts src/api/users.test.ts
git commit -m "Issue #1234: Add user CRUD endpoints"
```

**Bad - Mixed concerns:**

```bash
git add src/api/* src/db/* src/ui/*
git commit -m "Issue #1234: Multiple changes"
```

### Commit Frequency

- Commit early and often
- After each logical change
- Before switching contexts
- At least once per hour of work

## Conflict Resolution

### Detecting Conflicts

Conflicts occur during merge:

```bash
git merge epic/auth/stream-a
# Auto-merging src/types/index.ts
# CONFLICT (content): Merge conflict in src/types/index.ts
```

### Resolution Process

1. **Agent detects conflict**: Reports to human
2. **Human reviews**: Examines conflicting changes
3. **Human resolves**: Edits files to resolve conflicts
4. **Complete merge**:
   ```bash
   git add src/types/index.ts
   git commit -m "Resolve conflicts between stream-a and stream-b"
   ```

**Never**: Let agents attempt automatic resolution

## Branch Protection

### Epic Branch Protection

When working on important features:

- Require pull request reviews before merging to main
- Require status checks to pass (tests, linting)
- Prevent force pushes
- Require linear history (no-ff merges)

### Stream Branch Freedom

Stream branches can be more flexible:

- Allow direct pushes
- No review required
- Can be rebased if needed
- Deleted after merging to epic

## Common Patterns

### Starting Work on Epic

```bash
git checkout main
git pull origin main
git checkout -b epic/feature-name
git push -u origin epic/feature-name
```

### Adding a Work Stream

```bash
git checkout epic/feature-name
git pull origin epic/feature-name
git checkout -b epic/feature-name/stream-a
git push -u origin epic/feature-name/stream-a
```

### Completing a Stream

```bash
# Final commit
git add .
git commit -m "Issue #123: Complete database layer"
git push origin epic/feature-name/stream-a

# Switch to epic branch
git checkout epic/feature-name
git merge epic/feature-name/stream-a --no-ff
git push origin epic/feature-name
git branch -d epic/feature-name/stream-a
git push origin --delete epic/feature-name/stream-a
```

### Completing an Epic

```bash
git checkout main
git pull origin main
git merge epic/feature-name --no-ff
git push origin main
git branch -d epic/feature-name
git push origin --delete epic/feature-name
```

## Troubleshooting

### Branch Already Exists

```bash
# Delete old branch if stale
git branch -D epic/feature-name
git push origin --delete epic/feature-name

# Or switch to existing branch
git checkout epic/feature-name
```

### Uncommitted Changes

```bash
# Stash changes
git stash

# Switch branches
git checkout other-branch

# Restore changes
git stash pop
```

### Out of Sync with Remote

```bash
# Fetch latest
git fetch origin

# Rebase on remote
git rebase origin/epic/feature-name

# If conflicts, resolve and continue
git rebase --continue
```

### Accidentally Committed to Wrong Branch

```bash
# Note the commit SHA
git log -1  # Copy SHA

# Reset current branch
git reset --hard HEAD~1

# Switch to correct branch
git checkout correct-branch

# Cherry-pick the commit
git cherry-pick {SHA}
```

## Best Practices

1. **Always start from updated main**: Prevents conflicts later
2. **Use descriptive branch names**: Makes purpose clear
3. **Commit frequently**: Smaller commits are easier to merge
4. **Push regularly**: Backs up work and enables collaboration
5. **Delete after merge**: Keeps repository clean
6. **Use --no-ff for merges**: Preserves branch history
7. **Never force push to epic branches**: Causes synchronization issues
8. **Coordinate on shared files**: Prevents conflicts
9. **Keep stream branches short-lived**: Merge within 1-2 days
10. **Clean up stale branches**: Regularly prune deleted branches
