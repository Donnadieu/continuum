---
allowed-tools: Bash, Read
---

# Test Gate

Run tests with coverage threshold enforcement.

## Usage

```
/test-gate [--threshold=80]
```

## Quick Check

1. **Verify test infrastructure exists:**
   ```bash
   test -f pyproject.toml && grep -q "pytest" pyproject.toml || echo "❌ pytest not configured"
   ```

## Instructions

### 1. Run Backend Tests with Coverage

Execute pytest with coverage reporting:

```bash
#!/bin/bash
set -e

THRESHOLD=${1:-80}

echo "🧪 Running Tests with Coverage"
echo "=============================="
echo ""
echo "Coverage threshold: ${THRESHOLD}%"
echo ""

# Run pytest with coverage
uv run pytest \
  --cov=backend \
  --cov-report=term-missing \
  --cov-report=json:tmp/coverage.json \
  --cov-fail-under=${THRESHOLD} \
  -v \
  2>&1 | tee tmp/test-output.txt

TEST_EXIT_CODE=${PIPESTATUS[0]}

if [ $TEST_EXIT_CODE -eq 0 ]; then
  echo ""
  echo "✅ All tests passed with coverage >= ${THRESHOLD}%"
else
  echo ""
  echo "❌ Tests failed or coverage below ${THRESHOLD}%"
  exit $TEST_EXIT_CODE
fi
```

### 2. Parse Test Results

After running tests, parse the output:

```bash
#!/bin/bash

# Count test results from output
if [ -f tmp/test-output.txt ]; then
  passed=$(grep -oE "[0-9]+ passed" tmp/test-output.txt | grep -oE "[0-9]+" | head -1 || echo "0")
  failed=$(grep -oE "[0-9]+ failed" tmp/test-output.txt | grep -oE "[0-9]+" | head -1 || echo "0")
  errors=$(grep -oE "[0-9]+ error" tmp/test-output.txt | grep -oE "[0-9]+" | head -1 || echo "0")
  skipped=$(grep -oE "[0-9]+ skipped" tmp/test-output.txt | grep -oE "[0-9]+" | head -1 || echo "0")

  # Get coverage percentage
  coverage=$(grep -oE "TOTAL.*[0-9]+%" tmp/test-output.txt | grep -oE "[0-9]+%" | head -1 || echo "N/A")

  echo ""
  echo "📊 Test Results Summary"
  echo "======================"
  echo "  Passed:  $passed"
  echo "  Failed:  $failed"
  echo "  Errors:  $errors"
  echo "  Skipped: $skipped"
  echo "  Coverage: $coverage"
fi
```

### 3. Frontend Tests (if applicable)

If frontend tests exist, run them:

```bash
#!/bin/bash

if [ -f frontend/package.json ]; then
  cd frontend

  # Check if test script exists
  if grep -q '"test"' package.json; then
    echo ""
    echo "🧪 Running Frontend Tests"
    echo "========================="
    npm run test:run 2>&1 || {
      echo "❌ Frontend tests failed"
      exit 1
    }
    echo "✅ Frontend tests passed"
  fi

  cd ..
fi
```

### 4. Output Format

```
🧪 TEST GATE RESULTS
====================

📊 Backend Tests
   ✅ 45/45 passed
   ⏭️  2 skipped
   ✅ Coverage: 82% (threshold: 80%)

📊 Frontend Tests (if applicable)
   ✅ 23/23 passed

━━━━━━━━━━━━━━━━━━━━
✅ TEST GATE PASSED
━━━━━━━━━━━━━━━━━━━━

Or on failure:

━━━━━━━━━━━━━━━━━━━━
❌ TEST GATE FAILED
━━━━━━━━━━━━━━━━━━━━
- 3 tests failed
- Coverage: 65% (below 80% threshold)

Failed tests:
  - test_create_entity (tests/test_api/test_entities.py:45)
  - test_update_entity (tests/test_api/test_entities.py:78)
  - test_delete_entity (tests/test_api/test_entities.py:112)
```

## Exit Codes

- `0` - All tests pass, coverage meets threshold
- `1` - Tests failed
- `2` - Coverage below threshold

## Integration

This command is called by `/safety-gate` as the first check.

```bash
# From safety-gate
/test-gate --threshold=80
if [ $? -ne 0 ]; then
  echo "❌ Test gate failed - blocking merge"
  exit 1
fi
```

## Tips

- Default coverage threshold is 80%
- Override with `--threshold=70` for legacy code
- Check `tmp/test-output.txt` for full test output
- Check `tmp/coverage.json` for detailed coverage data
- Use `uv run pytest -x` to stop on first failure during development
