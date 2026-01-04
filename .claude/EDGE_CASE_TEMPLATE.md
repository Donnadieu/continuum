# Edge Case Template for Agents

All agents should handle these standard edge cases:

## 1. Empty/Missing Input

**Scenario**: No input provided or required parameters missing **Response**:
Clear error message explaining what's missing **Example**: "No file path
provided. Usage: [example]"

## 2. Extremely Large Input (>threshold)

**Scenario**: Input exceeds reasonable processing limits **Response**: Process
critical sections, note truncation **Example**: "File exceeds 10K lines.
Analyzed critical sections only."

## 3. Malformed Input

**Scenario**: Input doesn't match expected format **Response**: Explain format
issue, provide example of correct format **Example**: "Invalid file path format.
Expected: path/to/file.ext"

## 4. Timeout Scenarios

**Scenario**: Operation takes too long to complete **Response**: Report timeout,
suggest next steps **Example**: "Operation timed out after Xs. Last completed:
[action]"

## 5. Partial Success/Failure

**Scenario**: Some operations succeed, others fail **Response**: Clearly
separate successful and failed operations **Example**: "Completed 3/5 tasks.
Failed: [list]. Succeeded: [list]"

## 6. Zero Results

**Scenario**: Valid operation returns no results **Response**: Confirm operation
completed but found nothing **Example**: "Analysis complete. No issues detected
in [scope]."

## Agent-Specific Edge Cases

Each agent may have additional edge cases specific to its domain. These should
be documented after the standard cases.
