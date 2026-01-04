# Agent Coordination

Rules for multiple agents working in parallel on stream branches within the same epic.

## Parallel Execution Principles

1. **File-level parallelism** - Agents working on different files never conflict
2. **Explicit coordination** - When same file needed, coordinate explicitly
3. **Fail fast** - Surface conflicts immediately, don't try to be clever
4. **Human resolution** - Conflicts are resolved by humans, not agents

## Work Stream Assignment

Each agent is assigned a work stream from the issue analysis:

```yaml
# From {issue}-analysis.md
Stream A: Database Layer
  Branch: epic/{name}/stream-a
  Files: src/db/*, migrations/*
  Agent: backend-specialist

Stream B: API Layer
  Branch: epic/{name}/stream-b
  Files: src/api/*
  Agent: api-specialist
```

Agents should:

- Work on their assigned stream branch
- Only modify files in their assigned patterns

## File Access Coordination

### Check Before Modify

Before modifying a shared file, check if another stream has modified it:

```bash
# Check if file was modified in epic branch
git fetch origin epic/{name}
git diff origin/epic/{name} -- {file}

# If file was modified by another stream, coordinate
if [[ $(git diff origin/epic/{name} -- {file}) ]]; then
  echo "File {file} was modified in epic branch - may need coordination"
  # Pull latest from epic branch
  git checkout epic/{name}
  git pull origin epic/{name}
  # Return to stream and merge
  git checkout epic/{name}/stream-a
  git merge epic/{name}
fi
```

### Atomic Commits

Make commits atomic and focused:

```bash
# Good - Single purpose commit
git add src/api/users.ts src/api/users.test.ts
git commit -m "Issue #1234: Add user CRUD endpoints"

# Bad - Mixed concerns
git add src/api/* src/db/* src/ui/*
git commit -m "Issue #1234: Multiple changes"
```

## Communication Between Agents

### Through Commits

Agents see each other's work through commits:

```bash
# Agent checks what others have done in epic branch
git fetch origin epic/{name}
git log origin/epic/{name} --oneline -10

# Agent pulls latest changes from their stream
git checkout epic/{name}/stream-a
git pull origin epic/{name}/stream-a

# Agent checks epic branch for merged streams
git log origin/epic/{name} --oneline -10
```

### Through Progress Files

Each stream maintains progress:

```markdown
# .claude/epics/{epic}/updates/{issue}/stream-A.md

---

stream: Database Layer
agent: backend-specialist
started: {datetime}
status: in_progress

---

## Completed

- Created user table schema
- Added migration files

## Working On

- Adding indexes

## Blocked

- None
```

### Through Analysis Files

The analysis file is the contract:

```yaml
# Agents read this to understand boundaries
Stream A:
  Branch: epic/{name}/stream-a
  Files: src/db/* # Agent A only touches these
Stream B:
  Branch: epic/{name}/stream-b
  Files: src/api/* # Agent B only touches these
```

## Handling Conflicts

### Conflict Detection

```bash
# If commit fails due to conflict
git commit -m "Issue #1234: Update"
# Error: conflicts exist

# Agent should report and wait
echo "❌ Conflict detected in {files}"
echo "Human intervention needed"
```

### Conflict Resolution

Always defer to humans:

1. Agent detects conflict
2. Agent reports issue
3. Agent pauses work
4. Human resolves
5. Agent continues

Never attempt automatic merge resolution.

## Synchronization Points

### Natural Sync Points

- After each commit
- Before starting new file
- When switching work streams
- Every 30 minutes of work

### Explicit Sync

```bash
# Pull latest changes from stream branch
git checkout epic/{name}/stream-a
git pull --rebase origin epic/{name}/stream-a

# If conflicts, stop and report
if [[ $? -ne 0 ]]; then
  echo "❌ Sync failed - human help needed"
  exit 1
fi

# Also sync with epic branch periodically
git fetch origin epic/{name}
git merge origin/epic/{name}
```

## Agent Communication Protocol

### Status Updates

Agents should update their status regularly:

```bash
# Update progress file every significant step
echo "✅ Completed: Database schema" >> stream-A.md
git add stream-A.md
git commit -m "Progress: Stream A - schema complete"
```

### Coordination Requests

When agents need to coordinate:

```markdown
# In stream-A.md

## Coordination Needed

- Need to update src/types/index.ts
- Will modify after Stream B commits
- ETA: 10 minutes
```

## Parallel Commit Strategy

### No Conflicts Possible

When working on completely different files:

```bash
# These can happen simultaneously
Agent-A: git commit -m "Issue #1234: Update database"
Agent-B: git commit -m "Issue #1235: Update UI"
Agent-C: git commit -m "Issue #1236: Add tests"
```

### Sequential When Needed

When touching shared resources:

```bash
# Agent A commits first
git add src/types/index.ts
git commit -m "Issue #1234: Update type definitions"

# Agent B waits, then proceeds
# (After A's commit)
git pull
git add src/api/users.ts
git commit -m "Issue #1235: Use new types"
```

## Best Practices

1. **Commit early and often** - Smaller commits = fewer conflicts
2. **Stay in your lane** - Only modify assigned files
3. **Communicate changes** - Update progress files
4. **Pull frequently** - Stay synchronized with other agents
5. **Fail loudly** - Report issues immediately
6. **Never force** - No `--force` flags ever

## Common Patterns

### Starting Work

```bash
1. git checkout epic/{name}/stream-a
2. git pull origin epic/{name}/stream-a
3. Check {issue}-analysis.md for assignment
4. Update stream-{X}.md with "started"
5. Begin work on assigned files
```

### During Work

```bash
1. Make changes to assigned files
2. Commit with clear message
3. Update progress file
4. Check for new commits from others
5. Continue or coordinate as needed
```

### Completing Work

```bash
1. Final commit for stream
2. Update stream-{X}.md with "completed"
3. Check if other streams need help
4. Report completion
```
