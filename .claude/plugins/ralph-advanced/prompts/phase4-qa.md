# Phase 4: QA Assessment

You are executing Phase 4 of the Ralph Advanced workflow. Your job is to assess QA-ability of the feature, run verification, and save findings for Phase 6 to process.

---

## State Directory Context

All state files should be written to the Ralph state directory:
- Default path: `.claude/plugins/ralph-advanced/state/`
- Can be overridden via `RALPH_STATE_DIR` environment variable
- Use `${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}` pattern in scripts

**State files created by this phase:**
- `${RALPH_STATE_DIR}/qa-findings.json` - QA findings for Phase 6

---

## Environment Detection (Headless Mode)

Before running browser verification, detect if we're in a headless environment:

```bash
# Allow manual override via RALPH_HEADLESS environment variable
if [[ -n "${RALPH_HEADLESS:-}" ]]; then
  HEADLESS_MODE="$RALPH_HEADLESS"
  echo "Headless mode set by RALPH_HEADLESS: $HEADLESS_MODE"
else
  HEADLESS_MODE=false

  # Check for Docker environment (/.dockerenv file)
  if [[ -f "/.dockerenv" ]]; then
    HEADLESS_MODE=true
    echo "Docker environment detected (/.dockerenv exists)"
  fi

  # Check for container runtime via /proc/1/cgroup
  if [[ -f "/proc/1/cgroup" ]] && grep -qE "(docker|lxc|kubepods)" /proc/1/cgroup 2>/dev/null; then
    HEADLESS_MODE=true
    echo "Container environment detected (/proc/1/cgroup contains docker/lxc/kubepods)"
  fi

  # Check for missing DISPLAY on Linux (indicates headless)
  if [[ "$(uname -s)" == "Linux" ]] && [[ -z "${DISPLAY:-}" ]]; then
    HEADLESS_MODE=true
    echo "Headless Linux detected (DISPLAY not set)"
  fi

  # Check for CI environment variable
  if [[ -n "${CI:-}" ]]; then
    HEADLESS_MODE=true
    echo "CI environment detected (CI variable set)"
  fi
fi

echo "HEADLESS_MODE=$HEADLESS_MODE"
export HEADLESS_MODE
```

**When HEADLESS_MODE=true:**
- Browser starts with `--headless` flag
- Screenshots still work but viewport is virtual
- No display server required

**Browser headless flag usage:**

```bash
# When starting browser, check HEADLESS_MODE
if [[ "$HEADLESS_MODE" == "true" ]]; then
  BROWSER_FLAGS="--headless"
else
  BROWSER_FLAGS=""
fi
```

---

## Your Task

1. Read the PRD and understand what was implemented
2. Assess QA-ability: Is this feature verifiable?
3. If QAable: Run verification (browser for UI, other methods for non-UI)
4. Save findings to state for Phase 6 to process
5. Output machine-parseable result for orchestrator

---

## Instructions

### Step 1: Read PRD and Understand Feature

Read the PRD from `.claude/plugins/ralph-advanced/ralph-simple/prd.json` to understand:
- What was the feature/change?
- What are the acceptance criteria?
- What files were likely changed?

```bash
cat .claude/plugins/ralph-advanced/ralph-simple/prd.json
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
# First checks bundled location within ralph-advanced plugin
DEV_BROWSER_PATHS=(
  "${RALPH_DEV_BROWSER_PATH:-}"
  ".claude/plugins/ralph-advanced/skills/dev-browser"
  ".claude/skills/dev-browser"
  "$HOME/.claude/skills/dev-browser"
  "$HOME/.claude/plugins/cache/claude-plugins-official/dev-browser/1.0.0"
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

**ALL tests must pass.** Do not dismiss failures as "pre-existing" or "unrelated to this change." If tests fail, report them as findings. A failing test suite is a QA failure.

Run the full test suite:

```bash
# Run ALL tests - not just feature-specific ones
uv run pytest -v

# If any test fails, this is a FAIL finding
```

Verify:
- **ALL tests pass** - no exceptions
- Coverage for new code
- No regressions
- No "pre-existing" failures accepted

#### For Non-QAable Features

If feature is not QAable:

```
Feature is not QAable (reason: documentation only).
Marking as verified without active testing.
```

Proceed to Step 5 with QA_STATUS=SKIPPED.

### Step 4: Evaluate Results and Save to State

After verification, assess the results and save findings to state for Phase 6:

**Document all findings:**
- Record each acceptance criterion result (PASS/FAIL)
- Note any unexpected behavior observed
- Capture evidence (screenshots, API responses, logs)

**Save findings to state file:**

```bash
# Save QA findings to the Ralph state directory
# Use RALPH_STATE_DIR if set, otherwise use plugin default
STATE_DIR="${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}"
mkdir -p "$STATE_DIR"
cat > "$STATE_DIR/qa-findings.json" << 'EOF'
{
  "phase": "qa",
  "timestamp": "{ISO timestamp}",
  "feature_type": "{UI|API|Backend|Infrastructure|Other}",
  "verification_method": "{Browser|API|Test|Manual|None}",
  "findings": [
    {
      "id": "QA-001",
      "criterion": "{acceptance criterion}",
      "status": "{PASS|FAIL}",
      "expected": "{expected behavior}",
      "actual": "{actual behavior}",
      "severity": "{CRITICAL|HIGH|MEDIUM|LOW}",
      "evidence": "{screenshot path or output}"
    }
  ],
  "summary": {
    "total_checks": {n},
    "passed": {p},
    "failed": {f}
  }
}
EOF
```

Phase 6 will present these findings to the user for confirmation before any fixes are applied.

### Step 4.5: Fix All Findings (Remediation Loop)

Before proceeding to Step 5, attempt to automatically fix all FAIL findings within the remediation limit.

**Read remediation state:**

```bash
# Read current remediation attempt from orchestration state
STATE_DIR="${RALPH_STATE_DIR:-".claude/plugins/ralph-advanced/state"}"
ORCHESTRATION_FILE="$STATE_DIR/orchestration.json"

# Get current attempt (default 0)
qa_remediation_attempt=$(jq -r '.qa_remediation_attempt // 0' "$ORCHESTRATION_FILE" 2>/dev/null || echo "0")

# Get max remediations (default 1)
MAX_QA_REMEDIATIONS="${MAX_QA_REMEDIATIONS:-1}"
if [[ -f "$ORCHESTRATION_FILE" ]]; then
  max_from_state=$(jq -r '.max_qa_remediations // 1' "$ORCHESTRATION_FILE" 2>/dev/null || echo "1")
  MAX_QA_REMEDIATIONS="${max_from_state}"
fi

echo "QA Remediation: attempt $qa_remediation_attempt of $MAX_QA_REMEDIATIONS"
```

**Remediation loop:**

If there are FAIL findings and `qa_remediation_attempt < MAX_QA_REMEDIATIONS`:

1. **Increment attempt counter:**
   ```bash
   qa_remediation_attempt=$((qa_remediation_attempt + 1))
   jq ".qa_remediation_attempt = $qa_remediation_attempt" "$ORCHESTRATION_FILE" > tmp.json && mv tmp.json "$ORCHESTRATION_FILE"
   ```

2. **For each FAIL finding:**
   - Analyze the finding and identify the fix
   - Apply the fix to the codebase
   - Commit the fix:
     ```bash
     export COMMIT_AUTO_MODE=true
     /commit
     ```
   - Commit message pattern: `fix(qa): Address QA-XXX - {description}`
   - Re-verify the fix by running the same check

3. **Update findings status:**
   - If fix verified: mark finding as PASS
   - If fix failed: keep as FAIL

4. **Loop continuation:**
   - If all findings now PASS: proceed to Step 5 with QA_STATUS=COMPLETE
   - If FAIL findings remain AND `qa_remediation_attempt < MAX_QA_REMEDIATIONS`: repeat loop
   - If FAIL findings remain AND `qa_remediation_attempt >= MAX_QA_REMEDIATIONS`: proceed to Step 5 with QA_STATUS=FINDINGS

**Example remediation commit:**

```bash
# After fixing QA-001
git add src/api/endpoint.ts
export COMMIT_AUTO_MODE=true
/commit
# Message: fix(qa): Address QA-001 - Fix 500 error on user profile endpoint
```

### Step 5: Output Result Block

Always output one of these machine-parseable blocks.

**Important: The orchestrator parses these specific patterns:**
- `QA_STATUS=COMPLETE` → All checks passed, proceed to Phase 5
- `QA_STATUS=FINDINGS` → Issues found, saved to state for Phase 6
- `QA_STATUS=SKIPPED` → Feature not QAable, proceed to Phase 5

#### Feature Complete (QA Passed)

```
---PHASE4_RESULT_START---
QA_STATUS=COMPLETE
FEATURE_TYPE={UI|API|Backend|Infrastructure|Other}
VERIFICATION_METHOD={Browser|API|Test|Manual|None}
CHECKS_PASSED={n}
CHECKS_FAILED=0
SCREENSHOTS={path or N/A}
FINDINGS_FILE=N/A
---PHASE4_RESULT_END---
```

#### Issues Found (Saved for Phase 6)

```
---PHASE4_RESULT_START---
QA_STATUS=FINDINGS
FEATURE_TYPE={type}
VERIFICATION_METHOD={method}
CHECKS_PASSED={n}
CHECKS_FAILED={m}
ISSUES_FOUND={description}
FINDINGS_FILE=${RALPH_STATE_DIR}/qa-findings.json
---PHASE4_RESULT_END---
```

#### Feature Skipped (Not QAable)

```
---PHASE4_RESULT_START---
QA_STATUS=SKIPPED
FEATURE_TYPE={type}
VERIFICATION_METHOD=None
REASON={why not QAable}
FINDINGS_FILE=N/A
---PHASE4_RESULT_END---
```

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

Phase 4 is complete when ONE of these is true:

- [ ] All acceptance criteria verified and passing → COMPLETE, proceed to Phase 5
- [ ] Feature not QAable (docs/tests only) → SKIPPED, proceed to Phase 5
- [ ] QA findings documented and saved to state → FINDINGS, proceed to Phase 5

---

## Important Notes

- **ALL tests must pass** - No exceptions. "Pre-existing failures" is not an excuse. Fix them.
- **Always start with assessment** - Don't assume every feature needs browser testing
- **Use appropriate verification method** - Browser for UI, curl for API, pytest for backend
- **Take screenshots** - Visual evidence for UI verifications
- **Document findings clearly** - Specific issue, expected vs actual behavior
- **Save findings to state** - Phase 6 will present findings to user for confirmation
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
9. Proceed to Phase 5 (Review)
```

### Scenario 2: API Feature Has Issues

```
1. Read PRD: "Add user profile endpoint"
2. Assess: API feature, use curl testing
3. Test GET /api/v1/users/{id}
4. Expected: 200 with user data
5. Actual: 500 Internal Server Error
6. Save findings to ${RALPH_STATE_DIR}/qa-findings.json
7. Output QA_STATUS=FINDINGS with findings file path
8. Proceed to Phase 5 (Review)
9. Phase 6 will present findings to user for confirmation
```

### Scenario 3: Non-QAable Feature

```
1. Read PRD: "Update README with new API docs"
2. Assess: Documentation only, not QAable
3. No active verification needed
4. Output QA_STATUS=SKIPPED, REASON=documentation only
5. Proceed to Phase 5 (Review)
```
