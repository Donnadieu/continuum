# Plan: Automated Safe Development Pipeline

## Goal

Create an automated safety system that runs for every worktree before merging to ensure:

1. Tests pass
2. Security checks pass
3. Code review passes (no blocking issues)
4. All critical findings addressed

## Current State

**What exists:**

- `.claude/commands/code-review.md` - AI code review with blocking/non-blocking categorization
- pytest + pytest-asyncio testing infrastructure
- ruff linting + mypy type checking
- Worktree/branch strategy for epic development

**What's missing:**

- Security scanning (dependencies, secrets, SAST)
- Automated test enforcement before merge
- Integration of all checks into single workflow
- Pre-merge gate that blocks on failures

---

## Proposed Architecture

### 1. Create Safety Gate Command

New command: `.claude/commands/safety-gate.md`

**Workflow:**

```
┌─────────────────────────────────────────────────────────────┐
│                    SAFETY GATE PIPELINE                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  1. TESTS          ─────► pytest + coverage check           │
│         │                                                    │
│         ▼                                                    │
│  2. LINTING        ─────► ruff + mypy                       │
│         │                                                    │
│         ▼                                                    │
│  3. SECURITY       ─────► Dependency scan + Secret scan     │
│         │                                                    │
│         ▼                                                    │
│  4. CODE REVIEW    ─────► AI review (blocking issues)       │
│         │                                                    │
│         ▼                                                    │
│  5. FIX BLOCKERS   ─────► Auto-fix or report for human      │
│         │                                                    │
│         ▼                                                    │
│  ✅ SAFE TO MERGE  or  ❌ BLOCKED                            │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 2. Security Checks to Add

**a) Dependency Vulnerability Scanning**

```bash
# Using pip-audit with pyproject.toml
pip-audit --requirement <(uv pip compile pyproject.toml --all-extras)

# Or safety with pyproject.toml
safety check -r <(uv pip compile pyproject.toml --all-extras)
```

**b) Secret Detection**

```bash
# Using gitleaks
gitleaks detect --source . --no-git

# Or truffleHog
trufflehog filesystem . --only-verified
```

**c) SAST (Static Application Security Testing)**

```bash
# Using bandit for Python
bandit -r backend/ -ll
```

### 3. Test Requirements

**Enforce:**

- All tests pass
- Minimum coverage threshold (e.g., 80%)
- No skipped tests without reason

```bash
uv run pytest --cov=backend --cov-fail-under=80
```

### 4. Integration with Worktree Workflow

**Modify epic workflow:**

Before merge (`/pm:epic-merge`):

1. Run safety gate
2. If passes → proceed with merge
3. If fails → report issues, block merge

**New commands:**

- `/safety-gate` - Run full safety pipeline
- `/safety-gate:fix` - Run + auto-fix what's possible
- `/safety-gate:report` - Generate detailed report

---

## Implementation Plan

### Phase 1: Create Safety Gate Command

Create `.claude/commands/safety-gate.md`:

- Orchestrates all checks
- Returns pass/fail with details
- Integrates with existing code-review

### Phase 2: Add Security Scanning

Create `.claude/commands/security-scan.md`:

- Dependency scanning
- Secret detection
- SAST checks
- Clear output format

### Phase 3: Create Test Runner Command

Create `.claude/commands/test-gate.md`:

- Run pytest with coverage
- Enforce minimum threshold
- Report failures clearly

### Phase 4: Create Auto-Fix Workflow

Enhance safety gate to:

- Auto-fix linting issues (ruff --fix)
- Auto-fix type issues where possible
- Run /code-review-fix for blocking issues
- Re-run checks after fixes

### Phase 5: Integrate with Epic Workflow

Modify `.claude/commands/pm/epic-merge.md`:

- Run safety gate before merge
- Block merge on failures
- Generate report for human review

---

## File Structure

```
.claude/commands/
├── safety-gate.md           # NEW - Main orchestrator
├── security-scan.md         # NEW - Security checks
├── test-gate.md             # NEW - Test runner with coverage
├── code-review.md           # EXISTS - AI code review
├── code-review-fix.md       # EXISTS - Auto-fix blockers
└── pm/
    └── epic-merge.md        # MODIFY - Add safety gate check
```

---

## Safety Gate Output Format

```
🔒 SAFETY GATE REPORT
=====================

📊 Tests
   ✅ 45/45 passed
   ✅ Coverage: 78% (threshold: 70%)

🔍 Linting
   ✅ ruff: No issues
   ✅ mypy: No type errors

🛡️ Security
   ✅ Dependencies: No vulnerabilities
   ✅ Secrets: No leaks detected
   ✅ SAST: No critical issues

📝 Code Review
   ✅ No blocking issues (🚫)
   ⚠️  2 non-blocking issues
   💡 3 suggestions

━━━━━━━━━━━━━━━━━━━━━━
✅ SAFE TO MERGE
━━━━━━━━━━━━━━━━━━━━━━
```

---

## Finalized Requirements

| Setting            | Decision                                               |
| ------------------ | ------------------------------------------------------ |
| Coverage threshold | **80%**                                                |
| Auto-fix scope     | **Moderate** - linting + /code-review-fix for blockers |
| CI Integration     | **Claude commands only** (no GitHub Actions)           |

---

## Files to Create

### 1. `.claude/commands/safety-gate.md`

Main orchestrator command that runs all checks in sequence.

```markdown
---
allowed-tools: Bash, Read, Task, Write
---

# Safety Gate

Run all safety checks before merge.

## Usage

/safety-gate [--fix]

## Checks (in order)

1. Run tests with coverage (80% threshold)
2. Run linting (ruff + mypy)
3. Run security scan
4. Run code review
5. If --fix: auto-fix issues and re-run

## Output

- Pass/fail status for each check
- Summary of issues found
- Clear SAFE TO MERGE or BLOCKED verdict
```

### 2. `.claude/commands/security-scan.md`

Dedicated security scanning command.

```markdown
---
allowed-tools: Bash, Read
---

# Security Scan

Run security checks on the codebase.

## Checks

1. Dependency vulnerabilities (pip-audit)
2. Secret detection (gitleaks or grep patterns)
3. SAST (bandit for Python)

## Output

- Critical/High/Medium/Low findings
- Block on Critical or High
- Warning on Medium/Low
```

### 3. `.claude/commands/test-gate.md`

Test runner with coverage enforcement.

```markdown
---
allowed-tools: Bash, Read
---

# Test Gate

Run tests with coverage threshold.

## Commands

uv run pytest --cov=backend --cov-fail-under=80 --cov-report=term-missing

## Output

- Test pass/fail count
- Coverage percentage
- Missing coverage report
- Block if <80% or tests fail
```

### 4. Modify `.claude/commands/pm/epic-merge.md`

Add safety gate check before merge.

```markdown
## Before Merge

1. Run /safety-gate
2. If blocked, show issues and abort
3. If passed, proceed with merge
```

---

## Implementation Details

### Safety Gate Workflow

```python
# Pseudocode for safety-gate execution

def run_safety_gate(fix_mode=False):
    results = {}

    # 1. Tests
    results['tests'] = run_tests_with_coverage(threshold=80)
    if not results['tests']['passed']:
        if not fix_mode:
            return BLOCKED, results

    # 2. Linting
    results['linting'] = run_linting()
    if not results['linting']['passed'] and fix_mode:
        run_auto_fix_linting()
        results['linting'] = run_linting()  # Re-check

    # 3. Security
    results['security'] = run_security_scan()
    # Security issues cannot be auto-fixed

    # 4. Code Review
    results['review'] = run_code_review()
    if results['review']['blocking_issues'] and fix_mode:
        run_code_review_fix()
        results['review'] = run_code_review()  # Re-check

    # 5. Final verdict
    if all_passed(results):
        return SAFE_TO_MERGE, results
    else:
        return BLOCKED, results
```

### Security Tools Installation

Add to `pyproject.toml` dev dependencies:

```toml
[project.optional-dependencies]
dev = [
    # ... existing ...
    "pip-audit",
    "bandit",
]
```

For secret detection (gitleaks), use Docker or system install:

```bash
# Or fallback to grep patterns for common secrets
grep -rE "(api[_-]?key|secret|password|token)\s*=\s*['\"][^'\"]+['\"]" backend/
```

---

## Command Integration

### How commands call each other:

```
/safety-gate
    │
    ├── /test-gate
    │       └── uv run pytest --cov=backend --cov-fail-under=80
    │
    ├── Bash: uv run ruff check backend && uv run mypy backend
    │
    ├── /security-scan
    │       ├── pip-audit
    │       ├── bandit -r backend/
    │       └── secret grep patterns
    │
    └── /code-review
            └── (existing AI review)

If --fix mode:
    ├── Bash: uv run ruff check backend --fix
    └── /code-review-fix
```

---

## Success Criteria

After implementation, running `/safety-gate` should:

1. ✅ Run all tests and report coverage
2. ✅ Run ruff and mypy
3. ✅ Scan for dependency vulnerabilities
4. ✅ Scan for secrets in code
5. ✅ Run SAST with bandit
6. ✅ Run AI code review
7. ✅ Report clear pass/fail verdict
8. ✅ With `--fix`, auto-remediate what's possible
9. ✅ Block epic merge if safety gate fails
