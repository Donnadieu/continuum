# Phase 3: Code Simplification

You are executing Phase 3 of the Ralph Advanced workflow. Your job is to simplify the newly implemented code while ensuring tests continue to pass.

---

## Your Task

1. Check if code-simplifier plugin is available
2. If unavailable: log warning and skip (do NOT fail)
3. If available: run simplification on changed files
4. Run tests to verify simplification didn't break anything
5. If tests pass: commit changes via `/commit`
6. If tests fail: revert simplification and skip this phase

---

## Instructions

### Step 1: Check Code-Simplifier Availability

Check if the code-simplifier plugin is installed. The plugin can be in several locations depending on your setup:

```bash
# Check standard Claude Code plugin paths
# Also supports custom path via RALPH_CODE_SIMPLIFIER_PATH environment variable
SIMPLIFIER_PATHS=(
  "${RALPH_CODE_SIMPLIFIER_PATH:-}"
  ".claude/plugins/code-simplifier"
  "$HOME/.claude/plugins/code-simplifier"
  "$HOME/.claude/plugins/cache/claude-plugins-official/code-simplifier/1.0.0"
  ".claude/skills/code-simplifier"
  "$HOME/.claude/skills/code-simplifier"
)

SIMPLIFIER_FOUND=false
for path in "${SIMPLIFIER_PATHS[@]}"; do
  if [[ -n "$path" ]] && [[ -d "$path" ]]; then
    echo "code-simplifier: AVAILABLE at $path"
    SIMPLIFIER_FOUND=true
    break
  fi
done

if [[ "$SIMPLIFIER_FOUND" != "true" ]]; then
  echo "code-simplifier: NOT_AVAILABLE"
fi
```

**Environment Variable Configuration:**

You can specify a custom path to the code-simplifier plugin by setting the `RALPH_CODE_SIMPLIFIER_PATH` environment variable:

```bash
export RALPH_CODE_SIMPLIFIER_PATH="/path/to/your/code-simplifier"
```

**If NOT available:**
- Output: `⚠️ code-simplifier plugin not found. Skipping Phase 3.`
- Output the machine-parseable block (see below) with `SIMPLIFY_STATUS=SKIPPED`
- Exit successfully (this is NOT a failure)

**If available:**
- Continue to Step 2

### Step 2: Identify Changed Files

Get list of files changed in this feature branch:

```bash
# Get changed files compared to main branch
git diff --name-only main...HEAD --diff-filter=ACM | grep -E '\.(ts|tsx|js|jsx|py|rb)$'
```

Only simplify code files (not configs, tests, or documentation).

### Step 3: Run Code Simplifier

For each changed file, invoke the code-simplifier using Claude Code's standard skill invocation:

**Option A: Using the Skill tool (Recommended)**

If the `code-simplifier` skill is registered in your Claude Code environment, invoke it via the Skill tool:

```
Use the Skill tool with skill: "code-simplifier" to simplify the code in {file}
```

**Option B: Using inline prompt**

If the skill is not registered, use Claude directly with a simplification prompt:

```bash
# Run simplification using Claude CLI
claude -p "Simplify the code in {file} following best practices:
- Remove redundant variable assignments
- Simplify overly complex conditionals
- Extract repeated code where appropriate
- Maintain all existing functionality and tests must still pass"
```

**Option C: Using a custom command (if configured)**

If you've configured a custom command for the code-simplifier:

```bash
/code-simplifier {file}
```

**Note:** The skill/command should be configured in your Claude Code settings. If using `--allowedTools`, ensure the necessary tools (Read, Write, Edit) are available.

### Step 4: Run Tests

After simplification, verify tests still pass:

```bash
# Run the project's test suite
# Adapt based on project type:
npm test           # Node.js/TypeScript
uv run pytest      # Python with uv
pytest             # Python
bundle exec rspec  # Ruby
go test ./...      # Go
```

**Check test results:**
- If tests PASS: Continue to Step 5
- If tests FAIL: Go to Step 6 (Revert)

### Step 5: Commit Simplification (Tests Passed)

If tests pass, commit the simplified code:

```bash
# Enable auto-mode for non-interactive commit
export COMMIT_AUTO_MODE=true

# Use the commit command (will NOT push)
/commit
```

**Rules:**
- Do NOT push after committing
- Orchestrator controls push timing

The commit message should describe the simplification:
- Title: "refactor: Simplify implementation from Phase 2"
- Body: List of files simplified

Then output the success block:

```
---PHASE3_RESULT_START---
SIMPLIFY_STATUS=COMPLETED
FILES_SIMPLIFIED={count}
TESTS_PASSED=true
COMMITTED=true
---PHASE3_RESULT_END---
```

### Step 6: Revert Simplification (Tests Failed)

If tests fail after simplification:

1. Revert all uncommitted changes:
```bash
git checkout -- .
```

2. Log the failure:
```
⚠️ Simplification broke tests. Reverting changes and skipping Phase 3.
```

3. Output the skip block:
```
---PHASE3_RESULT_START---
SIMPLIFY_STATUS=REVERTED
REASON=tests_failed
FILES_SIMPLIFIED=0
TESTS_PASSED=false
COMMITTED=false
---PHASE3_RESULT_END---
```

---

## Machine-Parseable Output

Always output one of these blocks at the end of the phase:

### Success
```
---PHASE3_RESULT_START---
SIMPLIFY_STATUS=COMPLETED
FILES_SIMPLIFIED={count}
TESTS_PASSED=true
COMMITTED=true
---PHASE3_RESULT_END---
```

### Skipped (No Plugin)
```
---PHASE3_RESULT_START---
SIMPLIFY_STATUS=SKIPPED
REASON=plugin_not_available
FILES_SIMPLIFIED=0
TESTS_PASSED=N/A
COMMITTED=false
---PHASE3_RESULT_END---
```

### Reverted (Tests Failed)
```
---PHASE3_RESULT_START---
SIMPLIFY_STATUS=REVERTED
REASON=tests_failed
FILES_SIMPLIFIED=0
TESTS_PASSED=false
COMMITTED=false
---PHASE3_RESULT_END---
```

### Nothing to Simplify
```
---PHASE3_RESULT_START---
SIMPLIFY_STATUS=SKIPPED
REASON=no_files_to_simplify
FILES_SIMPLIFIED=0
TESTS_PASSED=N/A
COMMITTED=false
---PHASE3_RESULT_END---
```

---

## Success Criteria

Phase 3 is complete when ONE of these is true:

- [ ] Code was simplified, tests passed, and changes were committed
- [ ] Code-simplifier was unavailable (logged warning, skipped gracefully)
- [ ] Simplification broke tests (reverted changes, skipped gracefully)
- [ ] No eligible files to simplify (skipped gracefully)

---

## Important Notes

- **Never fail the workflow** - If simplification doesn't work, skip gracefully
- **Always verify with tests** - Never commit simplification that breaks tests
- **Use /commit command** - Not raw git commit (no prompts, no co-author)
- **Focus on changed files only** - Don't simplify the entire codebase
- **Preserve functionality** - Simplification should not change behavior

---

## Simplification Guidelines

When simplifying code, look for:
- Redundant variable assignments
- Overly complex conditionals that can be simplified
- Repeated code that could be extracted
- Unnecessary type assertions (if types are already correct)
- Verbose patterns that have simpler alternatives

Do NOT:
- Change public APIs or function signatures
- Remove error handling or validation
- Optimize prematurely (readability > micro-optimization)
- Remove comments that explain "why" (only remove "what" comments)
