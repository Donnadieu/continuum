---
allowed-tools: Bash, Read, Task, Write, Skill
---

# Safety Gate

Automated safety pipeline that runs all checks before merge.

## Usage

```
/safety-gate [--fix]
```

Options:

- `--fix` - Auto-fix linting issues and run /code-review-fix for blocking review issues

## Pipeline Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    SAFETY GATE PIPELINE                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  1. NEW CODE CHECK ─────► Detect new files, verify tests    │
│         │                                                    │
│         ▼                                                    │
│  2. TESTS          ─────► pytest + coverage (80% threshold) │
│         │                                                    │
│         ▼                                                    │
│  3. LINTING        ─────► ruff + mypy                       │
│         │                                                    │
│         ▼                                                    │
│  4. SECURITY       ─────► pip-audit + secrets + bandit      │
│         │                                                    │
│         ▼                                                    │
│  5. CODE REVIEW    ─────► Fresh AI review (blocking issues) │
│         │                                                    │
│         ▼                                                    │
│  ✅ SAFE TO MERGE  or  ❌ BLOCKED                            │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Instructions

### 0. Setup

Create output directories and initialize results:

```bash
#!/bin/bash
set -e

mkdir -p tmp/safety-gate tmp/code-reviews

echo "🔒 SAFETY GATE PIPELINE"
echo "======================="
echo ""
echo "Starting safety checks at $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
echo ""

# Initialize results file
cat > tmp/safety-gate/results.json << 'EOF'
{
  "new_code": {"status": "pending", "details": ""},
  "tests": {"status": "pending", "details": ""},
  "linting": {"status": "pending", "details": ""},
  "security": {"status": "pending", "details": ""},
  "review": {"status": "pending", "details": ""}
}
EOF

# Check for --fix flag
FIX_MODE=false
if [[ "$ARGUMENTS" == *"--fix"* ]]; then
  FIX_MODE=true
  echo "🔧 Fix mode enabled"
  echo ""
fi
```

### 1. New Code Coverage Check

Verify that new source files have corresponding test files:

```bash
#!/bin/bash

echo "🆕 Step 1/5: New Code Coverage Check"
echo "====================================="
echo ""

# Get the base branch to compare against
BASE_BRANCH="main"
current_branch=$(git branch --show-current)

if [ "$current_branch" = "main" ] || [ "$current_branch" = "master" ]; then
  echo "⏭️  Skipping new code check on main branch"
  sed -i '' 's/"new_code": {"status": "pending"/"new_code": {"status": "skipped"/g' tmp/safety-gate/results.json 2>/dev/null || \
  sed -i 's/"new_code": {"status": "pending"/"new_code": {"status": "skipped"/g' tmp/safety-gate/results.json
else
  # Find new/modified source files (excluding tests)
  echo "Analyzing changes against $BASE_BRANCH..."

  # Backend: new Python files (excluding __init__.py and tests)
  NEW_BACKEND_FILES=$(git diff --name-only --diff-filter=A $BASE_BRANCH...HEAD -- 'backend/**/*.py' 2>/dev/null | \
    grep -v '__init__.py' | \
    grep -v 'test_' | \
    grep -v '_test.py' | \
    grep -v '/tests/' || echo "")

  # Frontend: new TSX/TS files (excluding tests)
  NEW_FRONTEND_FILES=$(git diff --name-only --diff-filter=A $BASE_BRANCH...HEAD -- 'frontend/src/**/*.ts' 'frontend/src/**/*.tsx' 2>/dev/null | \
    grep -v '.test.' | \
    grep -v '.spec.' | \
    grep -v '__tests__' || echo "")

  # Count new source files
  BACKEND_COUNT=$(echo "$NEW_BACKEND_FILES" | grep -c '\.py$' || echo "0")
  FRONTEND_COUNT=$(echo "$NEW_FRONTEND_FILES" | grep -c '\.\(ts\|tsx\)$' || echo "0")

  # Find new test files
  NEW_BACKEND_TESTS=$(git diff --name-only --diff-filter=A $BASE_BRANCH...HEAD -- 'tests/**/*.py' 'backend/**/test_*.py' 2>/dev/null | \
    grep -v '__init__.py' || echo "")
  NEW_FRONTEND_TESTS=$(git diff --name-only --diff-filter=A $BASE_BRANCH...HEAD -- 'frontend/**/*.test.*' 'frontend/**/*.spec.*' 2>/dev/null || echo "")

  BACKEND_TEST_COUNT=$(echo "$NEW_BACKEND_TESTS" | grep -c '\.py$' || echo "0")
  FRONTEND_TEST_COUNT=$(echo "$NEW_FRONTEND_TESTS" | grep -c '\.\(ts\|tsx\)$' || echo "0")

  echo "New backend source files: $BACKEND_COUNT"
  echo "New backend test files:   $BACKEND_TEST_COUNT"
  echo "New frontend source files: $FRONTEND_COUNT"
  echo "New frontend test files:   $FRONTEND_TEST_COUNT"
  echo ""

  # Check for models without tests (critical)
  NEW_MODELS=$(echo "$NEW_BACKEND_FILES" | grep 'models/' | grep -v '__init__' || echo "")
  MODEL_COUNT=$(echo "$NEW_MODELS" | grep -c '\.py$' || echo "0")

  if [ "$MODEL_COUNT" -gt 0 ]; then
    echo "⚠️  New database models detected:"
    echo "$NEW_MODELS" | sed 's/^/   /'
    echo ""

    # Check if there are corresponding model tests
    MODEL_TESTS=$(echo "$NEW_BACKEND_TESTS" | grep -E 'test_.*model|test_db' || echo "")
    MODEL_TEST_COUNT=$(echo "$MODEL_TESTS" | grep -c '\.py$' || echo "0")

    if [ "$MODEL_TEST_COUNT" -eq 0 ]; then
      echo "❌ New models have no corresponding tests!"
      echo ""
      echo "BLOCKED: Add tests for new database models."
      echo "Expected: tests/test_db/test_<model_name>.py"
      sed -i '' 's/"new_code": {"status": "pending"/"new_code": {"status": "failed"/g' tmp/safety-gate/results.json 2>/dev/null || \
      sed -i 's/"new_code": {"status": "pending"/"new_code": {"status": "failed"/g' tmp/safety-gate/results.json
      exit 1
    fi
  fi

  # Check test-to-source ratio (warn if too low)
  TOTAL_SOURCE=$((BACKEND_COUNT + FRONTEND_COUNT))
  TOTAL_TESTS=$((BACKEND_TEST_COUNT + FRONTEND_TEST_COUNT))

  if [ "$TOTAL_SOURCE" -gt 0 ]; then
    if [ "$TOTAL_TESTS" -eq 0 ]; then
      echo "❌ Added $TOTAL_SOURCE source files but 0 test files!"
      echo ""
      echo "New source files without tests:"
      echo "$NEW_BACKEND_FILES" | sed 's/^/   /'
      echo "$NEW_FRONTEND_FILES" | sed 's/^/   /'
      echo ""
      echo "BLOCKED: New code must have corresponding tests."
      sed -i '' 's/"new_code": {"status": "pending"/"new_code": {"status": "failed"/g' tmp/safety-gate/results.json 2>/dev/null || \
      sed -i 's/"new_code": {"status": "pending"/"new_code": {"status": "failed"/g' tmp/safety-gate/results.json
      exit 1
    fi
  fi

  echo "✅ New code coverage check passed"
  sed -i '' 's/"new_code": {"status": "pending"/"new_code": {"status": "passed"/g' tmp/safety-gate/results.json 2>/dev/null || \
  sed -i 's/"new_code": {"status": "pending"/"new_code": {"status": "passed"/g' tmp/safety-gate/results.json
fi
```

### 2. Run Tests

Execute test suite with coverage:

```bash
#!/bin/bash

echo ""
echo "📊 Step 2/5: Running Tests"
echo "=========================="
echo ""

THRESHOLD=80

# Run pytest with coverage (backend + tests)
uv run pytest \
  --cov=backend \
  --cov-report=term-missing \
  --cov-fail-under=$THRESHOLD \
  -v \
  2>&1 | tee tmp/safety-gate/test-output.txt

TEST_EXIT_CODE=${PIPESTATUS[0]}

# Also run frontend tests if they exist
if [ -f "frontend/package.json" ]; then
  echo ""
  echo "Running frontend tests..."
  cd frontend && npm run test:run 2>&1 | tee ../tmp/safety-gate/frontend-test-output.txt
  FRONTEND_EXIT_CODE=${PIPESTATUS[0]}
  cd ..

  if [ $FRONTEND_EXIT_CODE -ne 0 ]; then
    TEST_EXIT_CODE=1
  fi
fi

if [ $TEST_EXIT_CODE -eq 0 ]; then
  echo ""
  echo "✅ Tests passed with coverage >= ${THRESHOLD}%"
  sed -i '' 's/"tests": {"status": "pending"/"tests": {"status": "passed"/g' tmp/safety-gate/results.json 2>/dev/null || \
  sed -i 's/"tests": {"status": "pending"/"tests": {"status": "passed"/g' tmp/safety-gate/results.json
else
  echo ""
  echo "❌ Tests failed or coverage below ${THRESHOLD}%"
  sed -i '' 's/"tests": {"status": "pending"/"tests": {"status": "failed"/g' tmp/safety-gate/results.json 2>/dev/null || \
  sed -i 's/"tests": {"status": "pending"/"tests": {"status": "failed"/g' tmp/safety-gate/results.json
  echo ""
  echo "BLOCKED: Fix test failures before continuing."
  exit 1
fi
```

### 3. Run Linting

Execute ruff and mypy:

```bash
#!/bin/bash

echo ""
echo "🔍 Step 3/5: Running Linting"
echo "============================"
echo ""

LINT_FAILED=0

# Run ruff
echo "Running ruff..."
if ! uv run ruff check backend/ 2>&1 | tee tmp/safety-gate/ruff-output.txt; then
  LINT_FAILED=1

  # If fix mode, try to auto-fix
  if [ "$FIX_MODE" = true ]; then
    echo ""
    echo "🔧 Attempting auto-fix with ruff..."
    uv run ruff check backend/ --fix

    # Re-check
    if uv run ruff check backend/ 2>&1 | tee tmp/safety-gate/ruff-output.txt; then
      echo "✅ Ruff issues auto-fixed"
      LINT_FAILED=0
    fi
  fi
fi

# Run mypy
echo ""
echo "Running mypy..."
if ! uv run mypy backend/ 2>&1 | tee tmp/safety-gate/mypy-output.txt; then
  echo "⚠️  mypy found type errors"
  # mypy errors are warnings, not blockers (for now)
fi

if [ $LINT_FAILED -eq 0 ]; then
  echo ""
  echo "✅ Linting passed"
  sed -i 's/"linting": {"status": "pending"/"linting": {"status": "passed"/g' tmp/safety-gate/results.json
else
  echo ""
  echo "❌ Linting failed"
  sed -i 's/"linting": {"status": "pending"/"linting": {"status": "failed"/g' tmp/safety-gate/results.json
  echo ""
  echo "BLOCKED: Fix linting errors before continuing."
  echo "Run: uv run ruff check backend/ --fix"
  exit 1
fi
```

### 4. Run Security Scan

Execute security checks:

```bash
#!/bin/bash

echo ""
echo "🛡️  Step 4/5: Running Security Scan"
echo "===================================="
echo ""

SECURITY_FAILED=0

# Dependency scan
echo "Scanning dependencies..."
if uv run pip-audit --progress-spinner=off 2>&1 | tee tmp/safety-gate/dep-scan.txt; then
  echo "✅ No dependency vulnerabilities"
else
  echo "❌ Dependency vulnerabilities found"
  SECURITY_FAILED=1
fi

# Secret detection
echo ""
echo "Scanning for secrets..."
SECRET_PATTERNS=(
  "api[_-]?key.*['\"][a-zA-Z0-9_\-]{20,}['\"]"
  "secret[_-]?key.*['\"][a-zA-Z0-9_\-]{20,}['\"]"
  "password.*['\"][^'\"]{8,}['\"]"
  "AKIA[0-9A-Z]{16}"
  "-----BEGIN.*PRIVATE KEY-----"
)

SECRETS_FOUND=0
for pattern in "${SECRET_PATTERNS[@]}"; do
  if grep -rniE "$pattern" backend/ --include="*.py" --exclude="*.test.*" 2>/dev/null; then
    SECRETS_FOUND=1
  fi
done

if [ $SECRETS_FOUND -eq 0 ]; then
  echo "✅ No hardcoded secrets"
else
  echo "❌ Hardcoded secrets detected"
  SECURITY_FAILED=1
fi

# SAST with bandit
echo ""
echo "Running SAST scan..."
HIGH_ISSUES=$(uv run bandit -r backend/ -ll -f txt 2>&1 | grep -c "Severity: High" || echo "0")

if [ "$HIGH_ISSUES" -eq 0 ]; then
  echo "✅ No high-severity security issues"
else
  echo "❌ High-severity security issues found: $HIGH_ISSUES"
  SECURITY_FAILED=1
fi

if [ $SECURITY_FAILED -eq 0 ]; then
  echo ""
  echo "✅ Security scan passed"
  sed -i 's/"security": {"status": "pending"/"security": {"status": "passed"/g' tmp/safety-gate/results.json
else
  echo ""
  echo "❌ Security scan failed"
  sed -i 's/"security": {"status": "pending"/"security": {"status": "failed"/g' tmp/safety-gate/results.json
  echo ""
  echo "BLOCKED: Address security issues before continuing."
  exit 1
fi
```

### 5. Run Code Review

Execute a **fresh** AI code review and check for blocking issues.

**Important**: This step always generates a new review to catch issues that parallel agents may have introduced.

```bash
#!/bin/bash

echo ""
echo "📝 Step 5/5: Running Code Review"
echo "================================="
echo ""

# Get current branch
current_branch=$(git branch --show-current)
if [ "$current_branch" = "main" ] || [ "$current_branch" = "master" ]; then
  echo "⏭️  Skipping code review on main branch"
  sed -i '' 's/"review": {"status": "pending"/"review": {"status": "skipped"/g' tmp/safety-gate/results.json 2>/dev/null || \
  sed -i 's/"review": {"status": "pending"/"review": {"status": "skipped"/g' tmp/safety-gate/results.json
else
  echo "Generating fresh AI code review..."
  echo "(This ensures we catch any issues from parallel agent work)"
  echo ""
  # Note: This will be executed via the Skill tool below
fi
```

If not on main branch, **always generate a fresh review** (do not rely on existing files):

```yaml
Skill:
  skill: "code-review-oneshot"
```

After code review completes, check for blocking issues:

```bash
#!/bin/bash

# Find the most recent review file (just generated)
current_branch=$(git branch --show-current)
safe_branch=$(echo "$current_branch" | tr '/' '-')
review_file=$(ls -t tmp/code-reviews/${safe_branch}*.md tmp/code-reviews/*-review*.md 2>/dev/null | head -1)

if [ -z "$review_file" ]; then
  echo "⚠️  No code review file found - this should not happen"
  echo "The code-review-oneshot skill should have generated one."
  sed -i '' 's/"review": {"status": "pending"/"review": {"status": "failed"/g' tmp/safety-gate/results.json 2>/dev/null || \
  sed -i 's/"review": {"status": "pending"/"review": {"status": "failed"/g' tmp/safety-gate/results.json
  exit 1
else
  echo "Review file: $review_file"
  echo ""

  # Count blocking issues - look for the blocking section header and count ### headers within it
  # Handle both "## 🚫 Blocking Issues" and "## Blocking Issues" formats
  BLOCKING_COUNT=$(grep -c "^### [0-9]\+\." "$review_file" 2>/dev/null || echo "0")

  # Also check for blocking issues in alternative format
  if [ "$BLOCKING_COUNT" -eq 0 ]; then
    BLOCKING_COUNT=$(sed -n '/Blocking Issues/,/^## /p' "$review_file" 2>/dev/null | grep -c "^### " || echo "0")
  fi

  if [ "$BLOCKING_COUNT" -gt 0 ]; then
    echo "❌ Found $BLOCKING_COUNT blocking issue(s) in code review"
    echo ""
    echo "Blocking issues found:"
    sed -n '/Blocking Issues/,/^## [^B]/p' "$review_file" | grep "^### " | head -10
    echo ""

    if [ "$FIX_MODE" = true ]; then
      echo "🔧 Attempting to fix blocking issues..."
      # Invoke code-review-fix skill (see below)
    else
      echo "Run with --fix to attempt automatic fixes:"
      echo "  /safety-gate --fix"
      echo ""
      sed -i '' 's/"review": {"status": "pending"/"review": {"status": "failed"/g' tmp/safety-gate/results.json 2>/dev/null || \
      sed -i 's/"review": {"status": "pending"/"review": {"status": "failed"/g' tmp/safety-gate/results.json
      exit 1
    fi
  else
    echo "✅ No blocking issues found in code review"
    sed -i '' 's/"review": {"status": "pending"/"review": {"status": "passed"/g' tmp/safety-gate/results.json 2>/dev/null || \
    sed -i 's/"review": {"status": "pending"/"review": {"status": "passed"/g' tmp/safety-gate/results.json
  fi
fi
```

If fix mode is enabled and blocking issues exist, invoke the fix command:

```yaml
Skill:
  skill: "code-review-fix"
```

After fixes are applied, **re-run the code review** to verify all issues are resolved:

```bash
#!/bin/bash

if [ "$FIX_MODE" = true ]; then
  echo ""
  echo "🔄 Re-running code review after fixes..."
  # The code-review-fix skill should have addressed the issues
  # Re-check the review file for any remaining blocking issues

  review_file=$(ls -t tmp/code-reviews/*.md 2>/dev/null | head -1)
  REMAINING=$(sed -n '/Blocking Issues/,/^## [^B]/p' "$review_file" 2>/dev/null | grep -c "^### " || echo "0")

  if [ "$REMAINING" -gt 0 ]; then
    echo "❌ $REMAINING blocking issue(s) remain after auto-fix"
    echo "Manual intervention required."
    sed -i '' 's/"review": {"status": "pending"/"review": {"status": "failed"/g' tmp/safety-gate/results.json 2>/dev/null || \
    sed -i 's/"review": {"status": "pending"/"review": {"status": "failed"/g' tmp/safety-gate/results.json
    exit 1
  else
    echo "✅ All blocking issues resolved"
    sed -i '' 's/"review": {"status": "pending"/"review": {"status": "passed"/g' tmp/safety-gate/results.json 2>/dev/null || \
    sed -i 's/"review": {"status": "pending"/"review": {"status": "passed"/g' tmp/safety-gate/results.json
  fi
fi
```

### 6. Generate Final Report

```bash
#!/bin/bash

echo ""
echo "🔒 SAFETY GATE REPORT"
echo "====================="
echo ""

# Read results
NEW_CODE_STATUS=$(grep -o '"new_code": {"status": "[^"]*"' tmp/safety-gate/results.json | grep -o '"[^"]*"$' | tr -d '"')
TESTS_STATUS=$(grep -o '"tests": {"status": "[^"]*"' tmp/safety-gate/results.json | grep -o '"[^"]*"$' | tr -d '"')
LINTING_STATUS=$(grep -o '"linting": {"status": "[^"]*"' tmp/safety-gate/results.json | grep -o '"[^"]*"$' | tr -d '"')
SECURITY_STATUS=$(grep -o '"security": {"status": "[^"]*"' tmp/safety-gate/results.json | grep -o '"[^"]*"$' | tr -d '"')
REVIEW_STATUS=$(grep -o '"review": {"status": "[^"]*"' tmp/safety-gate/results.json | grep -o '"[^"]*"$' | tr -d '"')

# Format status icons
format_status() {
  case $1 in
    passed) echo "✅" ;;
    failed) echo "❌" ;;
    skipped) echo "⏭️ " ;;
    *) echo "⏳" ;;
  esac
}

echo "🆕 New Code:  $(format_status $NEW_CODE_STATUS) $NEW_CODE_STATUS"
echo "📊 Tests:     $(format_status $TESTS_STATUS) $TESTS_STATUS"
echo "🔍 Linting:   $(format_status $LINTING_STATUS) $LINTING_STATUS"
echo "🛡️  Security:  $(format_status $SECURITY_STATUS) $SECURITY_STATUS"
echo "📝 Review:    $(format_status $REVIEW_STATUS) $REVIEW_STATUS"
echo ""

# Determine overall result
ALL_PASSED=true
for status in "$NEW_CODE_STATUS" "$TESTS_STATUS" "$LINTING_STATUS" "$SECURITY_STATUS" "$REVIEW_STATUS"; do
  if [ "$status" = "failed" ]; then
    ALL_PASSED=false
    break
  fi
done

if [ "$ALL_PASSED" = true ]; then
  echo "━━━━━━━━━━━━━━━━━━━━"
  echo "✅ SAFE TO MERGE"
  echo "━━━━━━━━━━━━━━━━━━━━"
  echo ""
  echo "All safety checks passed. Ready for merge."
  exit 0
else
  echo "━━━━━━━━━━━━━━━━━━━━"
  echo "❌ BLOCKED"
  echo "━━━━━━━━━━━━━━━━━━━━"
  echo ""
  echo "Fix the failing checks before merging."
  echo ""
  echo "Detailed reports available in:"
  echo "  - tmp/safety-gate/test-output.txt"
  echo "  - tmp/safety-gate/ruff-output.txt"
  echo "  - tmp/safety-gate/dep-scan.txt"
  exit 1
fi
```

## Output Format

```
🔒 SAFETY GATE REPORT
=====================

🆕 New Code:  ✅ passed
📊 Tests:     ✅ passed
🔍 Linting:   ✅ passed
🛡️  Security:  ✅ passed
📝 Review:    ✅ passed

━━━━━━━━━━━━━━━━━━━━
✅ SAFE TO MERGE
━━━━━━━━━━━━━━━━━━━━

All safety checks passed. Ready for merge.
```

## Exit Codes

- `0` - All checks pass, safe to merge
- `1` - One or more checks failed, merge blocked

## Integration with Epic Merge

The `/pm:epic-merge` command should run safety gate before merging:

```bash
# From epic-merge
/safety-gate
if [ $? -ne 0 ]; then
  echo "❌ Safety gate failed - merge blocked"
  exit 1
fi
# Proceed with merge
```

## Fix Mode

With `--fix` flag:

1. Linting issues auto-fixed with `ruff --fix`
2. Blocking code review issues addressed with `/code-review-fix`
3. Re-runs checks after fixes

```bash
/safety-gate --fix
```

## Tips

- Run before creating PR: ensures clean code review
- Run in CI: add to GitHub Actions for automated enforcement
- Run before merge: final safety check
- Use `--fix` for quick remediation of common issues

## Key Improvements (v2)

This version of the safety gate addresses gaps in the original pipeline:

1. **New Code Coverage Check** - Detects new source files and verifies they have corresponding tests. Blocks merge if new models/components lack tests.

2. **Fresh Code Review** - Always generates a new AI review instead of relying on potentially stale review files. Critical for catching issues from parallel agent work.

3. **Frontend Test Support** - Runs both backend (pytest) and frontend (vitest) tests.

4. **Model Test Enforcement** - Specifically checks that new database models have corresponding test files.

5. **Re-verification After Fixes** - When using `--fix`, re-runs the code review to confirm all blocking issues are resolved.

6. **Cross-platform sed** - Uses `sed -i ''` with fallback for both macOS and Linux compatibility.
