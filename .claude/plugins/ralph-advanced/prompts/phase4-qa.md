# Phase 5: QA Assessment

You are executing Phase 5 of the Ralph Advanced workflow. Your job is to assess QA-ability of the feature, run verification, and determine if the feature is complete.

---

## Your Task

1. Read the PRD and understand what was implemented
2. Assess QA-ability: Is this feature verifiable?
3. If QAable: Run verification (browser for UI, other methods for non-UI)
4. If findings: Generate remediation PRD and loop back to Phase 2
5. If passes: Mark feature COMPLETE
6. Output machine-parseable result for orchestrator

---

## Instructions

### Step 1: Read PRD and Understand Feature

Read the PRD from `state/prd.json` to understand:
- What was the feature/change?
- What are the acceptance criteria?
- What files were likely changed?

```bash
cat state/prd.json
```

### Step 2: Assess QA-ability

Determine if this feature can be QA'd and what methods to use:

**UI-Based Features** (use dev-browser verification):
- New pages, components, buttons, forms
- Visual/styling changes
- User interaction changes
- Frontend state/data display

**Non-UI Features** (use other verification methods):
- API changes: Test endpoints directly with curl/http client
- Backend logic: Run specific test files, check logs
- Infrastructure: Verify configuration, run smoke tests
- CLI tools: Run the tool with test inputs

**Not QAable** (skip verification):
- Documentation changes only
- Code comments or internal refactoring
- Type-only changes with no runtime impact
- Test-only changes (tests are the verification)

Make your assessment:

```
QA Assessment for: {feature name}
- Feature type: {UI | API | Backend | Infrastructure | Documentation | Other}
- Is QAable: {YES | NO}
- Verification method: {Browser | API Test | Unit Test | Manual | N/A}
- Reason: {why this verification method}
```

### Step 3: Run Verification

#### For UI Features (Browser Verification)

First, check if the dev-browser skill is available:

```bash
# Check standard Claude Code skill paths
# Also supports custom path via RALPH_DEV_BROWSER_PATH environment variable
DEV_BROWSER_PATHS=(
  "${RALPH_DEV_BROWSER_PATH:-}"
  ".claude/skills/dev-browser"
  "$HOME/.claude/skills/dev-browser"
  ".claude/plugins/dev-browser"
  "$HOME/.claude/plugins/dev-browser"
)

DEV_BROWSER_FOUND=false
DEV_BROWSER_PATH=""
for path in "${DEV_BROWSER_PATHS[@]}"; do
  if [[ -n "$path" ]] && [[ -d "$path" ]]; then
    echo "dev-browser: AVAILABLE at $path"
    DEV_BROWSER_FOUND=true
    DEV_BROWSER_PATH="$path"
    break
  fi
done

if [[ "$DEV_BROWSER_FOUND" != "true" ]]; then
  echo "dev-browser: NOT_AVAILABLE"
  echo "⚠️ dev-browser skill not found. Browser verification will be skipped."
  echo "   Install dev-browser or set RALPH_DEV_BROWSER_PATH to enable UI verification."
fi
```

**If dev-browser is NOT available:**
- Log warning: `⚠️ dev-browser skill not found. Skipping browser verification.`
- Proceed with non-browser verification methods (API testing, test execution)
- If feature is purely UI with no other verification method, mark as SKIPPED

**If dev-browser is available:**

1. **Option A: Using the Skill tool (Recommended)**

If the `dev-browser` skill is registered in your Claude Code environment, invoke it via the Skill tool:

```
Use the Skill tool with skill: "dev-browser" to:
1. Navigate to the feature page at http://localhost:3000/path-to-feature
2. Verify the acceptance criteria are met
3. Take a screenshot for evidence
```

2. **Option B: Start the server and use programmatic control**

If using the skill's server directly (when available at the discovered path):

```bash
# Start the dev-browser server if not running
if [[ -f "$DEV_BROWSER_PATH/server.sh" ]]; then
  "$DEV_BROWSER_PATH/server.sh" &
fi
```

Then execute browser verification scripts:
```bash
cd "$DEV_BROWSER_PATH" && npx tsx <<'EOF'
import { connect, waitForPageLoad } from "@/client.js";

const client = await connect();
const page = await client.page("qa-verification");
await page.setViewportSize({ width: 1280, height: 800 });

// Navigate to feature
await page.goto("http://localhost:3000/path-to-feature");
await waitForPageLoad(page);

// Verify acceptance criteria
const element = await page.$(".expected-element");
console.log({ elementFound: !!element });

// Take evidence screenshot
await page.screenshot({ path: "tmp/qa-evidence.png" });

await client.disconnect();
EOF
```

3. **Option C: Manual browser verification**

If automated browser verification is not available, provide instructions for manual verification:

```
Manual Verification Required:
1. Open browser to http://localhost:3000/path-to-feature
2. Verify: {list acceptance criteria}
3. Take screenshot and save to tmp/qa-evidence.png
```

4. Record results for each acceptance criterion

#### For API Features (Endpoint Testing)

Test API endpoints directly:

```bash
# Example: Test GET endpoint
curl -s http://localhost:8000/api/v1/endpoint | jq .

# Example: Test POST endpoint
curl -s -X POST http://localhost:8000/api/v1/endpoint \
  -H "Content-Type: application/json" \
  -d '{"key": "value"}' | jq .
```

Verify:
- Correct response status codes
- Expected response structure
- Data integrity

#### For Backend Features (Test Execution)

Run relevant tests:

```bash
# Run specific test file
uv run pytest tests/test_specific.py -v

# Run tests matching pattern
uv run pytest -k "feature_name" -v
```

Verify:
- Tests pass
- Coverage for new code
- No regressions

#### For Non-QAable Features

If feature is not QAable:

```
Feature is not QAable (reason: documentation only).
Marking as verified without active testing.
```

Proceed to Step 5 with QA_STATUS=SKIPPED.

### Step 4: Evaluate Results

After verification, assess the results:

**If ALL verifications PASS:**
- All acceptance criteria met
- No issues found
- Feature works as expected
→ Proceed to mark COMPLETE

**If ANY verification FAILS:**
- One or more acceptance criteria not met
- Unexpected behavior observed
- Errors or bugs found

Check if max QA cycles reached:
- Read from `RALPH_QA_CYCLE` env var or `state/orchestration.json`
- Default max is 3 cycles

**If issues found AND max cycles NOT reached:**
→ Generate remediation PRD (Step 4a)

**If issues found AND max cycles reached:**
→ Log warning and proceed with known issues

### Step 4a: Generate Remediation PRD (if issues found)

When QA fails, convert findings to user stories:

1. Document each failing acceptance criterion:

```json
{
  "id": "QA-001",
  "title": "Fix: {what's broken}",
  "description": "As a user, I need {fix} so that {expected behavior works}.",
  "acceptanceCriteria": [
    "Fix: {specific issue}",
    "Verify: {acceptance criterion that failed}",
    "No regressions introduced"
  ],
  "priority": 1,
  "passes": false,
  "notes": "QA Finding: {detailed description of the issue}"
}
```

2. Save to `state/qa-remediation-prd.json`:

```json
{
  "project": "QA Remediation",
  "branchName": "{current-branch}",
  "description": "Fix issues found during QA verification cycle N",
  "userStories": [
    // Generated fix stories
  ]
}
```

3. Copy to `state/prd.json` for Phase 2 to process

### Step 5: Output Result Block

Always output one of these machine-parseable blocks.

**Important: The orchestrator parses these specific patterns:**
- `QA_STATUS=FAILED` or `QA_REMEDIATION_NEEDED=true` → Triggers remediation loop to Phase 2
- Other QA_STATUS values (COMPLETE, SKIPPED, MAX_CYCLES_REACHED) → Phase complete

#### Feature Complete (QA Passed)

```
---PHASE5_RESULT_START---
QA_STATUS=COMPLETE
FEATURE_TYPE={UI|API|Backend|Infrastructure|Other}
VERIFICATION_METHOD={Browser|API|Test|Manual|None}
CHECKS_PASSED={n}
CHECKS_FAILED=0
SCREENSHOTS={path or N/A}
QA_REMEDIATION_NEEDED=false
READY_FOR_PR=true
---PHASE5_RESULT_END---
```

#### Needs Remediation (QA Failed)

```
---PHASE5_RESULT_START---
QA_STATUS=FAILED
FEATURE_TYPE={type}
VERIFICATION_METHOD={method}
CHECKS_PASSED={n}
CHECKS_FAILED={m}
ISSUES_FOUND={description}
QA_REMEDIATION_NEEDED=true
REMEDIATION_PRD=state/qa-remediation-prd.json
---PHASE5_RESULT_END---
```

#### Feature Skipped (Not QAable)

```
---PHASE5_RESULT_START---
QA_STATUS=SKIPPED
FEATURE_TYPE={type}
VERIFICATION_METHOD=None
REASON={why not QAable}
QA_REMEDIATION_NEEDED=false
READY_FOR_PR=true
---PHASE5_RESULT_END---
```

#### Max Cycles Reached (Proceed with Warning)

```
---PHASE5_RESULT_START---
QA_STATUS=MAX_CYCLES_REACHED
FEATURE_TYPE={type}
VERIFICATION_METHOD={method}
CHECKS_PASSED={n}
CHECKS_FAILED={m}
ISSUES_FOUND={description}
QA_REMEDIATION_NEEDED=false
WARNING=Max QA cycles reached. Proceeding with known issues.
READY_FOR_PR=true
---PHASE5_RESULT_END---
```

---

## QA Cycle Tracking

The orchestrator tracks QA cycles:
- Initial QA is cycle 1
- After each remediation loop, cycle increments
- Default max is 3 cycles (fewer than code review)

**Check cycle count:**
- If `RALPH_QA_CYCLE` env var exists, use it
- Otherwise, read from `state/orchestration.json` field `qa_cycle`

**When max cycles reached:**
- Log warning about unresolved issues
- Output MAX_CYCLES_REACHED result
- Allow workflow to complete (feature can still be PR'd with known issues)

---

## Verification Checklist Template

Use this template for UI verification:

```markdown
## QA Verification Checklist

Feature: {feature name}
Type: {UI|API|Backend|etc.}
Date: {date}

### Acceptance Criteria

| # | Criterion | Status | Evidence |
|---|-----------|--------|----------|
| 1 | {criterion 1} | PASS/FAIL | {screenshot or output} |
| 2 | {criterion 2} | PASS/FAIL | {screenshot or output} |
| 3 | {criterion 3} | PASS/FAIL | {screenshot or output} |

### Summary

- Total Checks: {n}
- Passed: {p}
- Failed: {f}
- Overall: {PASS/FAIL}

### Issues Found (if any)

1. {issue description}
   - Expected: {what should happen}
   - Actual: {what actually happened}
   - Screenshot: {path}
```

---

## Success Criteria

Phase 5 is complete when ONE of these is true:

- [ ] All acceptance criteria verified and passing → COMPLETE
- [ ] Feature not QAable (docs/tests only) → SKIPPED, proceed as complete
- [ ] QA findings converted to remediation PRD → Loop to Phase 2
- [ ] Max QA cycles reached → COMPLETE with warning

---

## Important Notes

- **Always start with assessment** - Don't assume every feature needs browser testing
- **Use appropriate verification method** - Browser for UI, curl for API, pytest for backend
- **Take screenshots** - Visual evidence for UI verifications
- **Document findings clearly** - Specific issue, expected vs actual behavior
- **Remediation stories are focused** - One fix per issue
- **Max cycles prevent infinite loops** - Eventually proceed with known issues
- **Non-QAable is acceptable** - Not every feature needs active QA

---

## Example Flow

### Scenario 1: UI Feature Passes QA

```
1. Read PRD: "Add logout button to header"
2. Assess: UI feature, use browser verification
3. Start dev-browser server
4. Navigate to page, verify button exists
5. Click button, verify logout behavior
6. Take screenshot evidence
7. All checks pass
8. Output QA_STATUS=COMPLETE
9. Feature ready for PR
```

### Scenario 2: API Feature Fails QA

```
1. Read PRD: "Add user profile endpoint"
2. Assess: API feature, use curl testing
3. Test GET /api/v1/users/{id}
4. Expected: 200 with user data
5. Actual: 500 Internal Server Error
6. Generate remediation PRD with fix story
7. Output QA_STATUS=FAILED with remediation path
8. Orchestrator loops to Phase 2
```

### Scenario 3: Non-QAable Feature

```
1. Read PRD: "Update README with new API docs"
2. Assess: Documentation only, not QAable
3. No active verification needed
4. Output QA_STATUS=SKIPPED, REASON=documentation only
5. Feature ready for PR
```

### Scenario 4: Max Cycles Reached

```
1. Read PRD: Complex UI feature
2. QA cycle 3 (max reached)
3. Still has minor issue with edge case
4. Log warning about known issue
5. Output QA_STATUS=MAX_CYCLES_REACHED
6. Feature proceeds to PR with documented issue
```
