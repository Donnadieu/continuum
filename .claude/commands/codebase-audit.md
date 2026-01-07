# Comprehensive Codebase Audit

Run a thorough codebase audit using 8 parallel review agents + 1 coordinator agent.

## Execution

This command launches 8 specialized review agents in parallel, then compiles their findings into a single comprehensive report.

### Phase 1: Launch Review Agents

Launch all 8 agents in parallel using the Task tool with `run_in_background: true`:

**Agent 1 - Test Coverage:**
```
Prompt: You are reviewing test coverage for the Continuum project.

SCOPE: Verify test coverage for implemented functionality.

CHECKS:
- Are sync services tested? (Gmail, Calendar, Contacts in backend/integrations/google/)
- Is storage interface tested? (backend/storage/)
- Are memory schemas tested? (backend/memory/schemas/)
- Are API endpoints tested? (tests/test_api/)
- Are frontend components tested? (frontend/src/**/*.test.*)

PROCESS:
1. Use Glob to find test files: tests/**/*.py, frontend/src/**/*.test.*
2. Use Grep to identify what modules have tests
3. Compare against implemented modules
4. Identify gaps

OUTPUT FORMAT (write to .claude/reviews/tmp/test-coverage.md):
---
agent: test-coverage
status: complete
issues_found: {count}
---

# Test Coverage Review

## Summary
- Total test files found: X
- Backend coverage: X%
- Frontend coverage: X%

## Critical Gaps (no tests at all)
- {module}: {reason it needs tests}

## High Priority (partial coverage)
- {module}: {what's missing}

## Medium Priority (could improve)
- {module}: {suggestion}

## Detailed Findings
{List each finding with file path and specific issue}
```

**Agent 2 - Architecture Review:**
```
Prompt: You are reviewing the architecture of the Continuum project.

SCOPE: Overall design, patterns, coupling, scalability.

CHECKS:
- Separation of concerns: API -> Service -> Repository -> Storage
- Dependency injection patterns
- Circular dependency detection (imports that form cycles)
- Module boundaries respected
- Single responsibility principle

PROCESS:
1. Map the dependency graph: backend/api/ -> backend/*
2. Check for circular imports using Grep
3. Verify layered architecture
4. Review module organization

OUTPUT FORMAT (write to .claude/reviews/tmp/architecture.md):
---
agent: architecture
status: complete
issues_found: {count}
---

# Architecture Review

## Summary
- Architecture pattern: {identified pattern}
- Coupling level: Low/Medium/High
- Scalability concerns: {any}

## Critical Issues
- {issue}: {file_path:line} - {description}

## High Priority
- {issue}: {description}

## Medium Priority
- {issue}: {description}

## Strengths
- {good patterns identified}

## Detailed Findings
{List each finding}
```

**Agent 3 - Infrastructure Review:**
```
Prompt: You are reviewing infrastructure and configuration for the Continuum project.

SCOPE: Config, environment, deployment readiness.

CHECKS:
- All env vars documented in .env.example
- Config validation (pydantic settings in backend/config.py)
- Docker/deployment files up to date
- Database migrations consistent (supabase/migrations/)
- External service configs (Supabase, Neo4j, Google OAuth)

PROCESS:
1. Read .env.example and backend/config.py
2. Find all os.getenv/environ references
3. Verify migrations are sequential and valid
4. Check docker-compose.yml if exists

OUTPUT FORMAT (write to .claude/reviews/tmp/infrastructure.md):
---
agent: infrastructure
status: complete
issues_found: {count}
---

# Infrastructure Review

## Summary
- Environment vars documented: X/Y
- Config validation: Complete/Partial/Missing
- Deployment ready: Yes/No

## Critical Issues
- {missing required config}

## High Priority
- {undocumented env vars}

## Medium Priority
- {config improvements}

## Detailed Findings
{List each finding}
```

**Agent 4 - Security Review:**
```
Prompt: You are performing a security review of the Continuum project.

SCOPE: Auth, secrets, vulnerabilities.

CHECKS:
- Auth middleware on protected routes (backend/api/v1/*)
- Input validation on all endpoints
- SQL injection prevention (parameterized queries via SQLAlchemy)
- XSS prevention in frontend (React auto-escapes, but check dangerouslySetInnerHTML)
- Secrets not hardcoded (no API keys in code)
- CORS configuration appropriate
- Rate limiting exists

PROCESS:
1. Grep for hardcoded secrets patterns: sk-, api_key=", password="
2. Check auth dependencies in route files
3. Review input validation in API schemas
4. Check for dangerous patterns in frontend

OUTPUT FORMAT (write to .claude/reviews/tmp/security.md):
---
agent: security
status: complete
issues_found: {count}
---

# Security Review

## Summary
- Auth coverage: X/Y routes protected
- Input validation: Complete/Partial/Missing
- Hardcoded secrets: None found / X found

## Critical Issues (immediate fix required)
- {vulnerability}: {file_path:line} - {fix}

## High Priority
- {security concern}

## Medium Priority
- {improvement suggestion}

## Detailed Findings
{List each finding with OWASP category if applicable}
```

**Agent 5 - Backend Code Quality:**
```
Prompt: You are reviewing Python/FastAPI code quality for the Continuum project.

SCOPE: Python best practices, code quality.

CHECKS:
- Type hints on all functions
- Async/await consistency (no sync calls in async functions)
- Error handling patterns (try/except, custom exceptions)
- Logging standards (structlog usage)
- Code duplication
- File size (>500 lines should be split)
- Import organization (stdlib, third-party, local)

PROCESS:
1. Find Python files: backend/**/*.py
2. Check for missing type hints with Grep
3. Identify large files
4. Review error handling patterns

OUTPUT FORMAT (write to .claude/reviews/tmp/backend-quality.md):
---
agent: backend-quality
status: complete
issues_found: {count}
---

# Backend Code Quality Review

## Summary
- Type hint coverage: X%
- Async consistency: Good/Issues found
- Files >500 lines: X

## Critical Issues
- {issue}: {file_path:line}

## High Priority
- {code smell}

## Medium Priority
- {improvement}

## Detailed Findings
{List each finding}
```

**Agent 6 - Frontend Code Quality:**
```
Prompt: You are reviewing React/TypeScript code quality for the Continuum project.

SCOPE: Frontend best practices.

CHECKS:
- TypeScript strict mode compliance
- No `any` type leakage (explicit any usage)
- React hooks rules followed (no conditional hooks)
- Component size (>300 lines should be split)
- Proper error boundaries
- Accessibility basics (alt text, aria labels)

PROCESS:
1. Find TypeScript/TSX files: frontend/src/**/*.{ts,tsx}
2. Grep for `any` type usage
3. Identify large components
4. Check for accessibility attributes

OUTPUT FORMAT (write to .claude/reviews/tmp/frontend-quality.md):
---
agent: frontend-quality
status: complete
issues_found: {count}
---

# Frontend Code Quality Review

## Summary
- Any type usage: X occurrences
- Large components: X files
- Accessibility: Good/Needs work

## Critical Issues
- {issue}: {file_path:line}

## High Priority
- {typescript issue}

## Medium Priority
- {improvement}

## Detailed Findings
{List each finding}
```

**Agent 7 - API Design Review:**
```
Prompt: You are reviewing API design for the Continuum project.

SCOPE: REST conventions, consistency.

CHECKS:
- Endpoint naming conventions (plural nouns: /users, /entities)
- HTTP methods used correctly (GET=read, POST=create, PUT=update, DELETE=delete)
- Response format consistency (all return same structure)
- Error response structure (consistent error format)
- Pagination patterns
- API versioning (/api/v1/)

PROCESS:
1. Find all route definitions: backend/api/v1/**/*.py
2. Extract endpoint patterns
3. Review response schemas
4. Check consistency

OUTPUT FORMAT (write to .claude/reviews/tmp/api-design.md):
---
agent: api-design
status: complete
issues_found: {count}
---

# API Design Review

## Summary
- Total endpoints: X
- Naming convention compliance: X%
- Response consistency: Good/Issues

## Critical Issues
- {breaking convention}

## High Priority
- {inconsistency}

## Medium Priority
- {improvement}

## Endpoints Inventory
| Method | Path | Purpose | Issues |
|--------|------|---------|--------|
| GET | /api/v1/... | ... | ... |

## Detailed Findings
{List each finding}
```

**Agent 8 - Documentation Review:**
```
Prompt: You are reviewing documentation for the Continuum project.

SCOPE: Docs accuracy, completeness.

CHECKS:
- README.md up to date with current setup steps
- CLAUDE.md reflects current architecture
- API documentation matches actual endpoints
- Code comments accurate and helpful
- Missing docs for new modules (memory/, storage/, integrations/)

PROCESS:
1. Read README.md and CLAUDE.md
2. Compare documented structure to actual structure
3. Check if new modules are documented
4. Verify setup instructions work

OUTPUT FORMAT (write to .claude/reviews/tmp/documentation.md):
---
agent: documentation
status: complete
issues_found: {count}
---

# Documentation Review

## Summary
- README accuracy: Good/Outdated
- CLAUDE.md accuracy: Good/Outdated
- Module documentation: Complete/Partial/Missing

## Critical Issues
- {incorrect/misleading documentation}

## High Priority
- {missing critical docs}

## Medium Priority
- {could be improved}

## Documentation Inventory
| Document | Status | Notes |
|----------|--------|-------|
| README.md | ... | ... |
| CLAUDE.md | ... | ... |

## Detailed Findings
{List each finding}
```

### Phase 2: Coordinator

After all 8 agents complete, run the coordinator:

```
Prompt: You are the coordinator agent compiling the comprehensive codebase audit report.

INPUT: Read all files from .claude/reviews/tmp/

OUTPUT: Write consolidated report to .claude/reviews/comprehensive-review.md

PROCESS:
1. Read all 8 agent reports from .claude/reviews/tmp/
2. Extract issues from each, categorize by severity
3. Deduplicate similar issues
4. Calculate totals and health score
5. Prioritize action items
6. Write final report

REPORT FORMAT:
---
generated: {ISO timestamp}
scope: Continuum Codebase Audit
---

# Comprehensive Codebase Audit Report

Generated: {timestamp}
Scope: Continuum - Cognitive Memory + Google Sync (Weeks 1-4)

## Executive Summary

| Category | Critical | High | Medium | Low |
|----------|----------|------|--------|-----|
| Test Coverage | X | X | X | X |
| Architecture | X | X | X | X |
| Infrastructure | X | X | X | X |
| Security | X | X | X | X |
| Backend Quality | X | X | X | X |
| Frontend Quality | X | X | X | X |
| API Design | X | X | X | X |
| Documentation | X | X | X | X |
| **Total** | **X** | **X** | **X** | **X** |

**Overall Health Score: X/10**

## Critical Issues (Fix Immediately)

{Aggregated from all agents, deduplicated, with file paths}

## High Priority Issues

{Grouped by category}

## Medium Priority Issues

{Grouped by category}

## Low Priority / Suggestions

{Grouped by category}

---

## Category Breakdowns

### 1. Test Coverage
{Summary from test-coverage agent}

### 2. Architecture
{Summary from architecture agent}

### 3. Infrastructure
{Summary from infrastructure agent}

### 4. Security
{Summary from security agent}

### 5. Backend Quality
{Summary from backend-quality agent}

### 6. Frontend Quality
{Summary from frontend-quality agent}

### 7. API Design
{Summary from api-design agent}

### 8. Documentation
{Summary from documentation agent}

---

## Recommended Action Plan

Priority order for addressing issues:

1. **Immediate (Critical)**: {list}
2. **This Sprint (High)**: {list}
3. **Next Sprint (Medium)**: {list}
4. **Backlog (Low)**: {list}

---

## Appendix: Full Agent Reports

<details>
<summary>Test Coverage (Full Report)</summary>

{full content from test-coverage.md}

</details>

<details>
<summary>Architecture (Full Report)</summary>

{full content from architecture.md}

</details>

{... repeat for all 8 agents ...}
```

### Phase 3: Cleanup

After coordinator completes:
1. Keep the final report at `.claude/reviews/comprehensive-review.md`
2. Optionally archive tmp files or delete them
3. Output the report path to the user

## Output

Final report location: `.claude/reviews/comprehensive-review.md`

## Success Criteria

- All 8 agents produce meaningful findings
- Coordinator successfully compiles report
- Report is actionable with prioritized fixes
- No tmp files left unprocessed
