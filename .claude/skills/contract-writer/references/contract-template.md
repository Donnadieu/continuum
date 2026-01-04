# Contract Specification Format

Contracts are written as separate documents in
`.claude/contracts/[feature-name].md`.

The contract document is separate from the dev plan (which lives in
`.claude/plans/[feature-name].md`) and is specifically structured for the test
writer agent to consume.

Each functional unit should have a contract specification in this format:

```markdown
## Unit: [Name of the functional unit]

**Location**: [file paths, line numbers, relevant code references]

**Purpose**: [One-sentence description of what this unit does]

**Responsibility Level**: [Function | Class | Module | Service | Endpoint]

---

### Preconditions

What MUST be true before this unit executes:

1. [Precondition 1]

   - **Boundary**: [Specific valid range or constraint]
   - **Validation**: [How to verify this condition]
   - **Failure Mode**: [What happens if violated]

2. [Precondition 2] ...

### Postconditions

What this unit GUARANTEES after successful execution:

1. [Postcondition 1]

   - **Observable Effect**: [How to verify this was achieved]
   - **Success Criteria**: [What defines success]

2. [Postcondition 2] ...

### Invariants

What MUST remain true throughout execution:

1. [Invariant 1]

   - **Consistency Requirement**: [What stays consistent]
   - **Verification**: [How to check this remains true]

2. [Invariant 2] ...

### Input Boundaries

For each input parameter/variable:

**[Parameter Name]** ([Type])

- **Valid Range**: [min..max] or [enumerated values]
- **Boundary Cases**:
  - Minimum: [value]
  - Just above minimum: [value]
  - Nominal: [value]
  - Just below maximum: [value]
  - Maximum: [value]
- **Invalid Cases**:
  - Below minimum: [value] → [expected behavior]
  - Above maximum: [value] → [expected behavior]
  - Null/Empty: [expected behavior]
  - Special cases: [e.g., negative for unsigned, etc.]

### Edge Cases & Special Scenarios

1. [Edge case 1]: [Description and expected behavior]
2. [Edge case 2]: [Description and expected behavior] ...

### Error Conditions

What can go wrong and how the unit should respond:

1. **Error**: [Error condition]
   - **Trigger**: [What causes this error]
   - **Expected Response**: [How unit should handle it]
   - **Observable Effect**: [What external systems observe]

### Dependencies

External systems this unit depends on:

- **[Dependency 1]**: [What it provides, failure modes]
- **[Dependency 2]**: [What it provides, failure modes]

### State Transitions (if applicable)

If this unit manages state:
```

[Initial State] → [Action] → [Final State]

```

- **Initial State Requirements**: [What must be true]
- **Transition Guarantees**: [What happens during transition]
- **Final State Guarantees**: [What must be true after]

---

### Test Guidance

**Happy Path Tests** (minimum required):
1. [Test scenario 1]: [What to verify]
2. [Test scenario 2]: [What to verify]

**Failure Path Tests** (minimum required):
1. [Test scenario 1]: [What failure to induce and verify]
2. [Test scenario 2]: [What failure to induce and verify]

**Boundary Tests** (minimum required):
1. [Each boundary identified in Input Boundaries section]

**Edge Case Tests**:
1. [Each edge case identified above]

**Integration Tests** (if dependencies exist):
1. [Test interaction with Dependency 1]
2. [Test failure mode of Dependency 2]

---

### Notes

- [Any additional context, assumptions, or clarifications]
- [Known limitations or planned improvements]
- [References to related functional units]

```
