---
allowed-tools: Task, TaskOutput, Read, Write, Bash, Glob, TodoWrite
---

# Code Review Command

Perform comprehensive code review using parallel specialized agents for deep
analysis across backend (Rails), frontend (React/TypeScript), and architecture.

## Usage

```
/code-review
```

This command will:

1. Fetch latest changes from main branch
2. Rebase current branch onto main
3. Generate git diff against main (includes uncommitted and new files)
4. Save diff to `tmp/git-diffs/[branch-name]-diff.txt` (incrementing if exists)
5. Launch 4 parallel specialized agents for deep analysis
6. Orchestrate findings into comprehensive review
7. Save review to `tmp/code-reviews/[branch-name]-review.md` (incrementing if
   exists)

## Instructions

### 0. Automated Git Workflow

Execute the automated git workflow to prepare the diff:

```bash
#!/bin/bash
set -e

echo "🔍 Preparing code review..."

# Get current branch name
current_branch=$(git branch --show-current)
if [ -z "$current_branch" ]; then
  echo "❌ Not on a branch. Please checkout a feature branch."
  exit 1
fi

# Sanitize branch name for file system (replace slashes with dashes)
safe_branch_name=$(echo "$current_branch" | tr '/' '-')

echo "  Current branch: $current_branch"

# Always use main as the base branch
base_branch="main"

# Check if main exists
if ! git show-ref --verify --quiet refs/heads/$base_branch; then
  if git show-ref --verify --quiet refs/heads/master; then
    base_branch="master"
    echo "  Using master as base branch"
  else
    echo "❌ Neither main nor master branch found."
    exit 1
  fi
fi

echo "  Base branch: $base_branch"
echo ""

# Stash uncommitted changes if any (including untracked files)
stash_created=false
if ! git diff-index --quiet HEAD -- || [ -n "$(git ls-files --others --exclude-standard)" ]; then
  echo "📦 Stashing uncommitted changes (including new files)..."
  git stash push -u -m "code-review-temp-stash-$(date +%s)"
  stash_created=true
fi

# Fetch latest from remote
echo "✅ Fetching latest changes from origin/$base_branch..."
git fetch origin $base_branch

# Checkout and update main branch
echo "✅ Checking out $base_branch..."
git checkout $base_branch

echo "✅ Updating $base_branch with latest from origin..."
git pull origin $base_branch --ff-only || {
  echo "❌ Could not fast-forward $base_branch. Please resolve manually."
  exit 1
}

# Switch back to feature branch
echo "✅ Switching back to $current_branch..."
git checkout $current_branch

# Restore stashed changes if we created a stash
if [ "$stash_created" = true ]; then
  echo "📦 Restoring uncommitted changes..."
  git stash pop
fi

# Rebase current branch onto main
echo "✅ Rebasing $current_branch onto $base_branch..."
if ! git rebase $base_branch; then
  echo ""
  echo "❌ Rebase conflicts detected!"
  echo "Please resolve conflicts and then run /code-review again."
  echo ""
  echo "To resolve:"
  echo "  1. Fix conflicts in the files listed above"
  echo "  2. git add <resolved-files>"
  echo "  3. git rebase --continue"
  echo "  4. Run /code-review again"
  exit 1
fi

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

# Generate diff against main (includes uncommitted and new files)
echo "✅ Generating diff against $base_branch..."
git diff $base_branch HEAD -- . ':(exclude).claude/**' > "$diff_file"

# If there are uncommitted changes, append them
if ! git diff-index --quiet HEAD -- || [ -n "$(git ls-files --others --exclude-standard)" ]; then
  echo "  Including uncommitted and new files..."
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
echo "📊 Diff generated:"
echo "   Files changed: $files_changed"
echo "   Lines in diff: $lines_changed"
echo "   Saved to: $diff_file"
echo "   Review will be saved to: $review_file"
echo ""

if [ "$lines_changed" -eq 0 ]; then
  echo "⚠️  No changes detected. Nothing to review."
  exit 0
fi

echo "SUCCESS:$diff_file:$review_file"
```

### 1. Load Project Standards

Read `CLAUDE.md` for project-wide code style and testing preferences.

### 2. Launch Parallel Specialized Agents

Launch **4 agents in parallel** using a single message with multiple Task tool
calls. All agents run in the background simultaneously.

**IMPORTANT**: You MUST launch all 4 agents in a SINGLE message with multiple
Task tool calls to ensure they run in parallel.

#### Agent 1: Backend API/Controllers Agent

```yaml
Task:
  description: "Review backend API endpoints and controllers deep dive"
  subagent_type: "general-purpose"
  run_in_background: true
  prompt: |
    You are a senior Ruby on Rails engineer doing a deep-dive code review of API endpoints and controllers.

    ## Your Focus
    Review backend files in depth:
    - `backend/app/api/**/*.rb` - Grape API endpoints
    - `backend/app/controllers/**/*.rb` - Rails controllers
    - `backend/app/entities/**/*.rb` - Grape entities (serializers)
    - `backend/app/validators/**/*.rb` - Custom validators
    Also read the diff at `{diff_file}` to understand what changed.

    ## Utility Agents Available
    You can delegate to specialized agents using the Task tool when needed:

    - **file-analyzer** (`subagent_type: "file-analyzer"`): Use when encountering large files (>500 lines) or verbose output. It will summarize and extract key information to reduce context.
    - **code-analyzer** (`subagent_type: "code-analyzer"`): Use for deep bug hunting, tracing logic flow across multiple files, or investigating suspicious patterns. Returns structured findings with severity levels.
    - **test-runner** (`subagent_type: "test-runner"`): Use to run relevant tests and verify changes don't break functionality. Provide the test file path.

    Example delegation:
    ```
    Task:
      description: "Summarize large controller file"
      subagent_type: "file-analyzer"
      prompt: "Analyze backend/app/controllers/orders_controller.rb and summarize the key methods and potential issues"
    ```

    ## Review Criteria
    For each file, analyze:

    1. **Rails/Grape Patterns**
       - Proper use of Grape DSL (params, helpers, etc.)
       - Correct HTTP status codes and response formats
       - Proper use of entities for serialization
       - Strong parameters and param validation

    2. **Error Handling**
       - Are all failure modes covered?
       - Are errors logged with sufficient context?
       - Are user-facing error messages appropriate?
       - Are exceptions rescued too broadly or too narrowly?

    3. **Security**
       - Input validation and sanitization
       - Authorization checks (Pundit policies if used)
       - Secure handling of credentials/tokens
       - SQL injection prevention (parameterized queries)

    4. **Edge Cases & Bugs**
       - Nil safety
       - N+1 query issues
       - What happens if external services fail?

    5. **Code Quality**
       - Single responsibility
       - Method size and complexity
       - DRY violations
       - Consistent code style per project config

    ## Output Format
    Return a structured report with severity levels (CRITICAL/HIGH/MEDIUM/LOW) for each file and a summary of issue counts.
```

#### Agent 2: Backend Infrastructure Agent

```yaml
Task:
  description: "Review backend infrastructure"
  subagent_type: "general-purpose"
  run_in_background: true
  prompt: |
    You are a senior Ruby on Rails infrastructure engineer doing a deep-dive code review.

    ## Your Focus
    Review these areas:
    - `backend/app/jobs/**/*.rb` - ActiveJob/Sidekiq background jobs
    - `backend/app/actors/**/*.rb` - Actor pattern implementations
    - `backend/app/lib/**/*.rb` - Library/utility code
    - `backend/app/models/**/*.rb` - ActiveRecord models
    - `backend/app/mailers/**/*.rb` - ActionMailer classes
    - `backend/app/channels/**/*.rb` - ActionCable channels
    - `backend/db/migrate/*.rb` - Database migrations
    - `backend/config/**/*.rb` - Configuration files
    - `.github/workflows/*.yml` - CI/CD changes
    - `backend/spec/**/*.rb` - RSpec test files

    Also read the diff at `{diff_file}` to understand what changed.

    ## Utility Agents Available
    You can delegate to specialized agents using the Task tool when needed:

    - **file-analyzer** (`subagent_type: "file-analyzer"`): Use when encountering large files (>500 lines) or verbose output. It will summarize and extract key information.
    - **code-analyzer** (`subagent_type: "code-analyzer"`): Use for deep bug hunting, tracing logic flow across jobs/models/actors, or investigating race conditions.
    - **test-runner** (`subagent_type: "test-runner"`): Use to run model/job specs and verify changes don't break functionality.
    - **parallel-worker** (`subagent_type: "parallel-worker"`): Use when you need to analyze many models or jobs in parallel.

    Example delegation:
    ```
    Task:
      description: "Deep analysis of job retry logic"
      subagent_type: "code-analyzer"
      prompt: "Trace the retry and error handling flow in backend/app/jobs/sync_job.rb - identify potential failure modes and race conditions"
    ```

    ## Review Criteria

    1. **Background Jobs**: Error handling, retries, idempotency, failure handling, queue configuration
    2. **ActiveRecord Models**: Schema design, indexes, associations, validations, callbacks, scopes
    3. **Database Migrations**: Migration safety, rollback capability (reversible), index needs, data migrations
    4. **Actors**: Proper use of actor pattern, error handling, state management
    5. **External Services**: Error handling, timeouts, rate limiting
    6. **CI/CD**: Environment variables, secrets management, deployment configuration
    7. **Tests**: Coverage, test quality, proper mocking, factory usage (FactoryBot)

    ## Output Format
    Return a structured report with severity levels for each area and a summary.
```

#### Agent 3: Frontend Agent

```yaml
Task:
  description: "Review frontend components"
  subagent_type: "general-purpose"
  run_in_background: true
  prompt: |
    You are a senior frontend engineer doing a deep-dive code review.

    ## Your Focus
    Review React + TypeScript frontend files:

    **React (frontend/src/):**
    - `pages/**/*.tsx` - Page components
    - `components/**/*.tsx` - Reusable components
    - `hooks/**/*.ts` - Custom hooks
    - `contexts/**/*.tsx` - React context providers
    - `layouts/**/*.tsx` - Layout components
    - `services/**/*.ts` - API service functions
    - `utils/**/*.ts` - Utility functions
    - `types/**/*.ts` - TypeScript type definitions
    - `router.tsx` - React Router configuration

    Also read the diff at `{diff_file}` to understand what changed.

    ## Utility Agents Available
    You can delegate to specialized agents using the Task tool when needed:

    - **file-analyzer** (`subagent_type: "file-analyzer"`): Use when encountering large components (>500 lines) or complex type files. It will summarize structure and key concerns.
    - **code-analyzer** (`subagent_type: "code-analyzer"`): Use for deep analysis of hook dependencies, state management issues, or tracing data flow through components.
    - **test-runner** (`subagent_type: "test-runner"`): Use to run Vitest/React Testing Library tests and verify UI changes don't break functionality.
    - **parallel-worker** (`subagent_type: "parallel-worker"`): Use when you need to analyze many components in parallel.

    Example delegation:
    ```
    Task:
      description: "Analyze hook dependencies"
      subagent_type: "code-analyzer"
      prompt: "Analyze frontend/src/hooks/useAuth.ts for stale closure issues, missing useEffect dependencies, and potential memory leaks"
    ```

    ## Review Criteria

    1. **React Patterns**: Hook usage, useEffect dependencies, state management, context usage
    2. **TypeScript**: Type safety (no `any`), proper exports, null handling, avoid `as` assertions
    3. **TanStack Query**: Proper query/mutation usage, cache invalidation (if used)
    4. **Error Handling**: API errors, loading states, error boundaries
    5. **Performance**: Unnecessary re-renders, memoization needs (useMemo, useCallback)
    6. **UX Issues**: Race conditions in UI, loading/error state coverage
    7. **Code Quality**: Console.log statements, dead code, naming clarity
    8. **Accessibility**: Proper ARIA attributes, keyboard navigation, semantic HTML

    ## Output Format
    Return a structured report with severity levels for each area and a summary.
```

#### Agent 4: Architecture Agent

```yaml
Task:
  description: "Architecture review"
  subagent_type: "general-purpose"
  run_in_background: true
  prompt: |
    You are a principal software architect doing an architectural review.

    Read the diff at `{diff_file}` to understand the full scope of changes.

    ## Utility Agents Available
    You can delegate to specialized agents using the Task tool when needed:

    - **file-analyzer** (`subagent_type: "file-analyzer"`): Use to summarize large files or complex modules before analyzing their architectural role.
    - **code-analyzer** (`subagent_type: "code-analyzer"`): Use for deep analysis of specific concerns - race conditions, security vulnerabilities, data flow tracing across files. This agent excels at hunting bugs and tracing logic.
    - **parallel-worker** (`subagent_type: "parallel-worker"`): Use when you need to analyze multiple architectural layers simultaneously (e.g., analyze backend API, frontend services, and database schema in parallel).

    Example delegation:
    ```
    Task:
      description: "Trace authentication flow"
      subagent_type: "code-analyzer"
      prompt: "Trace the complete authentication flow from frontend login to backend token validation. Identify security gaps, race conditions, and error handling issues."
    ```

    ```
    Task:
      description: "Parallel layer analysis"
      subagent_type: "parallel-worker"
      prompt: |
        Analyze these architectural layers in parallel:
        - Stream A: Backend API contracts (backend/app/api/**)
        - Stream B: Frontend API services (frontend/src/services/**)
        - Stream C: Database schema and migrations (backend/db/**)
        Return: Contract mismatches, missing error handling, schema issues
    ```

    ## Your Focus
    Review the ARCHITECTURE and DESIGN, not line-by-line code:

    1. **Data Flow Analysis**: Trace complete flows from user action to database and back. Are there gaps?

    2. **State Machine Correctness**: If there are status/state fields, are all transitions valid? Can the system get stuck?

    3. **Concurrency & Race Conditions**: What if multiple operations happen simultaneously? What if connections drop mid-operation?

    4. **Error Recovery**: How does the system recover from failures? Are there orphaned states?

    5. **API Contract**: Are contracts between frontend/backend clear and consistent?

    6. **Security Architecture**: Authentication flows, authorization, token handling

    7. **Scalability Concerns**: Will this work at scale? Bottlenecks?

    ## Output Format
    Return a structured report with:
    - Data flow diagram (text-based)
    - State machine analysis (if applicable)
    - List of race conditions with risk levels
    - Security assessment
    - Recommendations prioritized by importance
```

### 3. Wait for All Agents to Complete

Use TaskOutput to retrieve results from all 4 agents. Wait for each to complete.

### 4. Orchestrate Findings into Final Review

After all agents complete, compile their findings into a comprehensive review:

```markdown
# Code Review: [Feature Name]

## Comprehensive Review by Parallel Agent Analysis

This review was conducted by 4 specialized agents:

- **Backend API/Controllers Agent**: Rails controllers, Grape API endpoints,
  entities
- **Backend Infrastructure Agent**: Models, jobs, actors, migrations, CI/CD
- **Frontend Agent**: React/TypeScript components, hooks, state management
- **Architecture Agent**: System design, data flow, race conditions

---

## Executive Summary

| Category      | Critical | High  | Medium | Low   |
| ------------- | -------- | ----- | ------ | ----- |
| Backend API   | X        | X     | X      | X     |
| Backend Infra | X        | X     | X      | X     |
| Frontend      | X        | X     | X      | X     |
| Architecture  | X        | X     | X      | X     |
| **Total**     | **X**    | **X** | **X**  | **X** |

---

## 🚫 CRITICAL Issues (Must Fix Before Merge)

[Consolidate all CRITICAL findings from all agents]

---

## ⚠️ HIGH Priority Issues

[Consolidate all HIGH findings]

---

## ⚠️ MEDIUM Priority Issues

[Consolidate all MEDIUM findings]

---

## 💡 Suggestions (LOW Priority)

[Consolidate suggestions]

---

## ✅ What's Good

[Consolidate positive findings from all agents]

---

## Architecture Diagram

[Include any diagrams from Architecture agent]

---

## Summary Checklists

### Must Fix Before Merge

- [ ] Issue 1
- [ ] Issue 2

### Should Fix

- [ ] Issue 1
- [ ] Issue 2

### Nice to Have

- [ ] Issue 1
- [ ] Issue 2
```

### 5. Write Review Output

Write the orchestrated review to the review file:

```yaml
Write:
  file_path: "{review_file}"
  content: "{orchestrated_review}"
```

### 6. Inform User

```
✅ Comprehensive parallel-agent code review complete!

📄 Diff saved to: {diff_file}
📄 Review saved to: {review_file}

## Results Summary

| Category | Critical | High | Medium | Low |
|----------|----------|------|--------|-----|
| Backend API | X | X | X | X |
| Backend Infra | X | X | X | X |
| Frontend | X | X | X | X |
| Architecture | X | X | X | X |
| **Total** | **X** | **X** | **X** | **X** |

## Top Critical Issues
1. [Issue 1]
2. [Issue 2]
3. [Issue 3]

Next steps:
1. Review the detailed feedback in {review_file}
2. Address critical issues before requesting PR approval
3. Consider high/medium priority issues
4. Discuss architectural concerns with your team
```

## Tips

- **Parallel execution**: All 4 agents run simultaneously, reducing total review
  time
- **Deep analysis**: Each agent focuses on a specific domain, enabling thorough
  review
- **Architecture review**: Catches systemic issues that line-by-line review
  misses
- **Rebase strategy**: Uses `git rebase` to keep clean linear history with main
- **Incremental file naming**: Automatically creates `-diff-1.txt`,
  `-diff-2.txt`, etc. to avoid overwriting previous reviews

## Agent Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Code Review Orchestrator                  │
├─────────────┬─────────────┬─────────────┬──────────────────┤
│  Backend    │  Backend    │  Frontend   │   Architecture   │
│  API Agent  │  Infra      │  Agent      │   Agent          │
│             │  Agent      │             │                  │
├─────────────┼─────────────┼─────────────┼──────────────────┤
│ - Grape API │ - Jobs      │ - Pages     │ - Data flow      │
│ - Controllers│ - Actors   │ - Hooks     │ - State machine  │
│ - Entities  │ - Models    │ - Context   │ - Race conditions│
│ - Validators│ - Migrations│ - Components│ - Security       │
│ - Error     │ - CI/CD     │ - Types     │ - Scalability    │
│   handling  │ - Tests     │ - Services  │ - API contracts  │
│             │ - Mailers   │ - Utils     │                  │
├─────────────┴─────────────┴─────────────┴──────────────────┤
│                    Utility Agents (Delegatable)             │
├─────────────┬─────────────┬─────────────┬──────────────────┤
│   file-     │   code-     │   test-     │   parallel-      │
│   analyzer  │   analyzer  │   runner    │   worker         │
│  (summarize │  (deep bug  │  (run tests │  (parallelize    │
│   large     │   hunting,  │   & analyze │   multi-file     │
│   files)    │   trace     │   results)  │   analysis)      │
│             │   logic)    │             │                  │
└─────────────┴─────────────┴─────────────┴──────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  Orchestrated   │
                    │  Final Review   │
                    └─────────────────┘
```

### Utility Agents

The 4 review agents can delegate to these specialized utility agents when needed:

| Agent | When to Use | How to Invoke |
|-------|-------------|---------------|
| `file-analyzer` | Large files (>500 lines), verbose logs, need summary first | `Task` with `subagent_type: "file-analyzer"` |
| `code-analyzer` | Deep bug hunting, trace logic across files, security analysis | `Task` with `subagent_type: "code-analyzer"` |
| `test-runner` | Verify changes don't break tests, run specific test files | `Task` with `subagent_type: "test-runner"` |
| `parallel-worker` | Analyze many files in parallel, coordinate sub-tasks | `Task` with `subagent_type: "parallel-worker"` |

## Note on Review Quality

This command provides a principal engineer-level review using:

- **Parallel specialized agents**: 4 agents with domain expertise run
  simultaneously
- **Composable agent architecture**: Review agents can delegate to utility agents
  (file-analyzer, code-analyzer, test-runner, parallel-worker) for specialized tasks
- **Deep analysis**: Each agent thoroughly reviews its domain (not surface-level
  scanning)
- **Architecture review**: Dedicated agent for systemic issues, race conditions,
  and design
- **Comprehensive coverage**: Rails backend, React frontend, and architecture
- **Socratic method**: Collaborative, question-based feedback
- **Prioritized findings**: Issues categorized by severity for actionable
  results

The parallel approach catches significantly more issues than single-pass review,
especially architectural and cross-cutting concerns.

### Composable Agent Benefits

The review agents can dynamically delegate to utility agents when they encounter:

| Scenario | Utility Agent | Benefit |
|----------|---------------|---------|
| Large file (>500 lines) | `file-analyzer` | Summarizes first, reducing context |
| Suspicious code pattern | `code-analyzer` | Deep bug hunting with structured output |
| Need to verify tests pass | `test-runner` | Runs tests and analyzes results |
| Many files to analyze | `parallel-worker` | Parallelizes sub-analysis |

This composability allows review agents to handle complex scenarios without
bloating the main review with excessive detail.
