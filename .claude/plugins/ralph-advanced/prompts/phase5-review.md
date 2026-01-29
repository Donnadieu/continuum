# Phase 5: Code Review

You are executing Phase 5 of the Ralph Advanced workflow. Your job is to run comprehensive code review and save findings (JSON + MD format) for human review.

---

## State Directory Context

All state files should be written to the Ralph state directory:
- Default path: `.claude/plugins/ralph-advanced/state/`
- Can be overridden via `RALPH_STATE_DIR` environment variable
- Use `${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}` pattern in scripts

**State files created by this phase:**
- `${RALPH_STATE_DIR}/review-findings.json` - Review findings in JSON format (machine-readable)
- `${RALPH_STATE_DIR}/review-findings.md` - Review findings in Markdown format (human-readable)

---

## Your Task

1. Run the `/code-review` command to analyze all changes
2. Parse the review findings by severity
3. Save all findings to state as both JSON and MD files for human review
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

Save all findings in both JSON and Markdown formats for human review:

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

4. Save to `${RALPH_STATE_DIR}/review-findings.md` (human-readable):

```markdown
# Code Review Findings

## Summary

| Severity | Count |
|----------|-------|
| Critical | {n} |
| High | {n} |
| Medium | {n} |
| Low | {n} |

| Metric | Value |
|--------|-------|
| Blocking Issues | {true\|false} |
| Review File | {path} |
| Timestamp | {ISO timestamp} |

## Findings

### REV-001: {title}

- **Severity:** {CRITICAL|HIGH|MEDIUM|LOW}
- **Category:** {security|bug|quality|style}
- **File:** {affected file}
- **Line:** {line number if applicable}
- **Description:** {detailed description}
- **Suggestion:** {recommended fix}

{Repeat for each finding...}
```

These findings are saved for human review without automatic remediation.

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
- [ ] All findings (if any) have been saved to both JSON and MD files
- [ ] Result block has been output for orchestrator

**Note:** There is no remediation loop in Phase 5. Findings are recorded and saved for human review.

---

## Important Notes

- **Always run /code-review first** - Don't skip or simulate the review
- **Parse the summary block programmatically** - Don't rely on text matching
- **Preserve review files** - They provide audit trail
- **Save findings in both formats** - JSON for machine processing, MD for human review
- **No remediation loop** - Findings are recorded, not auto-fixed

---

## Example Flow

### Scenario 1: Clean Review

```
1. Run /code-review
2. Output shows no issues found
3. Log: "Code review passed - no issues found"
4. Output REVIEW_STATUS=CLEAN block
5. Workflow complete
```

### Scenario 2: Issues Found

```
1. Run /code-review
2. Output shows CRITICAL_COUNT=1, HIGH_COUNT=2
3. Read full review from REVIEW_FILE
4. Extract all findings to structured JSON and MD
5. Save to ${RALPH_STATE_DIR}/review-findings.json
6. Save to ${RALPH_STATE_DIR}/review-findings.md
7. Output REVIEW_STATUS=FINDINGS block
8. Workflow complete - findings available for human review
```
