---
allowed-tools: Bash, Read
---

# Security Scan

Run security checks on the codebase.

## Usage

```
/security-scan
```

## Checks Performed

1. **Dependency Vulnerabilities** - pip-audit for Python dependencies
2. **Secret Detection** - Pattern matching for hardcoded secrets
3. **SAST** - Bandit for Python security issues

## Instructions

### 1. Dependency Vulnerability Scan

Check Python dependencies for known vulnerabilities:

```bash
#!/bin/bash

echo "🔍 Dependency Vulnerability Scan"
echo "================================="
echo ""

mkdir -p tmp

# Check if pip-audit is available
if ! uv run pip-audit --version &>/dev/null; then
  echo "⚠️  pip-audit not installed. Installing..."
  uv add --dev pip-audit
fi

# Run pip-audit
echo "Scanning Python dependencies..."
uv run pip-audit --progress-spinner=off 2>&1 | tee tmp/dep-scan.txt

DEP_EXIT_CODE=${PIPESTATUS[0]}

if [ $DEP_EXIT_CODE -eq 0 ]; then
  echo ""
  echo "✅ No known vulnerabilities in dependencies"
else
  echo ""
  echo "❌ Vulnerabilities found in dependencies"
  echo "   Review tmp/dep-scan.txt for details"
fi

exit $DEP_EXIT_CODE
```

### 2. Secret Detection

Scan for hardcoded secrets and credentials:

```bash
#!/bin/bash

echo ""
echo "🔐 Secret Detection Scan"
echo "========================"
echo ""

mkdir -p tmp

# Common secret patterns
PATTERNS=(
  # API Keys and tokens
  "(api[_-]?key|apikey)\s*[=:]\s*['\"][a-zA-Z0-9_\-]{20,}['\"]"
  "(secret[_-]?key|secretkey)\s*[=:]\s*['\"][a-zA-Z0-9_\-]{20,}['\"]"
  "(access[_-]?token|accesstoken)\s*[=:]\s*['\"][a-zA-Z0-9_\-]{20,}['\"]"
  "(auth[_-]?token|authtoken)\s*[=:]\s*['\"][a-zA-Z0-9_\-]{20,}['\"]"
  # Passwords
  "(password|passwd|pwd)\s*[=:]\s*['\"][^'\"]{8,}['\"]"
  # AWS
  "AKIA[0-9A-Z]{16}"
  "aws[_-]?secret[_-]?access[_-]?key\s*[=:]\s*['\"][a-zA-Z0-9/+=]{40}['\"]"
  # Private keys
  "-----BEGIN (RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"
  # JWT
  "eyJ[a-zA-Z0-9_-]*\.eyJ[a-zA-Z0-9_-]*\.[a-zA-Z0-9_-]*"
  # Generic secret assignments
  "(client[_-]?secret|client_id)\s*[=:]\s*['\"][a-zA-Z0-9_\-]{20,}['\"]"
)

SECRETS_FOUND=0
> tmp/secret-scan.txt

for pattern in "${PATTERNS[@]}"; do
  # Search backend, excluding test files and .env.example
  results=$(grep -rniE "$pattern" backend/ frontend/ \
    --include="*.py" \
    --include="*.ts" \
    --include="*.tsx" \
    --include="*.js" \
    --include="*.json" \
    --exclude="*.test.*" \
    --exclude="*.spec.*" \
    --exclude=".env.example" \
    --exclude="package-lock.json" \
    2>/dev/null || true)

  if [ -n "$results" ]; then
    echo "$results" >> tmp/secret-scan.txt
    SECRETS_FOUND=1
  fi
done

# Check for .env files that might be committed
if [ -f ".env" ] || [ -f "backend/.env" ] || [ -f "frontend/.env" ]; then
  echo "⚠️  .env file detected in repository!" >> tmp/secret-scan.txt
  SECRETS_FOUND=1
fi

# Check for common secret files
SECRET_FILES=("credentials.json" "secrets.json" "service-account.json" ".npmrc" ".pypirc")
for file in "${SECRET_FILES[@]}"; do
  if find . -name "$file" -not -path "./.git/*" 2>/dev/null | grep -q .; then
    echo "⚠️  Potential secret file found: $file" >> tmp/secret-scan.txt
    SECRETS_FOUND=1
  fi
done

if [ $SECRETS_FOUND -eq 0 ]; then
  echo "✅ No hardcoded secrets detected"
else
  echo "❌ Potential secrets found!"
  echo ""
  cat tmp/secret-scan.txt
  echo ""
  echo "Review and remove any hardcoded secrets before merging."
  exit 1
fi
```

### 3. SAST (Static Application Security Testing)

Run Bandit for Python security issues:

```bash
#!/bin/bash

echo ""
echo "🛡️  SAST Scan (Bandit)"
echo "====================="
echo ""

mkdir -p tmp

# Check if bandit is available
if ! uv run bandit --version &>/dev/null; then
  echo "⚠️  bandit not installed. Installing..."
  uv add --dev bandit
fi

# Run bandit with medium+ severity
echo "Scanning Python code for security issues..."
uv run bandit -r backend/ \
  -ll \
  -f txt \
  -o tmp/bandit-report.txt \
  --exit-zero \
  2>&1

# Check for high/critical findings
HIGH_ISSUES=$(grep -c "Severity: High" tmp/bandit-report.txt 2>/dev/null || echo "0")
MEDIUM_ISSUES=$(grep -c "Severity: Medium" tmp/bandit-report.txt 2>/dev/null || echo "0")

echo ""
echo "Results:"
echo "  High severity:   $HIGH_ISSUES"
echo "  Medium severity: $MEDIUM_ISSUES"

if [ "$HIGH_ISSUES" -gt 0 ]; then
  echo ""
  echo "❌ High severity security issues found!"
  echo ""
  grep -A5 "Severity: High" tmp/bandit-report.txt
  exit 1
fi

if [ "$MEDIUM_ISSUES" -gt 3 ]; then
  echo ""
  echo "⚠️  Multiple medium severity issues found"
  echo "   Review tmp/bandit-report.txt for details"
fi

echo ""
echo "✅ No critical security issues found"
```

### 4. Combined Output

```bash
#!/bin/bash

echo ""
echo "🛡️  SECURITY SCAN REPORT"
echo "========================"
echo ""

# Run all scans and collect results
DEP_STATUS="✅"
SECRET_STATUS="✅"
SAST_STATUS="✅"
BLOCKED=0

# Check dependency scan results
if [ -f tmp/dep-scan.txt ] && grep -q "found" tmp/dep-scan.txt; then
  DEP_STATUS="❌"
  BLOCKED=1
fi

# Check secret scan results
if [ -f tmp/secret-scan.txt ] && [ -s tmp/secret-scan.txt ]; then
  SECRET_STATUS="❌"
  BLOCKED=1
fi

# Check SAST results
if [ -f tmp/bandit-report.txt ]; then
  HIGH=$(grep -c "Severity: High" tmp/bandit-report.txt 2>/dev/null || echo "0")
  if [ "$HIGH" -gt 0 ]; then
    SAST_STATUS="❌"
    BLOCKED=1
  fi
fi

echo "$DEP_STATUS Dependencies: No known vulnerabilities"
echo "$SECRET_STATUS Secrets: No hardcoded credentials"
echo "$SAST_STATUS SAST: No critical issues"
echo ""

if [ $BLOCKED -eq 1 ]; then
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo "❌ SECURITY SCAN FAILED"
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo ""
  echo "Review scan reports in tmp/ directory:"
  echo "  - tmp/dep-scan.txt"
  echo "  - tmp/secret-scan.txt"
  echo "  - tmp/bandit-report.txt"
  exit 1
else
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo "✅ SECURITY SCAN PASSED"
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━"
fi
```

## Exit Codes

- `0` - All security checks pass
- `1` - Critical/High severity issues found (blocks merge)
- `2` - Medium severity issues found (warning only)

## Integration

This command is called by `/safety-gate` after tests pass.

```bash
# From safety-gate
/security-scan
if [ $? -ne 0 ]; then
  echo "❌ Security scan failed - blocking merge"
  exit 1
fi
```

## What Gets Blocked

**Critical (blocks merge):**
- Known CVEs in dependencies (High/Critical severity)
- Hardcoded API keys, secrets, or credentials
- SQL injection vulnerabilities
- Command injection vulnerabilities
- Hardcoded passwords

**Warning (doesn't block):**
- Medium severity dependency vulnerabilities
- Weak cryptography usage
- Debug code in production

## Tips

- Run `uv run pip-audit --fix` to auto-update vulnerable packages
- Add false positives to `.bandit` config file
- Use environment variables for all secrets
- Keep `.env.example` with placeholder values only
