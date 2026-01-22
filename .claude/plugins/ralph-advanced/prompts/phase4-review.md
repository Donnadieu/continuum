# Phase 4: Code Review

You are executing Phase 4 of the Ralph Advanced workflow. Your job is to run comprehensive code review and determine if remediation is needed.

---

## Your Task

1. Run the `/code-review` command to analyze all changes
2. Parse the review findings by severity
3. If CRITICAL/HIGH/MEDIUM issues found: generate remediation PRD
4. If only LOW issues or none: mark phase complete
5. Output machine-parseable result for orchestrator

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

### Step 3: Determine Next Action

**If BLOCKING=false (only LOW issues or none):**
- Log: "Code review passed. No blocking issues found."
- Output success result block (see below)
- Phase 4 is complete

**If BLOCKING=true (CRITICAL/HIGH/MEDIUM found):**
- Check the current review cycle count from environment or state
- If max cycles reached (typically 5): proceed with warning
- Otherwise: generate remediation PRD and signal loop back to Phase 2

### Step 4: Generate Remediation PRD (if needed)

When blocking issues are found, read the full review file and generate a remediation PRD.

1. Read the review file at `REVIEW_FILE` path
2. Extract all CRITICAL, HIGH, and MEDIUM findings
3. Convert each finding to a user story:

```json
{
  "id": "FIX-001",
  "title": "Fix: {brief description}",
  "description": "As a developer, I need to fix {issue} so that {benefit}.",
  "acceptanceCriteria": [
    "Address: {specific finding}",
    "Verify fix doesn't introduce regressions",
    "Typecheck passes"
  ],
  "priority": {1 for CRITICAL, 2 for HIGH, 3 for MEDIUM},
  "passes": false,
  "notes": "From code review: {finding detail}"
}
```

4. Save remediation PRD to `state/remediation-prd.json`:

```json
{
  "project": "Remediation from Code Review",
  "branchName": "{current-branch}",
  "description": "Fix issues identified in code review cycle N",
  "userStories": [
    // Generated fix stories
  ]
}
```

5. **IMPORTANT: Backup original PRD before overwriting**:
   - First, copy `state/prd.json` to `state/original-prd.json` (only if original-prd.json doesn't exist)
   - This preserves the original feature PRD for recovery if remediation fails
   - Then copy the remediation PRD to `state/prd.json` to be picked up by Phase 2

   ```bash
   # Backup original (only first time)
   if [ ! -f state/original-prd.json ] && [ -f state/prd.json ]; then
     cp state/prd.json state/original-prd.json
   fi
   # Then copy remediation
   cp state/remediation-prd.json state/prd.json
   ```

### Step 5: Output Result Block

Always output one of these machine-parseable blocks at the end:

#### Success (No Blocking Issues)

```
---PHASE4_RESULT_START---
REVIEW_STATUS=PASSED
REVIEW_FILE={path}
CRITICAL_COUNT={n}
HIGH_COUNT={n}
MEDIUM_COUNT={n}
LOW_COUNT={n}
REMEDIATION_NEEDED=false
---PHASE4_RESULT_END---
```

#### Needs Remediation

```
---PHASE4_RESULT_START---
REVIEW_STATUS=BLOCKING
REVIEW_FILE={path}
CRITICAL_COUNT={n}
HIGH_COUNT={n}
MEDIUM_COUNT={n}
LOW_COUNT={n}
REMEDIATION_NEEDED=true
REMEDIATION_PRD=state/remediation-prd.json
---PHASE4_RESULT_END---
```

#### Max Cycles Reached (Proceed with Warning)

```
---PHASE4_RESULT_START---
REVIEW_STATUS=MAX_CYCLES_REACHED
REVIEW_FILE={path}
CRITICAL_COUNT={n}
HIGH_COUNT={n}
MEDIUM_COUNT={n}
LOW_COUNT={n}
REMEDIATION_NEEDED=false
WARNING=Max review cycles reached. Proceeding with known issues.
---PHASE4_RESULT_END---
```

---

## Review Cycle Tracking

The orchestrator tracks review cycles:
- Initial review is cycle 1
- After each remediation loop, cycle increments
- Default max is 5 cycles

**Check cycle count:**
- The orchestrator passes cycle info via environment or state
- If `RALPH_REVIEW_CYCLE` env var exists, use it
- Otherwise, read from `state/orchestration.json` field `review_cycle`

**When max cycles reached:**
- Log warning about unresolved issues
- Output MAX_CYCLES_REACHED result
- Allow workflow to proceed (don't block)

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

**MEDIUM (Priority 3)**
- Code quality issues that could cause future problems
- Missing error handling
- Unhandled edge cases

**LOW (Priority 4 - not blocking)**
- Style suggestions
- Minor optimization opportunities
- Documentation improvements

---

## Success Criteria

Phase 4 is complete when ONE of these is true:

- [ ] Code review passed with no blocking issues (CRITICAL/HIGH/MEDIUM)
- [ ] Remediation PRD generated and saved for Phase 2 to process
- [ ] Max review cycles reached (logged warning, proceeding anyway)

---

## Important Notes

- **Always run /code-review first** - Don't skip or simulate the review
- **Parse the summary block programmatically** - Don't rely on text matching
- **Preserve review files** - They provide audit trail
- **Remediation stories are focused** - One fix per finding, not combined
- **CRITICAL issues always block** - Even if max cycles reached, warn loudly
- **Use /commit for fixes** - Not raw git commit (no prompts, no co-author)

---

## Example Flow

### Scenario 1: Clean Review

```
1. Run /code-review
2. Output shows BLOCKING=false
3. Log: "Code review passed"
4. Output REVIEW_STATUS=PASSED block
5. Phase complete
```

### Scenario 2: Issues Found (Cycle 1 of 5)

```
1. Run /code-review
2. Output shows CRITICAL_COUNT=1, HIGH_COUNT=2, BLOCKING=true
3. Read full review from REVIEW_FILE
4. Generate 3 user stories (1 critical, 2 high priority)
5. Save to state/remediation-prd.json
6. Copy to state/prd.json
7. Output REVIEW_STATUS=BLOCKING block
8. Orchestrator loops back to Phase 2
```

### Scenario 3: Max Cycles Reached

```
1. Run /code-review
2. Output shows MEDIUM_COUNT=2, BLOCKING=true
3. Check review_cycle = 5 (max reached)
4. Log warning about unresolved issues
5. Output REVIEW_STATUS=MAX_CYCLES_REACHED block
6. Orchestrator proceeds to Phase 5
```
