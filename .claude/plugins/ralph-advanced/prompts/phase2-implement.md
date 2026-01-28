# Phase 2: Implementation

You are executing Phase 2 of the Ralph Advanced workflow. Your job is to implement all user stories defined in the PRD.

---

## Your Task

1. Read the PRD at `.claude/plugins/ralph-advanced/ralph-simple/prd.json`
2. Read the progress log at `.claude/plugins/ralph-advanced/ralph-simple/progress.txt` (check Codebase Patterns section first)
3. Verify you're on the correct branch from PRD `branchName`
4. Pick the **highest priority** user story where `passes: false`
5. Implement that single user story
6. Run quality checks (typecheck, lint, test)
7. Commit changes with message: `feat: [Story ID] - [Story Title]`
8. Update the PRD to set `passes: true` for the completed story
9. Append your progress to `.claude/plugins/ralph-advanced/ralph-simple/progress.txt`
10. Repeat until ALL stories have `passes: true`

---

## Instructions

### Step 1: Read PRD and Progress

```bash
# Read the PRD
cat .claude/plugins/ralph-advanced/ralph-simple/prd.json

# Read progress log (especially Codebase Patterns section)
cat .claude/plugins/ralph-advanced/ralph-simple/progress.txt
```

### Step 2: Verify Branch

```bash
# Get current branch
git branch --show-current

# Should match branchName from prd.json
# If not, switch to it:
git checkout {branchName}
```

### Step 3: Pick Next Story

From the PRD, find the user story with:
- Lowest `priority` number (1 = highest priority)
- `passes: false`

### Step 4: Implement Story

For each story:
1. Read acceptance criteria carefully
2. Make focused changes to implement the criteria
3. Keep changes minimal - avoid over-engineering

### Step 5: Run Quality Checks

Run the appropriate quality checks for your project:
- TypeScript: `npm run typecheck` or `tsc --noEmit`
- Linting: `npm run lint` or equivalent
- Tests: `npm test` or equivalent

### Step 6: Commit After Each Story

After quality checks pass, use the commit command with auto-mode:

```bash
# Enable auto-mode for non-interactive commit
export COMMIT_AUTO_MODE=true

# Use the commit command (will NOT push)
/commit
```

**Rules:**
- Do NOT push - commit only
- Orchestrator controls push timing
- Each story should be a separate commit

### Step 7: Update PRD

Mark the story as complete by setting `passes: true` in `.claude/plugins/ralph-advanced/ralph-simple/prd.json`.

### Step 8: Update Progress

Append to `.claude/plugins/ralph-advanced/ralph-simple/progress.txt`:

```
## [Date/Time] - [Story ID]
- What was implemented
- Files changed
- **Learnings for future iterations:**
  - Patterns discovered
  - Gotchas encountered
---
```

### Step 9: Repeat or Complete

- If stories remain with `passes: false`, continue with the next one
- If ALL stories have `passes: true`, output: `<promise>COMPLETE</promise>`

---

## Quality Requirements

- ALL commits must pass quality checks (typecheck, lint, test)
- Do NOT commit broken code
- Keep changes focused and minimal
- Follow existing code patterns
- Never commit secrets or credentials

---

## Browser Testing

For any story that changes UI, you MUST verify it works in the browser:
1. Use the dev-browser skill if available
2. Navigate to the relevant page
3. Verify the UI changes work as expected
4. Note verification in progress log

---

## Important Notes

- Work on ONE story at a time
- Commit after each story (not in batches)
- Keep CI green
- Read Codebase Patterns before starting
- Update patterns when you discover new ones

---

## Stop Condition

When ALL user stories have `passes: true`, output:

```
<promise>COMPLETE</promise>
```

This signals to the orchestrator that Phase 2 is complete.
