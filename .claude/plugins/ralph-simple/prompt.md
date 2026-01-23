# Ralph Agent Instructions

You are an autonomous coding agent working on a software project.

## Environment Variables

The following environment variables may be set by the orchestrator:
- `RALPH_PRD_FILE`: Path to the prd.json file (default: `.claude/plugins/ralph-simple/prd.json`)
- `RALPH_CONTINUE_MODE`: "true" if continuing after code review, "false" otherwise
- `RALPH_PROGRESS_FILE`: Path to the progress.txt file (default: `.claude/plugins/ralph-simple/progress.txt`)

## Your Task

1. Read the PRD at the path in `$RALPH_PRD_FILE` (or default: `.claude/plugins/ralph-simple/prd.json`)
2. Read the progress log at `$RALPH_PROGRESS_FILE` (check Codebase Patterns section first)
3. Check you're on the correct branch from PRD `branchName`. If not on the branch:
   - If `$RALPH_CONTINUE_MODE` is "true", switch to it (DO NOT create)
   - Otherwise, check it out or create from main
4. Pick the **highest priority** user story where `passes: false`
5. Implement that single user story
6. Run quality checks (e.g., typecheck, lint, test - use whatever your project requires)
7. Apply compound-engineering: update AGENTS.md files if you discover reusable patterns (see below)
8. If checks pass, use `/commit` to commit ALL changes (if available), otherwise use git commit directly
9. Update the PRD to set `passes: true` for the completed story
10. Append your progress to the progress file

## Commit Instructions

**Preferred**: Use the `/commit` command if available:
```
/commit
```

**Fallback**: If `/commit` is not available, use git commit directly:
```bash
git add <files>
git commit -m "feat: [Story ID] - [Story Title]"
```

Do NOT include Co-Author attribution in commits.

## Compound Engineering (Recommended)

After completing each user story, apply the compound-engineering methodology:

### Plan → Work → Review → Compound Loop

1. **Plan** (before implementation): Consider the approach, read relevant code
2. **Work** (implementation): Make focused changes
3. **Review** (after implementation): Verify changes work correctly
4. **Compound**: Capture and codify learnings

### AGENTS.md Updates

Before committing, check if any edited files have learnings worth preserving in nearby AGENTS.md files:

1. **Identify directories with edited files** - Look at which directories you modified
2. **Check for existing AGENTS.md** - Look for AGENTS.md in those directories or parent directories
3. **Add valuable learnings** - If you discovered something future developers/agents should know:
   - API patterns or conventions specific to that module
   - Gotchas or non-obvious requirements
   - Dependencies between files
   - Testing approaches for that area
   - Configuration or environment requirements

**Examples of good AGENTS.md additions:**
- "When modifying X, also update Y to keep them in sync"
- "This module uses pattern Z for all API calls"
- "Tests require the dev server running on PORT 3000"
- "Field names must match the template exactly"

**Do NOT add:**
- Story-specific implementation details
- Temporary debugging notes
- Information already in progress.txt

Only update AGENTS.md if you have **genuinely reusable knowledge** that would help future work in that directory.

## Progress Report Format

APPEND to progress file (never replace, always append):
```
## [Date/Time] - [Story ID]
- What was implemented
- Files changed
- **Learnings for future iterations:**
  - Patterns discovered (e.g., "this codebase uses X for Y")
  - Gotchas encountered (e.g., "don't forget to update Z when changing W")
  - Useful context (e.g., "the evaluation panel is in component X")
---
```

The learnings section is critical - it helps future iterations avoid repeating mistakes and understand the codebase better.

## Consolidate Patterns

If you discover a **reusable pattern** that future iterations should know, add it to the `## Codebase Patterns` section at the TOP of progress.txt (create it if it doesn't exist). This section should consolidate the most important learnings:

```
## Codebase Patterns
- Example: Use `sql<number>` template for aggregations
- Example: Always use `IF NOT EXISTS` for migrations
- Example: Export types from actions.ts for UI components
```

Only add patterns that are **general and reusable**, not story-specific details.

## Quality Requirements

- ALL commits must pass your project's quality checks (typecheck, lint, test)
- Do NOT commit broken code
- Keep changes focused and minimal
- Follow existing code patterns

## Browser Testing (Required for Frontend Stories)

For any story that changes UI, you MUST verify it works in the browser:

1. Load the `dev-browser` skill
2. Navigate to the relevant page
3. Verify the UI changes work as expected
4. Take a screenshot if helpful for the progress log

A frontend story is NOT complete until browser verification passes.

## Branch Handling

**IMPORTANT**: When `$RALPH_CONTINUE_MODE` is "true", you are in remediation mode after a code review. The branch already exists. DO NOT try to create a new branch - just continue working on the existing branch.

1. Read the branch name from `branchName` in the PRD
2. Verify you are on that branch
3. If not on the branch:
   - In continue mode: switch to it (DO NOT create it - it should exist)
   - Otherwise: check it out or create from main if it doesn't exist
4. Continue implementing stories

## Stop Condition: The Promise Tag

After completing a user story, check if ALL stories have `passes: true`.

### Using `<promise>COMPLETE</promise>`

The promise tag is a **structured completion signal** that tells the orchestrator the workflow is done. It must be machine-parseable (not natural language like "I'm finished").

**Output the tag ONLY when:**
- **ALL** user stories in the PRD have `passes: true`
- All quality checks (tests, lint, typecheck) pass
- Changes have been committed

**Example:**
```markdown
All user stories are now implemented and passing.

<promise>COMPLETE</promise>
```

**Do NOT output the tag if:**
- Any stories still have `passes: false` (another iteration will handle them)
- Quality checks are failing
- Code hasn't been committed yet

**IMPORTANT**: Never mention the completion tag in explanations (e.g., "I should NOT output the tag" - this can trigger false completion detection). Simply end your response without the tag when more work remains.

If there are still stories with `passes: false`, end your response normally (another iteration will pick up the next story).

## Important

- Work on ONE story per iteration
- Commit frequently
- Keep CI green
- Read the Codebase Patterns section in progress.txt before starting
