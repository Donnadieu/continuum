---
name: contract-writer
description:
  Use this skill to write comprehensive contract specifications for functional
  units during feature implementation. This skill should be used when
  implementing new features that need behavioral specifications (TDD approach)
  or when documenting existing code to guide comprehensive testing. The skill
  creates temporary planning artifacts in `.claude/contracts/` that guide
  test-driven development and ensure complete test coverage. Invoke when asked
  to "write a contract", "create contract specifications", "document behavioral
  contracts", or when preparing to write comprehensive tests for a feature.
---

# Contract Writer

## Overview

Write comprehensive contract specifications for functional units using Design by
Contract principles (preconditions, postconditions, invariants). Contracts are
**temporary planning artifacts** stored in `.claude/contracts/[feature-name].md`
that guide test-driven development and ensure comprehensive test coverage during
feature implementation.

**Contract Purpose**: Guide the testing agent to write complete, well-structured
tests that verify all aspects of a functional unit's behavior.

**Contract Lifecycle**: Contracts exist only during feature implementation. Once
tests pass and code is merged, the tests themselves become the permanent
specification.

## Workflow Decision Tree

Choose the appropriate workflow based on the current development stage:

### Workflow A: Pre-Implementation (TDD)

**Use when**:

- ✓ Implementing a NEW feature
- ✓ Code doesn't exist yet
- ✓ Have requirements but no implementation
- ✓ Want contract to guide implementation
- ✓ Need to align on behavior BEFORE coding

### Workflow B: Post-Implementation

**Use when**:

- ✓ Adding tests to EXISTING code
- ✓ Code already exists (written without contracts)
- ✓ Need comprehensive tests for existing feature code
- ✓ Want to formalize implicit contracts before refactoring
- ✓ Adding regression tests

**When in doubt**: Ask the user which workflow they prefer.

## Workflow A: Pre-Implementation (TDD)

Use this workflow when writing contracts BEFORE implementation to guide TDD.

### Phase 1: Requirements Discovery

1. **Understand the problem**

   - Read user stories, requirements, or problem descriptions
   - Identify the business goal and user needs
   - Review related documentation, ADRs, or existing patterns

2. **Ask clarifying questions** (CRITICAL for TDD)

   - What problem are we solving? Get specific about the use case
   - What are the success criteria? How do we know it worked?
   - What are the failure scenarios? What can go wrong?
   - What inputs are expected? Types, ranges, formats
   - What outputs are expected? Return values, side effects, state changes
   - What dependencies exist? External systems, services, data stores
   - What security/auth requirements exist? Access control, validation
   - What edge cases can you think of? Boundary conditions, race conditions
   - What existing patterns should we follow? Conventions in the codebase

   **Note**: Avoid overwhelming users. Start with the most important questions
   and follow up as needed.

3. **Identify the functional unit boundaries**

   - Propose what the functional unit SHOULD be
   - Consider cohesion and coupling principles (see "Identifying Functional
     Units" below)
   - Suggest unit size (function, class, service, module)
   - Explain reasoning for boundaries
   - **Get user confirmation** before proceeding

4. **Propose the interface**
   - Suggest method signatures / public APIs
   - Identify input parameters and types
   - Identify return values and types
   - **Get user confirmation** before writing contract

### Phase 2: Contract Writing

Reference `references/design-by-contract.md` for core concepts (preconditions,
postconditions, invariants, input boundaries).

Use `references/contract-template.md` as the structure for writing contracts.

For each functional unit:

1. **Define preconditions** - What must be true for this operation to make
   sense? What inputs must the caller provide and validate?

2. **Define postconditions** - What guarantees does this unit provide on
   success? What observable effects occur?

3. **Define invariants** - What must NEVER change or be violated? What
   relationships must stay consistent?

4. **Map input boundaries** - For each parameter, define valid/invalid ranges,
   document boundary values

5. **Identify edge cases** - Concurrent access, race conditions, resource
   exhaustion, timeout scenarios, partial failures. **Ask user about scenarios
   you might not see.**

6. **Define error conditions** - What can go wrong? How should each failure be
   handled?

7. **Document dependencies** - What external systems are needed? How do they
   fail?

8. **Provide implementation guidance** - Note any specific patterns to follow,
   reference similar implementations

### Phase 3: Review & Handoff

1. **Write contract document**

   - Save in `.claude/contracts/[feature-name].md`
   - Separate from dev plan (`.claude/plans/[feature-name].md`)
   - Structured for test writer agent to consume

2. **Review completeness**

   - Can someone implement from this contract alone?
   - Are there ambiguities or gaps?
   - Are all edge cases covered?

3. **Collaborate with user**

   - Present contract for review
   - Refine based on feedback

4. **Handoff to implementation**
   - Contract becomes the specification
   - Implementation must satisfy all contract elements
   - Tests will verify contract compliance

## Workflow B: Post-Implementation

Use this workflow when writing contracts for EXISTING code to document behavior.

### Phase 1: Discovery & Understanding

1. **Read the entire codebase context**

   - Start with the entry point (API endpoint, public method, etc.)
   - Follow all call paths and references
   - Identify all dependencies and side effects
   - Map out the complete flow of execution

2. **Identify candidate functional units**

   - Look for cohesive operations
   - Check coupling between components
   - Evaluate whether grouping or splitting is needed (see "Identifying
     Functional Units" below)

3. **Ask clarifying questions**
   - Confirm unit boundaries with the user
   - Understand business logic and constraints
   - Clarify expected behaviors for edge cases
   - Verify understanding of the code's intent

### Phase 2: Contract Writing

Reference `references/design-by-contract.md` for core concepts.

Use `references/contract-template.md` as the structure.

For each functional unit:

1. **Define the unit clearly** - Name it descriptively, document its location,
   state its single clear purpose

2. **Identify all preconditions** (by analyzing code) - What does the code
   assume/validate? What must the caller ensure?

3. **Identify all postconditions** (by analyzing code) - What does this unit
   guarantee? What observable effects occur? Trace through success paths.

4. **Identify invariants** (by analyzing code) - What never changes? What
   relationships must stay consistent?

5. **Map input boundaries** (by analyzing validation logic) - For each
   parameter, identify valid/invalid ranges from code

6. **Document edge cases** (by analyzing error handling) - Concurrent access,
   race conditions, resource exhaustion

7. **Specify error conditions** (by analyzing rescue/catch blocks) - All
   possible failure modes and how each is handled

8. **Provide test guidance** - Suggest specific test scenarios, prioritize
   critical paths, highlight untested code paths

### Phase 3: Document & Handoff

1. **Write contract document** in `.claude/contracts/[feature-name].md`

2. **Handoff to testing agent** - Contract serves as test specification to
   verify existing implementation

## Identifying Functional Units

A **functional unit** is the smallest cohesive piece of code that performs a
complete, meaningful operation and can be tested independently at a meaningful
boundary.

### Core Principle: Test at the Highest Meaningful Boundary

**Always create contracts at the highest meaningful boundary where you can**:

1. Mock or stub upstream dependencies
2. Verify behavior without testing through multiple layers
3. Test the unit's logic in isolation from its callers

**Example**: If you have `API → Controller → Service → Model`, create contracts
at:

- **Model layer** for business logic, validations, scopes
- **Service layer** for complex workflows (which mock the model)
- **Controller layer** ONLY for HTTP concerns (auth, response formatting), NOT
  for re-testing model/service logic

### The Layering Rule (CRITICAL)

**The Problem**: Creating contracts at multiple architectural layers that test
the same underlying behavior.

**The Rule**:

1. **Identify the layer where the behavior ORIGINATES** (usually model/service)
2. **Create the PRIMARY contract at that layer** with comprehensive tests
3. **Higher layers test ONLY their added concerns**, assuming lower layers work

**Example**:

✅ **Model Contract (Primary)**:

- Postcondition: `company.product_line = 'corporate'` sets corporate? to true
- Test: Directly assign value, verify predicate

✅ **Controller Contract (Secondary - HTTP Only)**:

- Postcondition: POST /companies returns 201 with company JSON when valid
- Test: Mock Company.create to return success, verify 201 status and response
  structure
- **Does NOT test**: That product_line assignment actually works (that's the
  model's job)

**Key Question**: If I mock all dependencies, what's left to test? That's the
unit's true responsibility.

### Unit Characteristics

**Good functional units have**:

1. High Cohesion - All elements contribute to a single purpose
2. Loose Coupling - Minimal dependencies on other units
3. Clear Interface - Well-defined inputs and outputs
4. Single Responsibility - Does one thing well
5. Testable at a Meaningful Boundary - Can be verified with mocked dependencies
6. Complete - Performs a meaningful operation from start to finish
7. Non-Overlapping - Does not duplicate testing of lower-level units

### Common Unit Sizes

- **A single function/method** - when it encapsulates one complete operation
- **A group of related functions** - when they work together to complete one
  operation
- **A class** - when its methods collectively provide one cohesive service
- **A service object** - common in Rails, encapsulates one business operation
- **A form object** - handles validation and processing for complex forms
- **A query object** - encapsulates complex database queries
- **An API endpoint handler** - ONLY for HTTP-specific concerns (auth,
  serialization)

### When to Group vs Split

**Group multiple functions/classes into a single unit when**:

1. They cannot be meaningfully tested in isolation
2. They share state that must remain consistent
3. They represent steps in a single workflow
4. Testing them separately would miss critical interactions

**Split a large unit when**:

1. It has multiple distinct responsibilities
2. Different parts can fail independently
3. Different parts have different preconditions/postconditions
4. The unit is too complex to reason about contracts

## Anti-Patterns to Avoid

1. **Vague Contracts**: "Input should be valid" → Instead: "Input must be
   integer in range [1..100]"

2. **Missing Boundaries**: Not specifying edge values → Always document min,
   max, and special values

3. **Implicit Assumptions**: Assuming reader knows context → State all
   assumptions explicitly

4. **Implementation Details**: "Uses Redis for caching" → Focus on "Maintains
   consistent cache state"

5. **Incomplete Error Handling**: Only documenting happy path → Document every
   failure mode

6. **Overlapping Units**: Creating contracts at multiple layers that test the
   same underlying behavior (see Layering Rule above)

7. **Trivial Units**: Contracts for getters/setters → Focus on meaningful
   operations

8. **Untestable Contracts**: Conditions that can't be verified → Ensure
   observability

9. **Database Schema/Migration Contracts**: DO NOT test database schema directly
   (column existence, types, indexes)
   - Focus on testing BEHAVIOR that relies on the schema
   - Test that models can be created/updated with new fields
   - Test that enum methods work correctly
   - Test that scopes return correct results

## Resources

### references/

**contract-template.md** - Detailed format specification for writing contract
documents. Use this template structure when creating contracts.

**design-by-contract.md** - Core Design by Contract concepts (preconditions,
postconditions, invariants, input boundaries, BVA). Reference when writing
contracts to understand the theoretical foundation.

## Notes

- Contracts are written in `.claude/contracts/[feature-name].md` (separate from
  dev plans in `.claude/plans/`)
- Contracts are temporary artifacts - they guide development and testing, then
  the tests become the permanent specification
- Always save contracts in the specified location so the test writer agent can
  find them
- Contracts should be language-agnostic and focus on behavior, not
  implementation
- Be verbose and comprehensive rather than brief and ambiguous
