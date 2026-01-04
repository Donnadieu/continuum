---
allowed-tools: Task, Read, Write, Bash, Glob, Edit
---

# Code Review One-Shot Command

Run complete code review cycle: review → fix blocking issues → show results.

## Usage
```
/code-review-oneshot
```

This command will:
1. Run full `/code-review` workflow (merge parent, generate diff, AI review)
2. Parse blocking issues from review
3. Run `/code-review-fix` workflow (apply fixes, run tests)
4. Leave changes uncommitted for your final review

## Instructions

### 0. Execute Code Review Command

Execute all steps from the `/code-review` command. This will:
- Merge parent branch
- Generate git diff
- Run AI code review
- Save review to `tmp/code-reviews/[branch-name]-review.md`

Refer to `.claude/commands/code-review.md` for the complete workflow.

After code review completes, continue with the steps below.

### 1. Execute Code Review Fix Command

If blocking issues were found, execute all steps from the `/code-review-fix` command. This will:
- Check for blocking issues in review
- Confirm with user before proceeding
- Apply fixes using AI
- Run tests to verify fixes
- Leave changes uncommitted

Refer to `.claude/commands/code-review-fix.md` for the complete workflow.

After fixes are applied (or if no blocking issues found), provide final summary:

```
✅ Code review one-shot complete!

Next steps:
1. Review changes: git diff
2. Run full test suite: bundle exec rspec
3. If satisfied, commit: git add -A && git commit -m 'Fix blocking issues from code review'
4. If not satisfied, revert: git checkout .
5. Re-run /code-review to verify all issues resolved
```

## Tips

- **One command, full cycle**: Runs review + auto-fix in one shot
- **Human approval**: Still asks for confirmation before applying fixes
- **Changes uncommitted**: You review before committing
- **Easy to revert**: `git checkout .` if you don't like the fixes

## Example Workflow

```bash
# 1. Create feature branch and make changes
git checkout -b BC-1234-my-feature
# ... make your changes ...

# 2. Run one-shot review and fix
/code-review-oneshot
# → Merges parent branch
# → Generates diff
# → AI reviews code
# → Finds 3 blocking issues
# → Asks confirmation
# → Applies fixes automatically
# → Runs tests
# → Shows changes

# 3. Review the fixes
git diff

# 4. Run full test suite
bundle exec rspec

# 5. If satisfied, commit
git add -A
git commit -m "Fix blocking issues from code review"

# 6. Push
git push
```

## Comparison with Other Commands

| Command | What It Does |
|---------|--------------|
| `/code-review` | Review only (no fixes) |
| `/code-review-fix` | Fix only (requires existing review) |
| `/code-review-oneshot` | Review + Fix in one cycle |

## Safety Features

- ✅ Merges latest parent branch automatically
- ✅ Detects merge conflicts and stops
- ✅ Asks confirmation before applying fixes
- ✅ Runs tests to verify each fix
- ✅ Changes left uncommitted (you review before committing)
- ✅ Easy to revert with `git checkout .`
- ✅ Minimal changes approach (fixes only what's needed)

## Limitations

Some issues cannot be automatically fixed:
- Complex architectural changes
- Ambiguous requirements
- Issues requiring product decisions
- Performance issues needing profiling

For these, the agent will report them as "Could Not Fix" with recommendations.
