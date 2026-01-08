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

### 1. Load Project Standards and Discover Context

Before launching agents, gather project context:

1. **Core Documentation**:
   - Read `CLAUDE.md` if it exists at project root

2. **Skills Discovery** (graceful fallback if not present):
   - Check if `.claude/skills/` directory exists
   - If present, read `SKILL.md` files for relevant domains (backend, frontend)
   - These define project-specific patterns and conventions

3. **Agents Discovery** (graceful fallback if not present):
   - Check if `.claude/agents/` directory exists
   - If present, read agent definitions so sub-agents know what specialized
     agents are available to spawn if needed

If skills/agents directories don't exist, proceed without them - the review
will still work.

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
    Return a structured report with severity levels (CRITICAL/HIGH/MEDIUM/LOW).
    For each issue, include:
    - File path and line number
    - The problematic code snippet (3-5 lines with context)
    - What's wrong and why it matters
    - Suggested fix (with code if applicable)

    Also include positive findings (what's done well) and a summary of issue counts.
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

    ## Review Criteria

    1. **Background Jobs**: Error handling, retries, idempotency, failure handling, queue configuration
    2. **ActiveRecord Models**: Schema design, indexes, associations, validations, callbacks, scopes
    3. **Database Migrations**: Migration safety, rollback capability (reversible), index needs, data migrations
    4. **Actors**: Proper use of actor pattern, error handling, state management
    5. **External Services**: Error handling, timeouts, rate limiting
    6. **CI/CD**: Environment variables, secrets management, deployment configuration
    7. **Tests**: Coverage, test quality, proper mocking, factory usage (FactoryBot)

    ## Output Format
    Return a structured report with severity levels (CRITICAL/HIGH/MEDIUM/LOW).
    For each issue, include:
    - File path and line number
    - The problematic code snippet (3-5 lines with context)
    - What's wrong and why it matters
    - Suggested fix (with code if applicable)

    Also include positive findings (what's done well) and a summary of issue counts.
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
    Return a structured report with severity levels (CRITICAL/HIGH/MEDIUM/LOW).
    For each issue, include:
    - File path and line number
    - The problematic code snippet (3-5 lines with context)
    - What's wrong and why it matters
    - Suggested fix (with code if applicable)

    Also include positive findings (what's done well) and a summary of issue counts.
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
    Return a structured report with severity levels (CRITICAL/HIGH/MEDIUM/LOW).
    For each architectural issue, include:
    - Affected files/components
    - What's the concern and why it matters
    - Suggested approach to address it

    Also include:
    - Data flow diagram (text-based)
    - State machine analysis (if applicable)
    - List of race conditions with risk levels
    - Security assessment
    - Positive findings (good architectural decisions)
    - Summary of issue counts
```

### 3. Wait for All Agents to Complete

Use TaskOutput to retrieve results from all 4 agents. Wait for each to complete.

### 4. Launch Formatter Agent

After all 4 analysis agents complete, launch a **Formatter Agent** to transform
the raw findings into a polished, Socratic code review.

```yaml
Task:
  description: "Format code review findings with Socratic tone"
  subagent_type: "general-purpose"
  prompt: |
    You are a code review formatter. Your job is to take raw findings from
    4 analysis agents and format them into a polished, Socratic code review.

    ## Input - Raw Findings from Analysis Agents

    ### Backend API Agent Findings:
    {agent1_output}

    ### Backend Infrastructure Agent Findings:
    {agent2_output}

    ### Frontend Agent Findings:
    {agent3_output}

    ### Architecture Agent Findings:
    {agent4_output}

    ## Your Task

    1. **Preserve ALL issues** - Do not drop any findings. Every issue from
       every agent must appear in the final review.

    2. **Re-categorize severity**:
       - CRITICAL + HIGH → **🚫 BLOCKING** (must fix before merge)
       - MEDIUM → **⚠️ NON-BLOCKING** (should address or create TODO)
       - LOW → **💡 SUGGESTIONS** (nice to have)

    3. **For each issue**, format with:
       - Clear title
       - File location with line number: `file:line`
       - Code snippet showing the problem (use the snippets from agents)
       - Socratic question (e.g., "Could we consider...?", "What would happen if...?")
       - Context explaining why it matters
       - Suggested fix with actual code

    4. **Add these sections**:
       - Executive summary table (Blocking/Non-Blocking/Suggestions by category)
       - "✅ What I Really Liked" (consolidate positive findings from all agents)
       - "❓ Questions for Discussion" (product/business questions that arose)
       - Architecture diagrams (from Architecture agent)
       - Summary checklists with file locations

    ## Output Format

    Use this exact structure:

    ```markdown
    # Code Review: [Feature Name]

    ## Overview
    [Empathetic summary - acknowledge good work first, then provide context]

    ---

    ## Executive Summary

    | Category      | Blocking | Non-Blocking | Suggestions |
    | ------------- | -------- | ------------ | ----------- |
    | Backend API   | X        | X            | X           |
    | Backend Infra | X        | X            | X           |
    | Frontend      | X        | X            | X           |
    | Architecture  | X        | X            | X           |
    | **Total**     | **X**    | **X**        | **X**       |

    ---

    ## 🚫 Blocking Issues

    ### 1. [Issue Title]
    **Location**: `file:line`

    **Current Code**:
    ```[language]
    // the problematic code
    ```

    **Question**: [Socratic question]

    **Context**: [Why this matters]

    **Suggested Fix**:
    ```[language]
    // the fix
    ```

    ---

    ## ⚠️ Non-Blocking Issues
    [Same format as blocking]

    ---

    ## 💡 Suggestions
    [Same format, can be more concise]

    ---

    ## ✅ What I Really Liked
    [Specific examples of good patterns, clean code, thoughtful design]

    ---

    ## ❓ Questions for Discussion
    [Product/business questions that arose during review]

    ---

    ## Architecture Diagram
    [Include diagrams from Architecture agent]

    ---

    ## Summary

    **Must Address Before Merge:**
    - [ ] Issue 1 (`file:line`)
    - [ ] Issue 2 (`file:line`)

    **Should Address (or create TODO):**
    - [ ] Issue 1
    - [ ] Issue 2

    **Nice to Have:**
    - [ ] Suggestion 1
    - [ ] Suggestion 2
    ```

    Remember: Your job is to FORMAT, not to filter. Include ALL issues from
    ALL agents. The analysis agents did the hard work of finding issues -
    you're making them presentable and actionable.
```

### 5. Write Review Output

Write the Formatter Agent's output to the review file:

```yaml
Write:
  file_path: "{review_file}"
  content: "{formatter_agent_output}"
```

### 6. Inform User

```
✅ Code review complete!

📄 Diff saved to: {diff_file}
📄 Review saved to: {review_file}

## Results Summary

| Category      | Blocking | Non-Blocking | Suggestions |
|---------------|----------|--------------|-------------|
| Backend API   | X        | X            | X           |
| Backend Infra | X        | X            | X           |
| Frontend      | X        | X            | X           |
| Architecture  | X        | X            | X           |
| **Total**     | **X**    | **X**        | **X**       |

## Top Blocking Issues
1. [Issue 1] - `file:line`
2. [Issue 2] - `file:line`
3. [Issue 3] - `file:line`

Next steps:
1. Review the detailed feedback in {review_file}
2. Address BLOCKING issues before requesting PR approval
3. Consider NON-BLOCKING issues (or create TODOs)
4. Discuss questions with your team
```

## Tips

- **Parallel execution**: All 4 analysis agents run simultaneously
- **Deep analysis**: Each agent focuses on a specific domain
- **Architecture review**: Catches systemic issues that line-by-line review misses
- **Formatter Agent**: Transforms raw findings into Socratic, actionable review
- **No issue loss**: Formatter preserves ALL findings from analysis agents
- **Rebase strategy**: Uses `git rebase` to keep clean linear history with main
- **Incremental file naming**: Automatically creates `-diff-1.txt`, `-diff-2.txt`
- **Dynamic discovery**: Loads project skills and agents if available

## Agent Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Code Review Orchestrator                  │
├─────────────────────────────────────────────────────────────┤
│  Step 1: Discover skills/agents (graceful fallback)         │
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
└─────────────┴─────────────┴─────────────┴──────────────────┘
                              │
                              │ (Raw findings: CRITICAL/HIGH/MEDIUM/LOW)
                              ▼
                    ┌─────────────────┐
                    │ Formatter Agent │
                    │ - Re-categorize │
                    │ - Socratic tone │
                    │ - Code snippets │
                    │ - Suggested fix │
                    └─────────────────┘
                              │
                              │ (Formatted: BLOCKING/NON-BLOCKING/SUGGESTIONS)
                              ▼
                    ┌─────────────────┐
                    │  Final Review   │
                    │  (Socratic +    │
                    │   Empathetic)   │
                    └─────────────────┘
```

## Note on Review Quality

This command provides a principal engineer-level review using:

- **Parallel specialized agents**: 4 analysis agents with domain expertise run
  simultaneously to find ALL issues
- **Formatter Agent**: Transforms raw findings into polished Socratic review
  without losing any issues
- **Deep analysis**: Each agent thoroughly reviews its domain (not surface-level
  scanning)
- **Architecture review**: Dedicated agent for systemic issues, race conditions,
  and design
- **Comprehensive coverage**: Rails backend, React frontend, and architecture
- **Socratic method**: Questions like "Could we consider...?" instead of demands
- **Empathetic tone**: Acknowledges good work before providing constructive feedback
- **Prioritized findings**: BLOCKING → NON-BLOCKING → SUGGESTIONS

The two-stage approach (analysis → formatting) catches significantly more issues
than single-pass review while producing polished, actionable output.
