# Design by Contract (DbC) Core Concepts

Design by Contract, introduced by Bertrand Meyer, formalizes interface
specifications through three key elements:

## Preconditions

Requirements that MUST be met before a unit of code executes.

- **Responsibility**: The **caller/client**
- **If violated**: The bug is in the calling code

**Examples**:

- Input parameters must not be null
- Array indices must be within bounds
- User must be authenticated
- Database connection must be established

## Postconditions

Guarantees that the unit of code MUST fulfill after execution (if preconditions
were met).

- **Responsibility**: The **implementation/supplier**
- **If violated**: The bug is in the implementation

**Examples**:

- Return value is within expected range
- Database record was created/updated
- Email was sent
- File was written to disk
- State transitions completed correctly

## Invariants

Conditions that MUST remain true throughout the lifetime of an object/system.

- Must be true before and after every public operation

**Examples**:

- Balance cannot be negative (bank account)
- List size equals number of elements
- Cache and database are synchronized
- User has consistent role permissions

## Input Boundaries

Input boundaries define the edges of valid input ranges and are critical for
comprehensive testing.

### Boundary Value Analysis (BVA) Points

For each input variable, identify:

1. **Minimum value** - the smallest valid input
2. **Just below minimum** - invalid, should be rejected
3. **Just above minimum** - valid, edge case
4. **Nominal value** - typical valid input
5. **Just below maximum** - valid, edge case
6. **Maximum value** - the largest valid input
7. **Just above maximum** - invalid, should be rejected

### Input Categories

- **Valid inputs**: Within specified ranges and constraints
- **Invalid inputs**: Outside ranges, wrong types, malformed
- **Boundary inputs**: At the edges of valid/invalid
- **Special values**: null, empty, zero, infinity, etc.

## Fault Attribution

- **Precondition violated** → Bug in caller
- **Postcondition violated** → Bug in implementation
- **Invariant violated** → Bug in system design

## Key Principles

### 1. Contracts are Abstract, Tests are Concrete

- **Contract**: "User must be authenticated"
- **Test**: "Given an unauthenticated user with ID 123, when calling endpoint,
  expect 401 Unauthorized"

Contracts describe **all possible cases** abstractly. Tests verify **specific
cases** concretely.

### 2. Contracts Specify WHAT, Not HOW

**Good (Specifies Behavior)**:

- "Must return user record with updated email within 5 seconds"
- "Must send exactly one email notification"
- "Must atomically update both cache and database"

**Bad (Specifies Implementation)**:

- "Must use Redis for caching"
- "Must use Sidekiq to enqueue email job"
- "Must wrap in transaction using ActiveRecord"

### 3. Completeness Over Conciseness

Better to be verbose and comprehensive than brief and ambiguous:

- Document every assumption
- List every edge case
- Specify every error condition
- Over-communicate rather than under-communicate

### 4. Language-Agnostic Approach

Contracts are expressed in plain English with precise technical terms:

- Avoid language-specific syntax
- Focus on semantics, not syntax
- Use standard terminology (null, array, etc.)
- Specify behavior, not implementation
