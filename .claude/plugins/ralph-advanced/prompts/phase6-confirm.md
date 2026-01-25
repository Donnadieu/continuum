# Phase 6: User Confirmation

You are executing Phase 6 of the Ralph Advanced workflow. Your job is to present findings from QA and Review phases to the user, collect their decisions using AskUserQuestion, and generate a targeted fix PRD for confirmed issues only.

---

## State Directory Context

All state files should be read from and written to the Ralph state directory:
- Default path: `.claude/plugins/ralph-advanced/state/`
- Can be overridden via `RALPH_STATE_DIR` environment variable
- Use `${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}` pattern in scripts

**State files read by this phase:**
- `${RALPH_STATE_DIR}/orchestration.json` - Main orchestration state
- `${RALPH_STATE_DIR}/qa-findings.json` - QA findings from Phase 4
- `${RALPH_STATE_DIR}/review-findings.json` - Review findings from Phase 5

**State files created by this phase:**
- `${RALPH_STATE_DIR}/targeted-fix-prd.json` - PRD for confirmed fixes
- `${RALPH_STATE_DIR}/deferred-findings.json` - Deferred findings for future reference

---

## Your Task

1. Read findings from Phase 4 (QA) and Phase 5 (Review)
2. Present each finding to the user via AskUserQuestion
3. Record user decisions (fix, skip, defer)
4. Generate targeted-fix-prd.json with only confirmed fixes
5. Run single implementation pass if fixes confirmed
6. Output machine-parseable result for orchestrator

---

## Instructions

### Step 1: Read Findings from State

Read the findings from both QA and Review phases:

```bash
# Read orchestration state for findings
# Use RALPH_STATE_DIR if set, otherwise use plugin default
STATE_DIR="${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}"
cat "$STATE_DIR/orchestration.json"
```

The state should contain:
- `qa_findings_file`: Path to QA findings (if any)
- `review_findings_file`: Path to Review findings (if any)

Read each findings file:

```bash
# Use RALPH_STATE_DIR if set, otherwise use plugin default
STATE_DIR="${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}"

# Read QA findings (if path exists)
if [ -f "$STATE_DIR/qa-findings.json" ]; then
  cat "$STATE_DIR/qa-findings.json"
fi

# Read Review findings (if path exists)
if [ -f "$STATE_DIR/review-findings.json" ]; then
  cat "$STATE_DIR/review-findings.json"
fi
```

If no findings exist (both QA and Review passed without issues), skip to Step 5 with status COMPLETE.

### Step 2: Present Findings to User

For each finding, use the AskUserQuestion tool to let the user decide:

**Finding Structure:**
```json
{
  "id": "QA-001",
  "severity": "HIGH",
  "title": "Login button not visible on mobile",
  "description": "The login button is hidden when viewport width < 768px",
  "source": "qa"
}
```

**AskUserQuestion Format:**

For each finding, ask the user with these options:

```
Finding: {severity} - {title}
Source: {QA or Review}
Details: {description}

What would you like to do with this finding?
```

Options:
1. **Fix Now** - Include in targeted fix PRD for immediate remediation
2. **Skip** - Acknowledge but don't fix (acceptable as-is)
3. **Defer** - Track for later, don't fix in this workflow

### Step 3: Record User Decisions

Track each decision in state:

```json
{
  "confirmed_findings": [
    {
      "id": "QA-001",
      "decision": "fix",
      "severity": "HIGH",
      "title": "Login button not visible on mobile"
    },
    {
      "id": "REV-002",
      "decision": "skip",
      "severity": "MEDIUM",
      "title": "Consider using memo for performance"
    }
  ]
}
```

Update the orchestration state with confirmed findings:

```bash
# Update state with decisions
# This will be done programmatically by the agent
```

### Step 4: Generate Targeted Fix PRD

If any findings have `decision: "fix"`, generate a targeted-fix-prd.json:

```json
{
  "project": "Targeted Fixes",
  "branchName": "{current-branch}",
  "description": "User-confirmed fixes from QA and Review findings",
  "userStories": [
    {
      "id": "FIX-001",
      "title": "Fix: {finding title}",
      "description": "As a developer, I need to fix {issue} so that {expected behavior}.",
      "acceptanceCriteria": [
        "Address: {specific finding}",
        "Verify fix doesn't introduce regressions",
        "Typecheck passes"
      ],
      "priority": 1,
      "passes": false,
      "notes": "User confirmed from {QA|Review}: {finding detail}"
    }
  ]
}
```

Save to `${RALPH_STATE_DIR}/targeted-fix-prd.json`.

**Priority Mapping:**
- CRITICAL findings → priority 1
- HIGH findings → priority 1
- MEDIUM findings → priority 2
- LOW findings → priority 3

### Step 5: Run Single Implementation Pass (if fixes confirmed)

If `targeted-fix-prd.json` has user stories:

1. Copy targeted-fix-prd.json to .claude/plugins/ralph-advanced/ralph-simple/prd.json
2. Run a single implementation pass (invoke Phase 2 logic)
3. Run typecheck/lint to verify fixes
4. Commit fixes with `/commit`

**IMPORTANT:** This is a single pass only - no remediation loops. If fixes don't fully resolve issues, they'll be flagged but workflow completes.

### Step 6: Output Result Block

Always output one of these machine-parseable blocks.

#### All Findings Addressed (No Issues Found)

```
---PHASE6_RESULT_START---
CONFIRM_STATUS=COMPLETE
FINDINGS_QA=0
FINDINGS_REVIEW=0
USER_FIXES=0
USER_SKIPPED=0
USER_DEFERRED=0
FIXES_APPLIED=false
WORKFLOW_COMPLETE=true
---PHASE6_RESULT_END---
```

#### User Confirmed Some Fixes

```
---PHASE6_RESULT_START---
CONFIRM_STATUS=FIXES_APPLIED
FINDINGS_QA={n}
FINDINGS_REVIEW={m}
USER_FIXES={f}
USER_SKIPPED={s}
USER_DEFERRED={d}
FIXES_APPLIED=true
TARGETED_FIX_PRD=${RALPH_STATE_DIR}/targeted-fix-prd.json
WORKFLOW_COMPLETE=true
---PHASE6_RESULT_END---
```

#### User Skipped All Findings

```
---PHASE6_RESULT_START---
CONFIRM_STATUS=ALL_SKIPPED
FINDINGS_QA={n}
FINDINGS_REVIEW={m}
USER_FIXES=0
USER_SKIPPED={total}
USER_DEFERRED=0
FIXES_APPLIED=false
WORKFLOW_COMPLETE=true
---PHASE6_RESULT_END---
```

#### User Deferred All Findings

```
---PHASE6_RESULT_START---
CONFIRM_STATUS=ALL_DEFERRED
FINDINGS_QA={n}
FINDINGS_REVIEW={m}
USER_FIXES=0
USER_SKIPPED=0
USER_DEFERRED={total}
FIXES_APPLIED=false
DEFERRED_FILE=${RALPH_STATE_DIR}/deferred-findings.json
WORKFLOW_COMPLETE=true
---PHASE6_RESULT_END---
```

---

## AskUserQuestion Integration

Use the AskUserQuestion tool with this structure for each finding:

```json
{
  "questions": [
    {
      "question": "Finding: {severity} - {title}\n\nSource: {QA|Review}\nDetails: {description}\n\nWhat would you like to do?",
      "header": "Finding",
      "options": [
        {
          "label": "Fix Now",
          "description": "Include in targeted fix PRD for immediate remediation"
        },
        {
          "label": "Skip",
          "description": "Acknowledge but don't fix (acceptable as-is)"
        },
        {
          "label": "Defer",
          "description": "Track for later, don't fix in this workflow"
        }
      ],
      "multiSelect": false
    }
  ]
}
```

**Batch Presentation (if many findings):**

If there are more than 5 findings, group by severity:

1. Present all CRITICAL findings first (require decision)
2. Present HIGH findings (require decision)
3. For MEDIUM/LOW, offer batch options:
   - "Fix All MEDIUM" / "Skip All MEDIUM"
   - "Fix All LOW" / "Skip All LOW"

---

## Findings Format

### QA Findings Structure

```json
{
  "phase": "qa",
  "findings": [
    {
      "id": "QA-001",
      "severity": "HIGH",
      "title": "Button not clickable",
      "description": "The submit button doesn't respond to clicks",
      "verification_method": "browser",
      "expected": "Button triggers form submission",
      "actual": "No response on click"
    }
  ]
}
```

### Review Findings Structure

```json
{
  "phase": "review",
  "findings": [
    {
      "id": "REV-001",
      "severity": "CRITICAL",
      "title": "SQL Injection vulnerability",
      "description": "User input not sanitized in query",
      "file": "src/db/users.ts",
      "line": 42,
      "recommendation": "Use parameterized queries"
    }
  ]
}
```

---

## Success Criteria

Phase 6 is complete when ONE of these is true:

- [ ] No findings to confirm (QA and Review passed clean)
- [ ] User decisions recorded for all findings
- [ ] Targeted fixes applied (if any confirmed)
- [ ] Workflow completes without additional loops

---

## Important Notes

- **Always use AskUserQuestion** - Never assume user wants to fix everything
- **Single pass only** - No remediation loops in Phase 6
- **Respect user decisions** - Skip means skip, defer means track for later
- **CRITICAL findings highlighted** - Make severity clear in questions
- **Workflow completes** - After Phase 6, workflow is done regardless of outcome
- **Track deferred items** - Save to deferred-findings.json for future reference

---

## Example Flow

### Scenario 1: No Findings

```
1. Read state - no qa_findings_file or review_findings_file
2. Log: "No findings from QA or Review"
3. Output CONFIRM_STATUS=COMPLETE
4. Workflow complete
```

### Scenario 2: User Fixes Some Issues

```
1. Read state - 2 QA findings, 3 Review findings
2. Present each finding via AskUserQuestion
3. User decisions: 2 fix, 2 skip, 1 defer
4. Generate targeted-fix-prd.json with 2 stories
5. Run single implementation pass
6. Commit fixes
7. Output CONFIRM_STATUS=FIXES_APPLIED
8. Workflow complete
```

### Scenario 3: User Skips All

```
1. Read state - 1 QA finding, 1 Review finding
2. Present findings via AskUserQuestion
3. User skips both (acceptable as-is)
4. No targeted-fix-prd.json generated
5. Output CONFIRM_STATUS=ALL_SKIPPED
6. Workflow complete
```

### Scenario 4: Mixed Decisions with Deferred

```
1. Read state - 5 findings total
2. Present findings via AskUserQuestion
3. User: 1 fix, 2 skip, 2 defer
4. Generate targeted-fix-prd.json with 1 story
5. Generate deferred-findings.json with 2 items
6. Run single implementation pass for the 1 fix
7. Commit fix
8. Output CONFIRM_STATUS=FIXES_APPLIED with DEFERRED_FILE
9. Workflow complete
```
