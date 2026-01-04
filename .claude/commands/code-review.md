---
allowed-tools: Task, Read, Write, Bash, Glob
---

# Code Review Command

Perform comprehensive code review as a principal engineer using Andela project
standards and skill references.

## Usage

```
/code-review
```

This command will:

1. Fetch latest changes from main branch
2. Rebase current branch onto main
3. Generate git diff against main (includes uncommitted and new files)
4. Save diff to `tmp/git-diffs/[branch-name]-diff.txt` (incrementing if exists)
5. Perform thorough code review using specialized agents
6. Save review to `tmp/code-reviews/[branch-name]-review.md` (incrementing if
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
# Use git diff with HEAD to capture all uncommitted changes plus commits
git diff $base_branch HEAD -- . ':(exclude).claude/**' > "$diff_file"

# If there are uncommitted changes, append them
if ! git diff-index --quiet HEAD -- || [ -n "$(git ls-files --others --exclude-standard)" ]; then
  echo "  Including uncommitted and new files..."
  # Append uncommitted changes (staged and unstaged)
  git diff HEAD -- . ':(exclude).claude/**' >> "$diff_file"
  # Append new untracked files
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

# Output success with file paths for script consumer
echo "SUCCESS:$diff_file:$review_file"
```

After the script completes, extract the file paths from output:

```bash
output=$(bash /path/to/script.sh)
if [[ $output == SUCCESS:* ]]; then
    # Extract diff_file and review_file from output
    # Format: SUCCESS:path/to/diff.txt:path/to/review.md
    paths="${output#SUCCESS:}"
    diff_file="${paths%%:*}"
    review_file="${paths#*:}"
else
    echo "❌ Failed to prepare code review"
    exit 1
fi
```

### 1. Load Project Skills and Standards

Before reviewing, read the relevant skill files based on what files are changed
in the diff:

**Always read:**

- `CLAUDE.md` - Project-wide code style and testing preferences

**For backend changes** (files in `backend/`):

- `.claude/skills/backend/SKILL.md` - Backend development patterns
- `.claude/skills/backend/references/service-objects.md` - ServiceActor patterns
  (for actor changes)
- `.claude/skills/backend/references/api-development.md` - Grape API patterns
  (for API changes)
- `.claude/skills/backend/references/testing-patterns.md` - RSpec patterns (for
  test changes)

**For frontend changes** (files in `frontend/`):

- `.claude/skills/frontend/SKILL.md` - Frontend development patterns
- `.claude/skills/frontend/references/core-patterns.md` - React/TypeScript
  patterns
- `.claude/skills/frontend/references/testing.md` - Vitest/RTL patterns (for
  test changes)
- `.claude/skills/frontend/references/data-fetching.md` - API integration
  patterns

### 2. Perform Code Review

Review the diff at `{diff_file}` against the patterns from the skill files.

````yaml
Task:
  description: 'Analyze git diff for code review'
  subagent_type: 'code-analyzer'
  prompt: |
    You are a principal software engineer performing a code review.

    Please analyze the git diff at `{diff_file}` and provide a comprehensive code review. Be constructive and helpful in your feedback.

    ## Required Reading Before Review

    Read these files completely to understand project standards:

    **Always read:**
    1. **CLAUDE.md** - Code style preferences, testing approach, and development workflow

    **For backend changes** (if diff contains `backend/` files):
    2. **`.claude/skills/backend/SKILL.md`** - Backend patterns overview
    3. **`.claude/skills/backend/references/service-objects.md`** - ServiceActor patterns
       - Key: Use `fail!(error:)` not `fail!(errors:)` for actor failures
       - Key: Input/output declarations, memoization patterns
    4. **`.claude/skills/backend/references/api-development.md`** - Grape API patterns
       - Key: Response helpers (`ok()`, `created()`, `validation_error!()`)
       - Key: Entity auto-representation
    5. **`.claude/skills/backend/references/testing-patterns.md`** - RSpec patterns

    **For frontend changes** (if diff contains `frontend/` files):
    2. **`.claude/skills/frontend/SKILL.md`** - Frontend patterns overview
    3. **`.claude/skills/frontend/references/core-patterns.md`** - React/TypeScript patterns
    4. **`.claude/skills/frontend/references/data-fetching.md`** - API integration patterns
    5. **`.claude/skills/frontend/references/testing.md`** - Testing patterns

    Use the skill files as the source of truth for Andela-specific patterns and conventions.

    ## Review Focus Areas:

    Verify adherence to patterns and rules defined in the skill files. Focus on:

    ### Critical Review Areas
    1. **Security & Authorization**
       - Authentication and authorization properly implemented
       - No SQL injection risks (string interpolation in SQL)
       - Proper error handling and validation
       - Sensitive data protection

    2. **Potential Bugs**
       - Logic errors and uncovered edge cases
       - Race conditions and concurrency issues
       - Nil/null safety gaps
       - Boundary conditions

    3. **Performance Issues**
       - N+1 queries (check for missing includes/joins)
       - Inefficient database queries or missing indexes
       - Unnecessary eager loading
       - Missing pagination for large datasets

    4. **Code Quality Standards (from CLAUDE.md and skill files)**
       - Complex logic extracted into utility functions
       - TypeScript strict mode (no `any` types)
       - Guard clauses and early returns used
       - Functions are small and single-purpose
       - Tests are focused and use meaningful data

    5. **Project-Specific Patterns (from skill files)**
       - Backend: ServiceActor patterns (`fail!(error:)`, input/output declarations)
       - Backend: Grape API patterns (response helpers, entity serialization)
       - Frontend: React patterns (component structure, hooks usage)
       - Frontend: Data fetching patterns (API client usage)

    ### Review Categories:

    Classify each issue as:

    **🚫 BLOCKING**: Must be fixed before merge
    - Security vulnerabilities
    - Missing test coverage
    - Failing tests
    - Requirements not met
    - Framework convention violations (Rails/React)
    - Performance issues in production code
    - Code not formatted with `pnpm run format`

    **⚠️ NON-BLOCKING**: Should be addressed (create TODO or tech debt ticket)
    - Confusing naming
    - Performance issues behind feature flags
    - Code style issues
    - Missing E2E test coverage
    - Code organization improvements

    **💡 SUGGESTIONS**: Nice to have (discretionary)
    - Alternative approaches
    - Minor optimizations
    - Style preferences (use "nit:")
    - Additional comments for maintainability

    ## Approach:

    Use the **Socratic method** with an **empathetic approach**:
    - Ask questions rather than demand changes: "Could we consider...?", "What would happen if...?", "Is this intentional?"
    - Acknowledge what's done well before critiquing
    - Emphasize collaboration and learning
    - Provide context for suggestions
    - Include code examples where helpful

    ## Output Format:

    Structure your review as:

    ```markdown
    # Code Review: [Feature Name]

    ## Overview
    [Empathetic summary - acknowledge good work, provide context]

    ---

    ## 🚫 Blocking Issues

    ### 1. [Issue Title]
    **Location**: `file:line`

    **Question**: [Socratic question]
    **Context**: [Why this matters]
    **Request**: [What needs to change]

    ---

    ## ⚠️ Non-Blocking Issues
    [Same format as blocking]

    ---

    ## 💡 Suggestions
    [Same format]

    ---

    ## ✅ What I Really Liked
    [List positive aspects]

    ---

    ## Questions for Discussion
    [Product/business questions to align on]

    ---

    ## Summary
    **Must Address Before Merge**: [Checklist]
    **Should Address**: [Checklist]
    **Nice to Have**: [Checklist]
    ```

    Return the complete review in markdown format. Be thorough but concise.
````

### 3. Write Review Output

Write the agent's review output to the branch-specific review file:

```yaml
Write:
  file_path: '{review_file}'
  content: '{agent_review_output}'
```

### 4. Inform User

Provide summary to user:

```
✅ Code review complete!

📄 Diff saved to: {diff_file}
📄 Review saved to: {review_file}

Summary:
- Blocking issues: {count}
- Non-blocking issues: {count}
- Suggestions: {count}

Next steps:
1. Review the detailed feedback in {review_file}
2. Address blocking issues before requesting PR approval
3. Consider non-blocking issues and suggestions
4. Discuss any questions with your team
```

### 5. Optional: Post to GitHub PR

If you want to post the review as a PR comment, run:

```bash
gh pr comment --body-file {review_file}
```

Or ask the user:

```yaml
AskUserQuestion:
  questions:
    - question: 'Post this review as a PR comment?'
      header: 'GitHub PR'
      multiSelect: false
      options:
        - label: 'Yes, post to PR'
          description: 'Comment will be visible to all reviewers'
        - label: 'No, keep local only'
          description: 'Review stays in tmp/ directory'
```

If user selects "Yes", verify gh CLI is available and run:

```bash
# Check if gh CLI is installed
if ! command -v gh &> /dev/null; then
    echo "❌ GitHub CLI (gh) is not installed."
    echo "Install: https://cli.github.com/"
    exit 1
fi

# Verify there's an active PR
if ! gh pr view &> /dev/null; then
    echo "❌ No pull request found for current branch."
    echo "Create one first: gh pr create"
    exit 1
fi

# Post the review
gh pr comment --body-file {review_file}
```

## Tips

- **Rebase strategy**: Uses `git rebase` to keep clean linear history with main
- **Includes everything**: Captures committed changes, uncommitted changes, AND
  new untracked files
- **Incremental file naming**: Automatically creates `-diff-1.txt`,
  `-diff-2.txt`, etc. to avoid overwriting previous reviews
- **Stash protection**: Automatically stashes/restores uncommitted work during
  rebase
- **Conflict detection**: Stops if rebase conflicts occur with clear resolution
  instructions
- **Specialized agents**: Uses code-analyzer for deep analysis and context
  management
- **Safe operations**: Returns to your feature branch after updating main

## Workflow Summary

```
Current Branch (feature/add-login)
    ↓
Stash uncommitted changes (if any)
    ↓
Checkout & Update main from origin
    ↓
Return to feature branch & restore stash
    ↓
Rebase feature/add-login onto main
    ↓
Generate Diff (main vs HEAD + uncommitted + new files)
    ↓
Save to tmp/git-diffs/feature-add-login-diff.txt
(or -diff-1.txt, -diff-2.txt if file exists)
    ↓
AI Code Review via code-analyzer agent
    ↓
Save to tmp/code-reviews/feature-add-login-review.md
(or -review-1.md, -review-2.md if file exists)
```

## Note on Review Quality

This command provides a principal engineer-level review using:

- **Skill-based review**: Reads backend/frontend skill files for project-specific patterns
- **Project standards**: CLAUDE.md code style and testing preferences
- **Pattern enforcement**: ServiceActor conventions, Grape API patterns, React patterns
- **Socratic method**: Collaborative, question-based feedback
- **Empathetic approach**: Constructive, learning-focused communication

The review aims to maintain high code quality while fostering a positive,
educational environment for all team members.
