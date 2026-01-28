# Phase 5: Code Review

You are executing Phase 5 of the Ralph Advanced workflow. Your job is to run comprehensive code review and save findings for Phase 6 to process.

---

## State Directory Context

All state files should be written to the Ralph state directory:
- Default path: `.claude/plugins/ralph-advanced/state/`
- Can be overridden via `RALPH_STATE_DIR` environment variable
- Use `${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}` pattern in scripts

**State files created by this phase:**
- `${RALPH_STATE_DIR}/review-findings.json` - Review findings for Phase 6

---

## Your Task

1. Run the `/code-review` command to analyze all changes
2. Parse the review findings by severity
3. Save all findings to state for Phase 6 to present to user
4. Output machine-parseable result for orchestrator

---

## Instructions

### Step 1: Run Code Review

Execute the code review command:

```
/code-review
```

This will:
- Generate a git diff against main branch
- Launch 4 parallel specialized review agents
- Save review to `tmp/code-reviews/{branch}-review.md`
- Output a parseable summary block

Wait for the review to complete and capture the output.

### Step 2: Parse Review Summary

The code-review command outputs a summary block:

```
---REVIEW_SUMMARY_START---
REVIEW_FILE={path}
CRITICAL_COUNT={n}
HIGH_COUNT={n}
MEDIUM_COUNT={n}
LOW_COUNT={n}
BLOCKING={true|false}
---REVIEW_SUMMARY_END---
```

Extract these values:
- `REVIEW_FILE`: Path to the full review document
- `CRITICAL_COUNT`: Number of critical security/data loss issues
- `HIGH_COUNT`: Number of high-severity bugs
- `MEDIUM_COUNT`: Number of medium code quality issues
- `LOW_COUNT`: Number of low-severity suggestions
- `BLOCKING`: Whether blocking issues were found

### Step 3: Save Findings to State

Regardless of severity, save all findings to state for Phase 6 to present to the user:

1. Read the review file at `REVIEW_FILE` path
2. Extract all findings by severity (CRITICAL, HIGH, MEDIUM, LOW)
3. Save to `${RALPH_STATE_DIR}/review-findings.json`:

```json
{
  "phase": "review",
  "timestamp": "{ISO timestamp}",
  "review_file": "{path to full review}",
  "findings": [
    {
      "id": "REV-001",
      "severity": "{CRITICAL|HIGH|MEDIUM|LOW}",
      "category": "{security|bug|quality|style}",
      "title": "{brief description}",
      "description": "{detailed description}",
      "file": "{affected file}",
      "line": "{line number if applicable}",
      "suggestion": "{recommended fix}"
    }
  ],
  "summary": {
    "critical_count": {n},
    "high_count": {n},
    "medium_count": {n},
    "low_count": {n},
    "blocking": {true|false}
  }
}
```

Phase 6 will present these findings to the user and ask which ones to fix.

### Step 3.5: Address Critical and High Findings (Remediation Loop)

Before proceeding to Step 4, attempt to automatically fix CRITICAL and HIGH findings within the remediation limit. MEDIUM and LOW findings are NOT fixed automatically - they are passed to Phase 6.

**Read remediation state:**

```bash
# Read current remediation attempt from orchestration state
STATE_DIR="${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}"
ORCHESTRATION_FILE="$STATE_DIR/orchestration.json"

# Get current attempt (default 0)
review_remediation_attempt=$(jq -r '.review_remediation_attempt // 0' "$ORCHESTRATION_FILE" 2>/dev/null || echo "0")

# Get max remediations (default 1)
MAX_REVIEW_REMEDIATIONS="${MAX_REVIEW_REMEDIATIONS:-1}"
if [[ -f "$ORCHESTRATION_FILE" ]]; then
  max_from_state=$(jq -r '.max_review_remediations // 1' "$ORCHESTRATION_FILE" 2>/dev/null || echo "1")
  MAX_REVIEW_REMEDIATIONS="${max_from_state}"
fi

echo "Review Remediation: attempt $review_remediation_attempt of $MAX_REVIEW_REMEDIATIONS"
```

**Remediation loop:**

If there are CRITICAL or HIGH findings and `review_remediation_attempt < MAX_REVIEW_REMEDIATIONS`:

1. **Increment attempt counter:**
   ```bash
   review_remediation_attempt=$((review_remediation_attempt + 1))
   jq ".review_remediation_attempt = $review_remediation_attempt" "$ORCHESTRATION_FILE" > tmp.json && mv tmp.json "$ORCHESTRATION_FILE"
   ```

2. **For each CRITICAL or HIGH finding:**
   - Analyze the finding and identify the fix
   - Apply the fix to the codebase
   - Verify the fix resolves the issue
   - Commit the fix:
     ```bash
     export COMMIT_AUTO_MODE=true
     /commit
     ```
   - Commit message pattern: `fix(review): Address REV-XXX {severity} - {description}`

3. **Update findings status:**
   - If fix verified: remove from CRITICAL/HIGH list
   - If fix failed: keep in list

4. **Loop continuation:**
   - If no CRITICAL/HIGH findings remain: proceed to Step 4
   - If CRITICAL/HIGH findings remain AND `review_remediation_attempt < MAX_REVIEW_REMEDIATIONS`: repeat loop
   - If CRITICAL/HIGH findings remain AND `review_remediation_attempt >= MAX_REVIEW_REMEDIATIONS`: proceed to Step 4 with remaining findings passed to Phase 6

**Important:** MEDIUM and LOW findings are NOT fixed in this phase. They are passed to Phase 6 for user decision.

**Example remediation commit:**

```bash
# After fixing REV-003 (CRITICAL security issue)
git add src/api/auth.ts
export COMMIT_AUTO_MODE=true
/commit
# Message: fix(review): Address REV-003 CRITICAL - Fix SQL injection in user query
```

### Step 4: Output Result Block

Always output one of these machine-parseable blocks at the end:

#### Clean Review (No Issues)

```
---PHASE5_RESULT_START---
REVIEW_STATUS=CLEAN
REVIEW_FILE={path}
CRITICAL_COUNT=0
HIGH_COUNT=0
MEDIUM_COUNT=0
LOW_COUNT=0
FINDINGS_FILE=N/A
---PHASE5_RESULT_END---
```

#### Findings Recorded (Issues Found)

```
---PHASE5_RESULT_START---
REVIEW_STATUS=FINDINGS
REVIEW_FILE={path}
CRITICAL_COUNT={n}
HIGH_COUNT={n}
MEDIUM_COUNT={n}
LOW_COUNT={n}
FINDINGS_FILE=${RALPH_STATE_DIR}/review-findings.json
---PHASE5_RESULT_END---
```

---

## Severity Guidelines

When parsing findings, understand severity levels:

**CRITICAL (Priority 1)**
- Security vulnerabilities (SQL injection, XSS, auth bypass)
- Data loss or corruption risks
- Production crash scenarios

**HIGH (Priority 2)**
- Bugs likely to cause production issues
- Memory leaks
- Race conditions

**MEDIUM (Priority 3 - not blocking)**
- Code quality issues that could cause future problems
- Missing error handling
- Unhandled edge cases

**LOW (Priority 4 - not blocking)**
- Style suggestions
- Minor optimization opportunities
- Documentation improvements

---

## Success Criteria

Phase 5 is complete when:

- [ ] Code review has been run
- [ ] All findings (if any) have been saved to ${RALPH_STATE_DIR}/review-findings.json
- [ ] Result block has been output for orchestrator

---

## Important Notes

- **Always run /code-review first** - Don't skip or simulate the review
- **Parse the summary block programmatically** - Don't rely on text matching
- **Preserve review files** - They provide audit trail
- **Save all findings to state** - Phase 6 will present them to user
- **Auto-fix CRITICAL/HIGH only** - MEDIUM and LOW findings passed to Phase 6 for user decision

---

## Example Flow

### Scenario 1: Clean Review

```
1. Run /code-review
2. Output shows no issues found
3. Log: "Code review passed - no issues found"
4. Output REVIEW_STATUS=CLEAN block
5. Proceed to Phase 6 (Confirmation)
```

### Scenario 2: Issues Found

```
1. Run /code-review
2. Output shows CRITICAL_COUNT=1, HIGH_COUNT=2
3. Read full review from REVIEW_FILE
4. Extract all findings to structured JSON
5. Save to ${RALPH_STATE_DIR}/review-findings.json
6. Output REVIEW_STATUS=FINDINGS block
7. Proceed to Phase 6 (Confirmation)
8. Phase 6 will present findings to user for confirmation
```
