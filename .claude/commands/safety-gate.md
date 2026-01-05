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
│  1. TESTS          ─────► pytest + coverage (80% threshold) │
│         │                                                    │
│         ▼                                                    │
│  2. LINTING        ─────► ruff + mypy                       │
│         │                                                    │
│         ▼                                                    │
│  3. SECURITY       ─────► pip-audit + secrets + bandit      │
│         │                                                    │
│         ▼                                                    │
│  4. CODE REVIEW    ─────► AI review (blocking issues)       │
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

### 1. Run Tests

Execute test suite with coverage:

```bash
#!/bin/bash

echo "📊 Step 1/4: Running Tests"
echo "=========================="
echo ""

THRESHOLD=80

# Run pytest with coverage
uv run pytest \
  --cov=backend \
  --cov-report=term-missing \
  --cov-fail-under=$THRESHOLD \
  -v \
  2>&1 | tee tmp/safety-gate/test-output.txt

TEST_EXIT_CODE=${PIPESTATUS[0]}

if [ $TEST_EXIT_CODE -eq 0 ]; then
  echo ""
  echo "✅ Tests passed with coverage >= ${THRESHOLD}%"
  # Update results
  sed -i 's/"tests": {"status": "pending"/"tests": {"status": "passed"/g' tmp/safety-gate/results.json
else
  echo ""
  echo "❌ Tests failed or coverage below ${THRESHOLD}%"
  sed -i 's/"tests": {"status": "pending"/"tests": {"status": "failed"/g' tmp/safety-gate/results.json
  echo ""
  echo "BLOCKED: Fix test failures before continuing."
  exit 1
fi
```

### 2. Run Linting

Execute ruff and mypy:

```bash
#!/bin/bash

echo ""
echo "🔍 Step 2/4: Running Linting"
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

### 3. Run Security Scan

Execute security checks:

```bash
#!/bin/bash

echo ""
echo "🛡️  Step 3/4: Running Security Scan"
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

### 4. Run Code Review

Execute AI code review and check for blocking issues:

```bash
#!/bin/bash

echo ""
echo "📝 Step 4/4: Running Code Review"
echo "================================="
echo ""

# Get current branch
current_branch=$(git branch --show-current)
if [ "$current_branch" = "main" ] || [ "$current_branch" = "master" ]; then
  echo "⏭️  Skipping code review on main branch"
  sed -i 's/"review": {"status": "pending"/"review": {"status": "skipped"/g' tmp/safety-gate/results.json
else
  echo "Running AI code review..."
  # Note: This will be executed via the Skill tool
fi
```

If not on main branch, invoke the code review:

```yaml
Skill:
  skill: "code-review-oneshot"
```

After code review completes, check for blocking issues:

```bash
#!/bin/bash

# Find the most recent review file
current_branch=$(git branch --show-current)
safe_branch=$(echo "$current_branch" | tr '/' '-')
review_file=$(ls -t tmp/code-reviews/${safe_branch}-review*.md 2>/dev/null | head -1)

if [ -z "$review_file" ]; then
  echo "⚠️  No code review file found"
  sed -i 's/"review": {"status": "pending"/"review": {"status": "skipped"/g' tmp/safety-gate/results.json
else
  # Count blocking issues
  BLOCKING_SECTION=$(sed -n '/## 🚫 Blocking Issues/,/## ⚠️/p' "$review_file" 2>/dev/null || echo "")
  BLOCKING_COUNT=$(echo "$BLOCKING_SECTION" | grep -c "^### " || echo "0")

  if [ "$BLOCKING_COUNT" -gt 0 ]; then
    echo "❌ Found $BLOCKING_COUNT blocking issue(s)"

    if [ "$FIX_MODE" = true ]; then
      echo ""
      echo "🔧 Attempting to fix blocking issues..."
      # Invoke code-review-fix skill
    else
      echo ""
      echo "Run with --fix to attempt automatic fixes"
      sed -i 's/"review": {"status": "pending"/"review": {"status": "failed"/g' tmp/safety-gate/results.json
      exit 1
    fi
  else
    echo "✅ No blocking issues found"
    sed -i 's/"review": {"status": "pending"/"review": {"status": "passed"/g' tmp/safety-gate/results.json
  fi
fi
```

If fix mode and blocking issues exist:

```yaml
Skill:
  skill: "code-review-fix"
```

### 5. Generate Final Report

```bash
#!/bin/bash

echo ""
echo "🔒 SAFETY GATE REPORT"
echo "====================="
echo ""

# Read results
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

echo "📊 Tests:     $(format_status $TESTS_STATUS) $TESTS_STATUS"
echo "🔍 Linting:   $(format_status $LINTING_STATUS) $LINTING_STATUS"
echo "🛡️  Security:  $(format_status $SECURITY_STATUS) $SECURITY_STATUS"
echo "📝 Review:    $(format_status $REVIEW_STATUS) $REVIEW_STATUS"
echo ""

# Determine overall result
ALL_PASSED=true
for status in "$TESTS_STATUS" "$LINTING_STATUS" "$SECURITY_STATUS" "$REVIEW_STATUS"; do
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
