---
allowed-tools: Task, Read, Write, Bash, Glob, Edit
---

# Code Fix Command

Automatically address blocking issues found in code reviews.

## Usage
```
/code-review-fix
```

This command will:
1. Check if a code review exists for current branch
2. Parse review for 🚫 BLOCKING issues
3. Use AI to generate fixes for each issue
4. Run relevant tests to verify fixes
5. Leave changes uncommitted for your review

## Instructions

### 0. Check Prerequisites

Verify code review exists and get branch info:

```bash
#!/bin/bash

# Get current branch
current_branch=$(git branch --show-current)
if [ -z "$current_branch" ]; then
  echo "❌ Not on a branch. Please checkout a feature branch."
  exit 1
fi

# Check if review file exists
review_file="tmp/code-reviews/${current_branch}-review.md"
if [ ! -f "$review_file" ]; then
  echo "❌ No code review found for branch: $current_branch"
  echo ""
  echo "Please run /code-review first to generate a review."
  exit 1
fi

echo "✅ Found code review: $review_file"
echo ""

# Store paths for later steps
echo "$current_branch" > tmp/.code-fix-branch
echo "$review_file" > tmp/.code-fix-review-file
```

### 1. Parse Review for Blocking Issues

Read the review file and extract blocking issues:

```yaml
Read:
  file_path: "{review_file}"
```

Count blocking issues in the markdown (look for `## 🚫 Blocking Issues` section).

If no blocking issues found:
```
✅ No blocking issues found in code review!

Your code is ready for PR. Consider addressing:
- ⚠️ Non-blocking issues (optional improvements)
- 💡 Suggestions (nice to have)
```

Exit if no blocking issues.

### 2. Confirm with User

Show summary and ask for confirmation:

```
📋 Found {count} blocking issue(s) in code review:

{list each blocking issue title}

⚠️  This will:
1. Apply fixes for each blocking issue
2. Run relevant tests to verify fixes
3. Leave changes uncommitted for your review

You can review with `git diff` and revert with `git checkout .` if needed.

Continue? (y/n)
```

If user says no, exit.

### 3. Launch Fix Agent

Use the code-analyzer agent to generate and apply fixes:

```yaml
Task:
  description: "Fix blocking issues from code review"
  subagent_type: "code-analyzer"
  prompt: |
    You are fixing blocking issues identified in a code review for branch `{current_branch}`.

    ## Code Review

    Read the code review at: {review_file}

    ## Your Task

    Fix ALL blocking issues (marked with 🚫) found in the review. For each issue:

    1. **Read the affected file(s)** completely
    2. **Understand the issue** from the review feedback
    3. **Generate the fix** following Boundless coding standards (AGENTS.md, CLAUDE.md)
    4. **Apply the fix** using the Edit tool
    5. **Update or add tests** if the issue relates to missing test coverage
    6. **Verify the fix** by running relevant tests

    ## Standards to Follow

    Before making changes, read:
    - **AGENTS.md** - Mandatory coding rules
    - **CLAUDE.md** - Architecture patterns
    - **.claude/skills/backend/SKILL.md** - Backend patterns (if backend changes)
    - **.claude/skills/frontend/SKILL.md** - Frontend patterns (if frontend changes)

    ## Testing Requirements

    - For Ruby changes: Run `bundle exec rspec spec/path/to/relevant_spec.rb`
    - For JavaScript changes: Run `yarn test path/to/relevant.test.tsx`
    - All tests must pass before proceeding to next issue

    ## Output Format

    For each issue fixed, provide:
    ```markdown
    ### Fixed: [Issue Title]
    **Files Changed**: file1.rb, file2.tsx
    **Changes Made**: Brief description of the fix
    **Tests Run**: spec/path/to/spec.rb (✅ passed)
    ```

    If any fix cannot be completed:
    ```markdown
    ### ⚠️ Could Not Fix: [Issue Title]
    **Reason**: Explanation of why fix couldn't be automated
    **Recommendation**: Manual steps needed
    ```

    ## Important

    - Make minimal changes to fix each issue
    - Follow existing code style and patterns
    - Do not introduce new issues while fixing
    - If uncertain, ask for clarification rather than guessing
```

### 4. Show Summary of Changes

After agent completes, show what changed:

```bash
#!/bin/bash

current_branch=$(cat tmp/.code-fix-branch)
review_file=$(cat tmp/.code-fix-review-file)

# Check if there are changes
if git diff-index --quiet HEAD --; then
  echo "⚠️  No changes made."
  exit 0
fi

# Show what changed
echo "📝 Changes made:"
echo ""
git status --short
echo ""
echo "📊 Detailed diff:"
git diff --stat
echo ""

# Clean up temp files
rm -f tmp/.code-fix-branch
rm -f tmp/.code-fix-review-file

echo "✅ Fixes applied!"
echo ""
echo "Next steps:"
echo "  1. Review changes: git diff"
echo "  2. Run tests: bundle exec rspec"
echo "  3. Commit if satisfied: git add -A && git commit -m 'Fix blocking issues from code review'"
echo "  4. Or revert if needed: git checkout ."
```

### 5. Inform User

Provide summary:

```
✅ Code fixes complete!

📊 Summary:
- Blocking issues fixed: {count}
- Files changed: {count}
- Tests run: {count} (all passed)

📝 Uncommitted changes ready for review

Next steps:
1. Review the changes: git diff
2. Run full test suite: bundle exec rspec
3. If satisfied, commit: git add -A && git commit
4. If not satisfied, revert: git checkout .
5. Re-run /code-review to verify all issues resolved
```

## Tips

- **Run /code-review first**: This command requires an existing review file
- **Review changes**: Always review the automated fixes before pushing
- **Test thoroughly**: Run full test suite after fixes
- **Iterative process**: May need multiple /code-fix runs for complex issues

## Safety Features

- ✅ Requires existing code review (prevents random changes)
- ✅ User confirmation before applying fixes
- ✅ Runs tests to verify each fix
- ✅ Changes left uncommitted (you review before committing)
- ✅ Easy to revert with `git checkout .`
- ✅ Minimal changes approach (fixes only what's needed)

## Example Workflow

```bash
# 1. Create and review your changes
git checkout -b feature/my-feature
# ... make changes ...

# 2. Run code review
/code-review

# 3. Review finds 3 blocking issues
# 4. Automatically fix them
/code-fix

# 5. Review the fixes made
git diff

# 6. Run tests
bundle exec rspec

# 7. If satisfied, commit
git add -A
git commit -m "Fix blocking issues from code review"

# 8. Verify all issues resolved
/code-review

# 9. Push changes
git push
```

## Limitations

Some issues cannot be automatically fixed:
- Complex architectural changes
- Ambiguous requirements
- Issues requiring product decisions
- Performance issues needing profiling

For these, the agent will report them as "Could Not Fix" with recommendations.
