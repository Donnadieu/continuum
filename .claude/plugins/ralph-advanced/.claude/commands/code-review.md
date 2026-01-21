---
description: Code review for ralph-advanced workflow - 4-agent parallel review with parseable output
allowed-tools: Task, TaskOutput, Read, Write, Bash, Glob, TodoWrite
---

# Code Review Command (Ralph Advanced)

Perform comprehensive code review using parallel specialized agents. This command is optimized for the ralph-advanced workflow with machine-parseable output.

## Usage

```
/code-review
```

## Workflow

1. Generate git diff against main branch
2. Save diff to `tmp/git-diffs/[branch-name]-diff.txt`
3. Launch 4 parallel specialized agents for deep analysis
4. Orchestrate findings into comprehensive review
5. Save review to `tmp/code-reviews/[branch-name]-review.md`
6. Output parseable summary for Phase 4 integration

## Instructions

### 0. Prepare Git Diff

Execute the git workflow to generate the diff:

```bash
#!/bin/bash
set -e

echo "Preparing code review..."

# Get current branch name
current_branch=$(git branch --show-current)
if [ -z "$current_branch" ]; then
  echo "ERROR: Not on a branch. Please checkout a feature branch."
  exit 1
fi

# Sanitize branch name for file system (replace slashes with dashes)
safe_branch_name=$(echo "$current_branch" | tr '/' '-')

echo "Current branch: $current_branch"

# Determine base branch
base_branch="main"
if ! git show-ref --verify --quiet refs/heads/$base_branch; then
  if git show-ref --verify --quiet refs/heads/master; then
    base_branch="master"
    echo "Using master as base branch"
  else
    echo "ERROR: Neither main nor master branch found."
    exit 1
  fi
fi

echo "Base branch: $base_branch"

# Create directories
mkdir -p tmp/git-diffs
mkdir -p tmp/code-reviews

# Find next available filename for diff
diff_counter=0
diff_file="tmp/git-diffs/${safe_branch_name}-diff.txt"
while [ -f "$diff_file" ]; do
  diff_counter=$((diff_counter + 1))
  diff_file="tmp/git-diffs/${safe_branch_name}-diff-${diff_counter}.txt"
done

# Find next available filename for review
review_counter=0
review_file="tmp/code-reviews/${safe_branch_name}-review.md"
while [ -f "$review_file" ]; do
  review_counter=$((review_counter + 1))
  review_file="tmp/code-reviews/${safe_branch_name}-review-${review_counter}.md"
done

# Generate diff against base branch
echo "Generating diff against $base_branch..."
git diff $base_branch HEAD -- . ':(exclude).claude/**' > "$diff_file"

# Include uncommitted changes if any
if ! git diff-index --quiet HEAD -- || [ -n "$(git ls-files --others --exclude-standard)" ]; then
  echo "Including uncommitted changes..."
  git diff HEAD -- . ':(exclude).claude/**' >> "$diff_file"
  git ls-files --others --exclude-standard -- . ':(exclude).claude/**' | while read file; do
    echo "diff --git a/$file b/$file" >> "$diff_file"
    echo "new file" >> "$diff_file"
    echo "--- /dev/null" >> "$diff_file"
    echo "+++ b/$file" >> "$diff_file"
    cat "$file" | sed 's/^/+/' >> "$diff_file"
  done
fi

# Count changes
lines_changed=$(wc -l < "$diff_file" | tr -d ' ')
files_changed=$(git diff $base_branch HEAD --name-only -- . ':(exclude).claude/**' | wc -l | tr -d ' ')

echo ""
echo "Diff generated:"
echo "  Files changed: $files_changed"
echo "  Lines in diff: $lines_changed"
echo "  Diff file: $diff_file"
echo "  Review file: $review_file"

if [ "$lines_changed" -eq 0 ]; then
  echo "WARNING: No changes detected. Nothing to review."
  exit 0
fi

echo "SUCCESS:$diff_file:$review_file"
```

Store the `diff_file` and `review_file` paths from the SUCCESS output.

### 1. Load Project Standards

Read `CLAUDE.md` for project-wide code style and testing preferences.

### 2. Launch Parallel Review Agents

Launch **4 agents in parallel** using a single message with multiple Task tool calls.

**IMPORTANT**: Launch all 4 agents in a SINGLE message with multiple Task tool calls.

#### Agent 1: Backend API Agent

```yaml
Task:
  description: "Review backend API endpoints"
  subagent_type: "general-purpose"
  run_in_background: true
  prompt: |
    You are a senior backend engineer doing a code review.

    ## Your Focus
    Review backend files (Python/FastAPI or Ruby/Rails depending on project):
    - API routes and endpoints
    - Controllers and handlers
    - Serializers/entities
    - Validators

    Read the diff at `{diff_file}` to understand what changed.

    ## Review Criteria
    1. API design patterns
    2. Error handling and edge cases
    3. Security (input validation, auth, injection prevention)
    4. Code quality and maintainability

    ## Output Format
    Return findings with severity levels:
    - CRITICAL: Security vulnerabilities, data loss risks
    - HIGH: Bugs likely to cause issues in production
    - MEDIUM: Code quality issues, potential edge cases
    - LOW: Style suggestions, minor improvements

    Format each finding as:
    ```
    [SEVERITY] file:line - description
    ```
```

#### Agent 2: Backend Infrastructure Agent

```yaml
Task:
  description: "Review backend infrastructure"
  subagent_type: "general-purpose"
  run_in_background: true
  prompt: |
    You are a senior infrastructure engineer doing a code review.

    ## Your Focus
    - Background jobs/workers
    - Database models and migrations
    - Configuration files
    - CI/CD workflows
    - Tests

    Read the diff at `{diff_file}` to understand what changed.

    ## Review Criteria
    1. Job idempotency and error handling
    2. Database schema design and migration safety
    3. Test coverage and quality
    4. Configuration security

    ## Output Format
    Return findings with severity levels (CRITICAL/HIGH/MEDIUM/LOW).
    Format: `[SEVERITY] file:line - description`
```

#### Agent 3: Frontend Agent

```yaml
Task:
  description: "Review frontend components"
  subagent_type: "general-purpose"
  run_in_background: true
  prompt: |
    You are a senior frontend engineer doing a code review.

    ## Your Focus
    - React components
    - TypeScript types
    - Hooks and state management
    - API service calls

    Read the diff at `{diff_file}` to understand what changed.

    ## Review Criteria
    1. React patterns (hooks, effects, state)
    2. TypeScript type safety
    3. Error handling and loading states
    4. Performance (unnecessary re-renders)

    ## Output Format
    Return findings with severity levels (CRITICAL/HIGH/MEDIUM/LOW).
    Format: `[SEVERITY] file:line - description`
```

#### Agent 4: Architecture Agent

```yaml
Task:
  description: "Architecture review"
  subagent_type: "general-purpose"
  run_in_background: true
  prompt: |
    You are a principal architect doing an architectural review.

    Read the diff at `{diff_file}` to understand the full scope of changes.

    ## Your Focus
    1. Data flow analysis
    2. State machine correctness
    3. Concurrency and race conditions
    4. Error recovery patterns
    5. API contract consistency
    6. Security architecture

    ## Output Format
    Return findings with severity levels (CRITICAL/HIGH/MEDIUM/LOW).
    Focus on systemic issues, not line-by-line code.
```

### 3. Wait for All Agents

Use TaskOutput to retrieve results from all 4 agents.

### 4. Compile Review

Create the review file with this structure:

```markdown
# Code Review: [Branch Name]

**Generated**: [timestamp]
**Diff**: {diff_file}

## Summary

| Severity | Count |
|----------|-------|
| CRITICAL | X     |
| HIGH     | X     |
| MEDIUM   | X     |
| LOW      | X     |

## CRITICAL Issues

[List all CRITICAL findings]

## HIGH Issues

[List all HIGH findings]

## MEDIUM Issues

[List all MEDIUM findings]

## LOW Issues

[List all LOW findings]

## What's Good

[Positive observations]
```

### 5. Write Review

Write the review to `{review_file}`.

### 6. Output Parseable Summary

**CRITICAL**: After writing the review, output a machine-parseable summary block for Phase 4 integration.

Output this exact format at the end:

```
---REVIEW_SUMMARY_START---
REVIEW_FILE={review_file}
CRITICAL_COUNT={count}
HIGH_COUNT={count}
MEDIUM_COUNT={count}
LOW_COUNT={count}
BLOCKING={true|false}
---REVIEW_SUMMARY_END---
```

Where:
- `BLOCKING=true` if CRITICAL_COUNT > 0 OR HIGH_COUNT > 0 OR MEDIUM_COUNT > 0
- `BLOCKING=false` if only LOW issues found (or no issues)

### 7. Final User Output

```
Code Review Complete

Review saved to: {review_file}
Diff file: {diff_file}

| Severity | Count |
|----------|-------|
| CRITICAL | X     |
| HIGH     | X     |
| MEDIUM   | X     |
| LOW      | X     |

{If BLOCKING=true}
Blocking issues found. Remediation required.

{If BLOCKING=false}
No blocking issues. Ready to proceed.
```

## Integration with Phase 4

Phase 4 of ralph-advanced parses the `---REVIEW_SUMMARY_START---` block to determine:
1. Whether remediation is needed (BLOCKING=true)
2. Path to full review file for generating remediation PRD
3. Issue counts for tracking

## Tips

- **Parallel execution**: All 4 agents run simultaneously
- **Parseable output**: The summary block is designed for automated parsing
- **Incremental naming**: Files auto-increment to avoid overwriting
- **No user prompts**: Fully automated for ralph-advanced workflow
