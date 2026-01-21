---
name: compound-engineering
description: "Compound Engineering workflow for ralph-advanced pipeline. Implements the Plan → Work → Review → Compound loop where each unit of engineering makes subsequent work easier. Ensures AGENTS.md updates after implementation to codify learnings."
---

# Compound Engineering for Ralph Advanced

Implements Compound Engineering—a development methodology where each unit of work makes subsequent work easier, not harder.

---

## Core Philosophy

**Each unit of engineering work should make subsequent units of work easier—not harder.**

Traditional development accumulates technical debt. Compound engineering inverts this by creating a learning loop where each bug, failed test, or problem-solving insight gets documented and reused.

---

## The Compound Engineering Loop

```
Plan → Work → Review → Compound → (repeat)
```

| Phase | Time | Focus |
|-------|------|-------|
| Plan | 40% | Research, analyze, create detailed implementation plan |
| Work | 20% | Execute the plan systematically with validation |
| Review | 20% | Evaluate quality, identify improvements |
| Compound | 20% | Codify learnings into AGENTS.md and documentation |

---

## Phase 1: Plan (40%)

Before writing any code, create a comprehensive plan.

### Research Checklist

1. **Codebase Analysis**
   - Search for similar patterns and conventions
   - Find related implementations
   - Check existing AGENTS.md files for guidance

2. **Commit History**
   - Use `git log` to understand how related features were built
   - Look for patterns in commit messages

3. **Documentation**
   - Check README, AGENTS.md files
   - Review inline documentation in related files

### Plan Output

Your plan should include:
- Context: What problem does this solve?
- Acceptance criteria: Verifiable checkpoints
- Technical approach: Step-by-step implementation
- Testing strategy: How to verify correctness
- Risks and mitigations: What could go wrong?

---

## Phase 2: Work (20%)

Execute the plan systematically.

### Execution Workflow

1. **Create isolated environment**: Use feature branch
2. **Break into tasks**: Create TODO list from plan
3. **Execute systematically**: One task at a time
4. **Validate continuously**: Run tests after each change
5. **Commit incrementally**: Small, focused commits

### Quality Checks During Work

```bash
# After each meaningful change:
npm run typecheck  # or project equivalent
npm test           # run affected tests
npm run lint       # check code quality
```

### Working Principles

- Follow existing patterns discovered in research
- Run tests after every meaningful change
- If something fails, understand why before proceeding
- Keep changes focused—avoid scope creep

---

## Phase 3: Review (20%)

Before completing, perform comprehensive review.

### Review Checklist

**Code Quality**
- [ ] Follows existing codebase patterns
- [ ] No unnecessary complexity
- [ ] Clear naming matching project conventions
- [ ] No debug code left behind

**Security**
- [ ] No secrets or sensitive data exposed
- [ ] Input validation where needed

**Performance**
- [ ] No obvious performance regressions
- [ ] Efficient database queries (no N+1)

**Testing**
- [ ] Tests cover acceptance criteria
- [ ] Edge cases considered
- [ ] Tests are maintainable

---

## Phase 4: Compound (20%)

**CRITICAL: This phase is required after every implementation.**

After completing work, codify your learnings to help future development.

### What to Compound

1. **Patterns Discovered**
   ```markdown
   ## Pattern: [Name]
   When to use: [context]
   Implementation: [example]
   See: [file reference]
   ```

2. **Decisions Made**
   ```markdown
   ## Decision: [Choice Made]
   Context: [situation]
   Rationale: [why this choice]
   Consequences: [trade-offs]
   ```

3. **Lessons Learned**
   ```markdown
   ## Lesson: [What Went Wrong]
   Symptom: [what was observed]
   Root cause: [actual problem]
   Prevention: [how to avoid in future]
   ```

### Where to Codify Learnings

1. **AGENTS.md** (primary): Project-wide guidance
2. **Subdirectory AGENTS.md**: Specific guidance for subsystems
3. **progress.txt Codebase Patterns**: Consolidated reusable patterns

### AGENTS.md Update Checklist

After implementation, check if any of these should be added to AGENTS.md:

- [ ] New API patterns or conventions discovered
- [ ] Gotchas or non-obvious requirements encountered
- [ ] Dependencies between files identified
- [ ] Testing approaches learned
- [ ] Configuration or environment requirements found

### Questions to Ask

- What did I learn that others should know?
- What mistake did I make that can be prevented?
- What pattern did I discover or create?
- What decision was made and why?

---

## Integration with Ralph Advanced

### After Phase 2 (Implementation)

When Ralph Simple completes implementation, the compound phase ensures:

1. **AGENTS.md is updated** with any new patterns or learnings
2. **progress.txt** captures story-specific details
3. **Codebase Patterns section** gets general learnings

### Triggering Compound Phase

Compound should happen:
- After completing each user story
- After fixing code review issues
- After resolving QA findings
- Before marking any story as `passes: true`

### Example AGENTS.md Update

After implementing a new API endpoint:

```markdown
## API Patterns

### Endpoint Structure
When creating new API endpoints in `backend/api/v1/`:
- Use `@router.get()` / `@router.post()` decorators
- Return Pydantic response models
- Use dependency injection for services
- See `backend/api/v1/entities.py` for example
```

---

## Key Principles

1. **Prefer duplication over wrong abstraction**: Simple, clear code beats complex abstractions
2. **Document as you go**: Learnings captured immediately, not forgotten
3. **Quality compounds**: High-quality code is easier to modify
4. **Systematic beats heroic**: Consistent processes beat individual heroics
5. **Knowledge should be codified**: AGENTS.md captures institutional knowledge

---

## Success Metrics

You're doing compound engineering well when:

- Each feature takes less effort than the last similar feature
- Bugs become one-time events (documented and prevented)
- New agents can be productive quickly (guidance is accessible)
- Code reviews surface fewer issues (patterns are established)
- Technical debt decreases over time (learnings compound)

---

## Required Actions

**MANDATORY:** After completing any implementation work:

1. Review what was learned during implementation
2. Identify reusable patterns or gotchas
3. Update relevant AGENTS.md file(s)
4. Update progress.txt Codebase Patterns section if generally applicable

**This is not optional.** The compound phase is what differentiates this methodology from traditional development. Skip it and you're just accumulating technical debt.
