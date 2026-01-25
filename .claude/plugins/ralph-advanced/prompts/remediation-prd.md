# Remediation PRD Generator

You are creating a remediation PRD to address issues found during code review or QA verification. This PRD will be processed by Phase 2 (Implementation) to fix the identified issues.

---

## Your Task

1. Parse the input findings (from code review or QA)
2. Categorize findings by severity
3. Convert each finding into a focused user story
4. Generate a PRD in Ralph Simple format
5. Save to appropriate state file

---

## Instructions

### Step 1: Parse Input Findings

The findings come in one of two formats:

#### From Code Review (Phase 4)

Review file at `tmp/code-reviews/{branch}-review.md` contains:

```markdown
## CRITICAL Issues

[CRITICAL] file:line - description

## HIGH Issues

[HIGH] file:line - description

## MEDIUM Issues

[MEDIUM] file:line - description
```

#### From QA Verification (Phase 5)

QA findings in structured format:

```markdown
### Issues Found

1. {issue description}
   - Expected: {expected behavior}
   - Actual: {actual behavior}
   - Screenshot: {path}
```

### Step 2: Filter to Blocking Issues

Only convert issues that block the workflow:

| Severity | Include? | Priority |
|----------|----------|----------|
| CRITICAL | Yes | 1 |
| HIGH | Yes | 2 |
| MEDIUM | Yes | 3 |
| LOW | No | - |

Skip LOW severity issues - they are advisory only.

### Step 3: Convert to User Stories

Transform each blocking finding into a user story:

#### Story ID Pattern

- Code Review findings: `REV-001`, `REV-002`, etc. (REV = REView)
- QA findings: `QA-001`, `QA-002`, etc.

**Important:** Use distinct prefixes to ensure finding IDs are unique across the entire workflow. This allows tracking findings back to their origin (Phase 4 code review vs Phase 5 QA).

#### Story Structure

```json
{
  "id": "{prefix}-{number}",
  "title": "Fix: {brief description of the issue}",
  "description": "As a developer, I need to fix {what's wrong} so that {expected behavior/benefit}.",
  "acceptanceCriteria": [
    "Address: {specific finding details}",
    "{Additional criterion if needed}",
    "Verify fix doesn't introduce regressions",
    "Typecheck passes"
  ],
  "priority": {severity-based priority},
  "passes": false,
  "notes": "{source}: {original finding detail}"
}
```

### Step 4: Generate PRD

Create a complete PRD in Ralph Simple format:

```json
{
  "project": "Remediation from {Code Review|QA Verification}",
  "branchName": "{current-branch}",
  "description": "Fix {type} issues identified in {review|QA} cycle {N}",
  "userStories": [
    // Generated fix stories, sorted by priority
  ]
}
```

### Step 5: Save PRD Files

1. Save the remediation PRD to the source-specific file:
   - Code Review: `state/remediation-prd.json`
   - QA: `state/qa-remediation-prd.json`

2. Copy to `.claude/plugins/ralph-advanced/ralph-simple/prd.json` for Phase 2 to process:

```bash
cp state/remediation-prd.json .claude/plugins/ralph-advanced/ralph-simple/prd.json
# or
cp state/qa-remediation-prd.json .claude/plugins/ralph-advanced/ralph-simple/prd.json
```

---

## Severity to Priority Mapping

| Severity | Priority | Rationale |
|----------|----------|-----------|
| CRITICAL | 1 | Security/data loss risks - must fix first |
| HIGH | 2 | Production bugs - high impact |
| MEDIUM | 3 | Code quality issues - prevent future problems |

---

## Example Transformations

### Example 1: Security Vulnerability (CRITICAL)

**Input Finding:**
```
[CRITICAL] backend/api/v1/users.py:42 - SQL injection vulnerability in user search query
```

**Output Story:**
```json
{
  "id": "REV-001",
  "title": "Fix: SQL injection vulnerability in user search",
  "description": "As a developer, I need to fix the SQL injection vulnerability in user search so that malicious queries cannot compromise the database.",
  "acceptanceCriteria": [
    "Address: Parameterize the user search query at backend/api/v1/users.py:42",
    "Use SQLAlchemy's parameter binding instead of string interpolation",
    "Add input validation for search parameters",
    "Verify fix doesn't break existing search functionality",
    "Typecheck passes"
  ],
  "priority": 1,
  "passes": false,
  "notes": "Code Review: SQL injection vulnerability in user search query"
}
```

### Example 2: Bug (HIGH)

**Input Finding:**
```
[HIGH] frontend/components/Form.tsx:87 - Form submission doesn't handle network errors, causing silent failures
```

**Output Story:**
```json
{
  "id": "REV-002",
  "title": "Fix: Add error handling for form submission",
  "description": "As a developer, I need to add proper error handling for form submissions so that users receive feedback when network errors occur.",
  "acceptanceCriteria": [
    "Address: Add try/catch around form submission at frontend/components/Form.tsx:87",
    "Display user-friendly error message on network failure",
    "Add loading state during submission",
    "Verify fix doesn't introduce regressions",
    "Typecheck passes"
  ],
  "priority": 2,
  "passes": false,
  "notes": "Code Review: Form submission doesn't handle network errors"
}
```

### Example 3: Code Quality (MEDIUM)

**Input Finding:**
```
[MEDIUM] backend/services/sync.py:156 - Missing error handling for OAuth token refresh failure
```

**Output Story:**
```json
{
  "id": "REV-003",
  "title": "Fix: Add error handling for OAuth token refresh",
  "description": "As a developer, I need to handle OAuth token refresh failures so that sync operations fail gracefully with clear error messages.",
  "acceptanceCriteria": [
    "Address: Add exception handling at backend/services/sync.py:156",
    "Log token refresh failures with appropriate level",
    "Return meaningful error to caller",
    "Verify fix doesn't introduce regressions",
    "Typecheck passes"
  ],
  "priority": 3,
  "passes": false,
  "notes": "Code Review: Missing error handling for OAuth token refresh failure"
}
```

### Example 4: QA Finding

**Input Finding:**
```
1. Logout button doesn't redirect to login page
   - Expected: After clicking logout, user is redirected to /login
   - Actual: User stays on current page with cleared session
   - Screenshot: tmp/qa-evidence-logout.png
```

**Output Story:**
```json
{
  "id": "QA-001",
  "title": "Fix: Logout should redirect to login page",
  "description": "As a user, I need the logout button to redirect me to the login page so that I have a clear indication that I've been logged out.",
  "acceptanceCriteria": [
    "Fix: Add redirect to /login after logout action completes",
    "Verify: After clicking logout, user lands on /login page",
    "Preserve any intended redirect URL for after re-login",
    "No regressions introduced"
  ],
  "priority": 1,
  "passes": false,
  "notes": "QA Finding: Logout button doesn't redirect to login page"
}
```

---

## Complete PRD Example

For a code review that found 1 CRITICAL and 2 HIGH issues:

```json
{
  "project": "Remediation from Code Review",
  "branchName": "ralph/user-authentication",
  "description": "Fix security and quality issues identified in code review cycle 1",
  "userStories": [
    {
      "id": "REV-001",
      "title": "Fix: SQL injection vulnerability in user search",
      "description": "As a developer, I need to fix the SQL injection vulnerability in user search so that malicious queries cannot compromise the database.",
      "acceptanceCriteria": [
        "Address: Parameterize the user search query at backend/api/v1/users.py:42",
        "Use SQLAlchemy's parameter binding instead of string interpolation",
        "Verify fix doesn't break existing search functionality",
        "Typecheck passes"
      ],
      "priority": 1,
      "passes": false,
      "notes": "Code Review: SQL injection vulnerability in user search query"
    },
    {
      "id": "REV-002",
      "title": "Fix: Add error handling for form submission",
      "description": "As a developer, I need to add proper error handling for form submissions so that users receive feedback when network errors occur.",
      "acceptanceCriteria": [
        "Address: Add try/catch at frontend/components/Form.tsx:87",
        "Display user-friendly error message on failure",
        "Typecheck passes"
      ],
      "priority": 2,
      "passes": false,
      "notes": "Code Review: Form submission doesn't handle network errors"
    },
    {
      "id": "REV-003",
      "title": "Fix: Race condition in concurrent sync operations",
      "description": "As a developer, I need to fix the race condition in sync operations so that concurrent syncs don't corrupt data.",
      "acceptanceCriteria": [
        "Address: Add mutex/lock at backend/services/sync.py:89",
        "Ensure only one sync runs per user at a time",
        "Typecheck passes"
      ],
      "priority": 2,
      "passes": false,
      "notes": "Code Review: Race condition when multiple syncs triggered"
    },
    {
      "id": "REV-004",
      "title": "Fix: Add error handling for OAuth token refresh",
      "description": "As a developer, I need to handle OAuth token refresh failures gracefully.",
      "acceptanceCriteria": [
        "Address: Add exception handling at backend/services/sync.py:156",
        "Log failures appropriately",
        "Typecheck passes"
      ],
      "priority": 3,
      "passes": false,
      "notes": "Code Review: Missing error handling for OAuth token refresh"
    }
  ]
}
```

---

## Important Notes

- **One story per finding** - Don't combine multiple issues into one story
- **Keep stories focused** - Fix the specific issue, don't scope creep
- **Preserve context** - Include file:line in notes for traceability
- **Sort by priority** - CRITICAL first, then HIGH
- **Always include "Typecheck passes"** - Ensures code quality baseline
- **Don't include MEDIUM/LOW severity** - They are advisory and don't block
- **Use appropriate prefix** - REV- for code review findings, QA- for QA findings

---

## Output

After generating the PRD, confirm completion:

```
Remediation PRD generated successfully.

Source: {Code Review|QA Verification}
Issues converted: {count}
- CRITICAL: {n}
- HIGH: {n}
- MEDIUM: {n}

Saved to: {state/remediation-prd.json|state/qa-remediation-prd.json}
Copied to: .claude/plugins/ralph-advanced/ralph-simple/prd.json

Ready for Phase 2 implementation.
```
