# Fix HIGH and MEDIUM Priority Security Issues in ralph-advanced

Plan to address the 7 HIGH and 16 MEDIUM priority issues from the code review.

---

## Issues Requiring Fixes

### H-1: Standalone ralph-simple uses `--dangerously-skip-permissions` unconditionally

**File:** `/Users/donnadieu/Repos/continuum/.claude/plugins/ralph-simple/ralph.sh:70,235`

**Problem:** The standalone `ralph-simple` plugin (separate from the bundled one in ralph-advanced) always uses `--dangerously-skip-permissions` without any user warning.

**Fix:** Add a TTY check and warning at script startup, similar to ralph-advanced's `confirm_skip_permissions()`.

```bash
# Add near top of script after shebang
if [[ ! -t 0 ]]; then
  printf '%s\n' "⚠️  WARNING: ralph-simple uses --dangerously-skip-permissions"
  printf '%s\n' "   This bypasses Claude's permission checks. Run interactively for safety."
fi
```

---

### H-2: Security injection fixtures exist but are NOT used in tests

**Files:** `tests/fixtures/prd-injection-*.json` (4 files)

**Problem:** The fixtures exist but `test_ralph_simple_injection()` only tests path injection (backticks/dollars in _file paths_), NOT branch name injection payloads.

**Fix:** Add tests that load the injection fixtures and verify `validate_branch_name()` rejects them:

```bash
# Add to test_ralph_simple_injection() or create new test_branch_injection_prevention()
for fixture in prd-injection-backtick.json prd-injection-dollar.json prd-injection-semicolon.json prd-injection-pipe.json; do
    branch=$(get_json_field "$FIXTURES_DIR/$fixture" "branchName")
    if ! validate_branch_name "$branch"; then
        log_pass "Rejected injection payload from $fixture"
    else
        log_fail "Should reject injection payload from $fixture: $branch"
    fi
done
```

---

### H-3: Insufficient coverage of `validate_branch_name()` against malicious inputs

**File:** `tests/run-tests.sh:2846-2986`

**Problem:** Tests check format rules (dots, spaces, tildes) but don't test actual injection payloads like `` `whoami` `` or `$(id)`.

**Fix:** Same as H-2 - add explicit tests using the injection fixtures.

---

### H-7: `mark_state_failed()` modifies state without acquiring lock

**File:** `ralph-advanced.sh:140-162`

**Problem:** Called from `cleanup_on_error()` trap handler, which runs AFTER `release_lock()` is called (line 173). This creates a theoretical race where a new instance could start and have its state corrupted.

**Fix:** Reorder `cleanup_on_error()` to call `mark_state_failed()` BEFORE `release_lock()`:

```bash
cleanup_on_error() {
    local exit_code=$?

    # Mark state failed WHILE still holding lock
    if [[ $exit_code -ne 0 ]]; then
        log_error "Script exited with error code: $exit_code"
        mark_state_failed
    fi

    # Clean up temp directory
    if [[ -n "${RALPH_TEMP_DIR:-}" ]] && [[ -d "$RALPH_TEMP_DIR" ]]; then
        rm -rf "$RALPH_TEMP_DIR" 2>/dev/null || true
    fi

    # Release lock LAST
    release_lock
}
```

---

## Issues Already Mitigated (No Fix Needed)

### H-4: Variable expansion in branch names - MITIGATED

**Analysis:** The code at `ralph-simple/ralph.sh:131-134` already checks for `refs/*` prefix AFTER extraction. Combined with `git check-ref-format --branch`, this rejects dangerous patterns. The review's concern about "partial" mitigation is overstated - `git check-ref-format` rejects backticks, `$()`, semicolons, and pipes.

### H-5: Lock file advisory info race condition - DOCUMENTED AS ACCEPTABLE

**Analysis:** Lines 247-250 in `ralph-advanced.sh` explicitly document this is advisory-only. The comment states: "If the process crashes between acquiring the lock and writing the content, the lock file may have stale/missing advisory info. This does NOT affect lock correctness - flock is the authoritative mechanism."

### H-6: Potential race in stale lock detection logic - DOCUMENTED AS ACCEPTABLE

**Analysis:** Lines 292-300 document this extensively. The `check_instance_running()` function uses flock as the AUTHORITATIVE check. The PID/kill check is purely for logging. The return value logic is correct: if flock fails → return 0 (instance running); if process dead → return 1 (lock available because flock will succeed on acquire).

---

## Summary

| Issue | Action                                 | Effort |
| ----- | -------------------------------------- | ------ |
| H-1   | Add warning to standalone ralph-simple | Small  |
| H-2   | Add injection fixture tests            | Medium |
| H-3   | (Same as H-2)                          | -      |
| H-4   | No fix needed                          | -      |
| H-5   | No fix needed                          | -      |
| H-6   | No fix needed                          | -      |
| H-7   | Reorder cleanup_on_error               | Small  |

**Total: 3 HIGH priority code changes needed**

---

## MEDIUM Priority Issues Analysis

### Issues Worth Fixing

#### M-1: Integer validation allows zero values

**File:** `ralph-advanced.sh:1422-1454`

**Problem:** Regex `^[0-9]+$` accepts `0`, but error says "positive integer".

**Fix:** Change regex to `^[1-9][0-9]*$` or add explicit zero check.

---

#### M-3: state-initial.json fixture missing `schema_version`

**File:** `tests/fixtures/state-initial.json`

**Problem:** Fixture lacks `schema_version` field required by SCHEMA.md.

**Fix:** Add `"schema_version": "1.0"` to fixture.

---

#### M-4: state-max-cycles.json fixture has non-standard fields

**File:** `tests/fixtures/state-max-cycles.json`

**Problem:** Has `completed_successfully`, `completed_with_warnings`, `error_count`, `last_error`, `prd_backup_path` not in schema. Missing `input_file`.

**Fix:** Update fixture to match SCHEMA.md.

---

#### M-7: No validation of `RALPH_LOCK_TIMEOUT` value

**File:** `ralph-advanced.sh:39`

**Problem:** Non-numeric value could cause flock to fail unexpectedly.

**Fix:** Add validation after assignment:

```bash
if ! [[ "$LOCK_TIMEOUT" =~ ^[0-9]+$ ]]; then
    echo "ERROR: RALPH_LOCK_TIMEOUT must be a positive integer" >&2
    exit 1
fi
```

---

#### M-8: Heredoc Python scripts use bare `except:`

**File:** `ralph-advanced.sh:159`

**Problem:** Catches `KeyboardInterrupt`, making it hard to interrupt cleanly.

**Fix:** Change `except:` to `except Exception:` (still broad but allows Ctrl+C).

---

#### M-11: `ORPHAN_MAX_AGE_SECONDS` not validated

**File:** `ralph-advanced.sh:49`

**Problem:** Negative or non-numeric value causes unexpected behavior.

**Fix:** Add validation similar to M-7.

---

### Issues Acceptable As-Is (Low Risk / Already Handled)

| Issue                                           | Reason                                                                                |
| ----------------------------------------------- | ------------------------------------------------------------------------------------- |
| **M-2**: Symlink attack in orphan cleanup       | Uses `-maxdepth 1` and only targets `ralph-advanced.*` pattern in temp dir. Low risk. |
| **M-5**: Test counter lost in subshell          | Test runs in background but marker file captures result. Counters are advisory.       |
| **M-6**: `safe_rm_rf()` path validation brittle | Already has multiple checks including `ralph-test`, `/tmp/`, `$TMPDIR`. Sufficient.   |
| **M-9**: Lock cleanup order                     | Temp dir cleaned before lock release is intentional - prevents orphan files.          |
| **M-10**: Marker file race condition            | Marker is written atomically with single echo. Timeout kills process before read.     |
| **M-12**: Incomplete error context              | File path is in variable `$STATE_FILE` used in surrounding log messages.              |
| **M-13**: Duplicated Python heredoc patterns    | Refactoring suggestion, not a bug. Low priority.                                      |
| **M-14**: Test case names don't match functions | Test discovery works via explicit calls. Not a runtime issue.                         |
| **M-15**: NFS lock consideration                | Documented in comment at line 38. Users can increase timeout.                         |
| **M-16**: Schema migration path missing         | Warns but continues for older versions. Acceptable for 1.x compatibility.             |

---

## Final Summary

| Priority  | Total  | Needs Fix | Acceptable |
| --------- | ------ | --------- | ---------- |
| HIGH      | 7      | 4         | 3          |
| MEDIUM    | 16     | 6         | 10         |
| **Total** | **23** | **10**    | **13**     |

### Recommended Fixes (in order)

1. **H-7**: Reorder `cleanup_on_error()` - state before lock release
2. **H-1**: Add warning to standalone ralph-simple
3. **H-2/H-3**: Add injection fixture tests
4. **M-1**: Fix zero validation in integer args
5. **M-3**: Add `schema_version` to state-initial.json
6. **M-4**: Fix state-max-cycles.json fixture
7. **M-7**: Validate `RALPH_LOCK_TIMEOUT`
8. **M-8**: Change `except:` to `except Exception:`
9. **M-11**: Validate `ORPHAN_MAX_AGE_SECONDS`
