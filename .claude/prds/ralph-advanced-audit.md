# Ralph Advanced Plugin Audit Report

**Audit Date:** 2026-01-25
**Plugin:** `.claude/plugins/ralph-advanced`
**Version:** Schema 2.0
**Total Lines:** ~1,668 (main orchestrator) + ~800 (tests) + ~400 (ralph-simple)

---

## Executive Summary

| Category       | Critical | High   | Medium | Low    | Info  |
| -------------- | -------- | ------ | ------ | ------ | ----- |
| Architecture   | 0        | 2      | 3      | 3      | 0     |
| Security       | 0        | 0      | 2      | 4      | 4     |
| Bash Quality   | 0        | 2      | 3      | 6      | 0     |
| Test Coverage  | 0        | 0      | 2      | 4      | 4     |
| Documentation  | 0        | 4      | 4      | 4      | 0     |
| Configuration  | 0        | 0      | 1      | 7      | 0     |
| Integration    | 0        | 1      | 3      | 6      | 0     |
| Prompt Quality | 1        | 4      | 4      | 4      | 0     |
| **TOTAL**      | **1**    | **13** | **22** | **38** | **8** |

## Overall Health Score: 7.5/10

**Summary:** The ralph-advanced plugin is well-architected with strong security fundamentals (secure temp files, token authentication, lock files). The main issues stem from documentation drift after the Schema 1.0 to 2.0 migration - several files still reference outdated phase orders, remediation loops, and status values. The code itself is solid.

---

## Critical Issues (Fix Immediately)

### 1. Inconsistent State File Path References in Prompts

- **Location:** `prompts/phase4-qa.md`, `prompts/phase5-review.md`, `prompts/phase6-confirm.md`
- **Issue:** Prompts reference state files as `state/qa-findings.json` but PRD uses full path `.claude/plugins/ralph-advanced/ralph-simple/prd.json`
- **Impact:** LLM may write state files to wrong location, causing orchestrator failures
- **Fix:** Standardize all paths to use `${RALPH_STATE_DIR}` or document working directory expectations

---

## High Priority Issues

### Architecture

#### A-H1: AGENTS.md Documents Outdated Phase Order

- **Location:** `AGENTS.md:16-46, 74-96`
- **Issue:** Documents Phase 4 as Review and Phase 5 as QA, but Schema 2.0 has QA (Phase 4) before Review (Phase 5)
- **Impact:** Agents consulting AGENTS.md will have wrong execution model
- **Fix:** Update phase order to: prd → implement → simplify → qa → review → confirm

#### A-H2: AGENTS.md References `needs_remediation` Status

- **Location:** `AGENTS.md:113`
- **Issue:** Schema 1.0 status `needs_remediation` is documented but removed in Schema 2.0
- **Impact:** Confusion about available status values
- **Fix:** Replace with `completed_with_findings`

### Documentation

#### D-H1: Return Code 2 Documented But Never Used

- **Location:** `AGENTS.md:149`
- **Issue:** Documents `return 2` for remediation, but no `return 2` exists in code
- **Impact:** Dead documentation from Schema 1.0
- **Fix:** Remove return code 2 references

#### D-H2: README.md Missing CLI Options

- **Location:** `README.md:83-90`
- **Issue:** Missing `--max-review-cycles`, `--max-qa-cycles`, `--max-total-iterations`
- **Impact:** Users can't discover these options
- **Fix:** Add to CLI options table

#### D-H3: Missing Environment Variables in AGENTS.md

- **Location:** `AGENTS.md:161-171`
- **Issue:** Missing `RALPH_ORPHAN_MAX_AGE_SECONDS`, `RALPH_LOCK_TIMEOUT`, `CLAUDE_TIMEOUT`
- **Impact:** Incomplete documentation
- **Fix:** Add all environment variables

#### D-H4: AGENTS.md Remediation Agent Section Obsolete

- **Location:** `AGENTS.md:98-101`
- **Issue:** Describes automatic remediation loops removed in Schema 2.0
- **Impact:** Misleading workflow description
- **Fix:** Replace with Phase 6 Confirmation Agent description

### Integration

#### I-H1: Ralph Simple Path Construction Fragile

- **Location:** `ralph-advanced.sh:1164`
- **Issue:** Hardcoded `$SCRIPT_DIR/ralph-simple/ralph.sh` breaks if plugin installed elsewhere
- **Impact:** Non-standard installations fail
- **Fix:** Make configurable via `RALPH_SIMPLE_PATH` environment variable

### Prompt Quality

#### P-H1: Phase Numbering Conflict

- **Location:** `AGENTS.md:32-42` vs `SCHEMA.md:130`
- **Issue:** AGENTS.md shows Review before QA, SCHEMA.md shows QA before Review
- **Impact:** Confusion about execution order
- **Fix:** Update AGENTS.md diagram

#### P-H2: Phase 2 Uses Non-Standard Output Format

- **Location:** `prompts/phase2-implement.md:96, 134-136`
- **Issue:** Uses `<promise>COMPLETE</promise>` instead of `---PHASE2_RESULT_START---` pattern
- **Impact:** Inconsistent output parsing
- **Fix:** Document exception in SCHEMA.md or standardize format

#### P-H3: Contradictory MEDIUM Severity Instructions

- **Location:** `prompts/remediation-prd.md:58-65` vs line 324
- **Issue:** Table includes MEDIUM findings, text says "Don't include MEDIUM"
- **Impact:** LLM receives contradictory instructions
- **Fix:** Align table with text (remove MEDIUM from inclusion)

#### P-H4: Schema 1.0 Remnant in Status Documentation

- **Location:** `AGENTS.md:113`
- **Issue:** `needs_remediation` status still documented
- **Impact:** Agents may attempt remediation loops
- **Fix:** Replace with `completed_with_findings`

### Bash Quality

#### B-H1: Exit Code Capture Pattern Confusing

- **Location:** `tests/run-tests.sh:219`
- **Issue:** Pattern `wait "$test_pid" || exit_code=$?` is confusing
- **Impact:** May mislead code readers
- **Fix:** Use `wait "$test_pid"; exit_code=$?` for clarity

#### B-H2: Timeout Validation Allows Zero

- **Location:** `tests/run-tests.sh:103`
- **Issue:** Regex `^[0-9]+$` allows "0" which then fails `-le 0` check
- **Impact:** Confusing error path
- **Fix:** Change regex to `^[1-9][0-9]*$`

---

## Medium Priority Issues

### Architecture

| ID   | Location                    | Issue                                                      | Fix                                            |
| ---- | --------------------------- | ---------------------------------------------------------- | ---------------------------------------------- |
| A-M1 | `ralph-advanced.sh:738,741` | `total_iterations` field initialized but never used        | Remove vestigial code or implement             |
| A-M2 | `SCHEMA.md:120-128`         | Phase numbering 0-indexed inconsistent with 1-indexed docs | Standardize on 1-indexed                       |
| A-M3 | `ralph-advanced.sh:223`     | PHASE_4_TOOLS includes WebFetch but prompt uses curl       | Add WebFetch examples to prompt or remove tool |

### Security

| ID   | Location                  | Issue                                           | Fix                               |
| ---- | ------------------------- | ----------------------------------------------- | --------------------------------- |
| S-M1 | `ralph-advanced.sh:1033`  | Python inline interpolation potential injection | Use heredoc with sys.argv         |
| S-M2 | `tests/run-tests.sh:4447` | eval with grep output in tests                  | Source script in subshell instead |

### Bash Quality

| ID   | Location                   | Issue                                    | Fix                           |
| ---- | -------------------------- | ---------------------------------------- | ----------------------------- |
| B-M1 | `ralph-simple/ralph.sh:35` | Missing separate INT/TERM trap handlers  | Add signal-specific handling  |
| B-M2 | `ralph-advanced.sh:100`    | Unquoted variables in arithmetic context | Add quotes for consistency    |
| B-M3 | `tests/run-tests.sh:180`   | Subshell counter modifications lost      | Document intentional behavior |

### Test Coverage

| ID   | Location          | Issue                                      | Fix                                |
| ---- | ----------------- | ------------------------------------------ | ---------------------------------- |
| T-M1 | `tests/fixtures/` | Missing `state-failed-phase.json` fixture  | Create fixture with failed status  |
| T-M2 | `tests/fixtures/` | Missing `state-skipped-phase.json` fixture | Create fixture with skipped status |

### Documentation

| ID   | Location            | Issue                                    | Fix                                    |
| ---- | ------------------- | ---------------------------------------- | -------------------------------------- |
| D-M1 | `AGENTS.md:161-171` | Environment variables missing            | Add RALPH_ORPHAN_MAX_AGE_SECONDS, etc. |
| D-M2 | `README.md:327`     | RALPH_CONTINUE_MODE description outdated | Update or mark deprecated              |
| D-M3 | `AGENTS.md:104-115` | Missing `completed_with_findings` status | Add to PHASE_STATUS list               |
| D-M4 | `SCHEMA.md:11-15`   | Version 2.0 description confusing        | Clarify "QA before Review"             |

### Configuration

| ID   | Location         | Issue                                        | Fix                                |
| ---- | ---------------- | -------------------------------------------- | ---------------------------------- |
| C-M1 | `plugin.json:15` | Python json module not explicitly documented | Add runtime check or documentation |

### Integration

| ID   | Location                      | Issue                                         | Fix                                 |
| ---- | ----------------------------- | --------------------------------------------- | ----------------------------------- |
| I-M1 | Various prompts               | Skills referenced without availability checks | Add upfront availability validation |
| I-M2 | `ralph-advanced.sh:1324,1376` | RESULT parsing fragile to false positives     | Parse full block structure          |
| I-M3 | `prompts/phase5-review.md:21` | /code-review assumed but not validated        | Add availability check              |

### Prompt Quality

| ID   | Location                          | Issue                                     | Fix                              |
| ---- | --------------------------------- | ----------------------------------------- | -------------------------------- |
| P-M1 | `AGENTS.md:54`                    | PRD path wrong (`state/prd.json`)         | Update to correct path           |
| P-M2 | `prompts/phase4-qa.md:184-199`    | "ALL tests must pass" but allows FINDINGS | Clarify semantics                |
| P-M3 | `prompts/phase5-review.md:20-23`  | No fallback for missing /code-review      | Add error handling               |
| P-M4 | `prompts/phase6-confirm.md:49-52` | AskUserQuestion tool may not exist        | Verify or use plain-text pattern |

---

## Verified Safe (Positive Findings)

### Security Strengths

- **Temp file security:** `mktemp -d` with XXXXXXXXXX template, chmod 700, cleanup on exit
- **Branch validation:** Rejects shell metacharacters (backticks, $(), ${})
- **Token authentication:** Cryptographic generation, file + environment verification
- **Log injection prevention:** `printf %s` pattern used throughout
- **Interactive requirement:** `--skip-permissions` requires TTY
- **No eval with user input:** All Python uses sys.argv pattern

### Test Strengths

- 37 documented test suites with comprehensive coverage
- All 4 injection types tested (backtick, dollar, semicolon, pipe)
- Proper test isolation using `$TMP_DIR`
- Timeout mechanism with configurable duration
- Real assertions (not pass-by-default)

### Code Quality Strengths

- `set -euo pipefail` in all scripts
- No backtick command substitution
- Bash 3.2 compatible (no associative arrays)
- Proper variable quoting throughout
- EXIT trap handlers present

---

## Recommendations

### Priority 1: Schema 2.0 Documentation Alignment

1. Update AGENTS.md phase order diagram to match actual code
2. Remove all `needs_remediation` references
3. Add Phase 6 (Confirm) documentation
4. Remove remediation loop arrows from architecture diagram

### Priority 2: Path Standardization

1. Standardize all state file references to use `${RALPH_STATE_DIR}`
2. Document working directory expectations in prompts
3. Make ralph-simple path configurable

### Priority 3: Validation Improvements

1. Add CLAUDE_TIMEOUT integer validation
2. Add upper bounds on iteration limits
3. Move skill availability checks to orchestrator

### Priority 4: Documentation Completeness

1. Add missing environment variables to AGENTS.md
2. Add missing CLI options to README.md
3. Update fixtures/README.md with all fixtures
4. Clarify cycle vs iteration terminology

### Priority 5: Minor Fixes

1. Remove vestigial `total_iterations` tracking
2. Fix timeout validation regex in tests
3. Add missing test fixtures for failed/skipped states

---

## Appendix: Audit Agent Summary

| Agent          | Focus Area                                | Critical | High | Medium | Low |
| -------------- | ----------------------------------------- | -------- | ---- | ------ | --- |
| Architecture   | Phase flow, state machine, return codes   | 0        | 2    | 3      | 3   |
| Security       | Lock files, temp files, injection, tokens | 0        | 0    | 2      | 4   |
| Bash Quality   | Shell best practices, portability         | 0        | 2    | 3      | 6   |
| Test Coverage  | Fixtures, assertions, isolation           | 0        | 0    | 2      | 4   |
| Documentation  | README, AGENTS.md, SCHEMA.md sync         | 0        | 4    | 4      | 4   |
| Configuration  | plugin.json, env vars, validation         | 0        | 0    | 1      | 7   |
| Integration    | Skills, commands, external tools          | 0        | 1    | 3      | 6   |
| Prompt Quality | Clarity, accuracy, output formats         | 1        | 4    | 4      | 4   |

---

_Report generated by parallel audit agents analyzing ralph-advanced plugin codebase._
