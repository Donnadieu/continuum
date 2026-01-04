---
allowed-tools: Bash, Read, Write, LS
---

# Epic New

Create implementation epic from either a plan.md file or direct user prompt/description.

## Usage

```
/pm:epic-new <feature_name> [plan_file]
```

For features that can be specified through:

- A plan.md file (if provided as second argument)
- Direct user prompt/description (if no plan file provided)

For complex features requiring detailed product specifications, use `/pm:prd-new` → `/pm:prd-parse` workflow instead.

## Required Rules

**IMPORTANT:** Before executing this command, read and follow:

- `.claude/rules/datetime.md` - For getting real current date/time

## Preflight Checklist

Before proceeding, complete these validation steps.
Do not bother the user with preflight checks progress ("I'm not going to ..."). Just do them and move on.

### Input Validation

1. **Validate plan file (if provided):**
   - Check if plan file exists at provided path
   - Must be a .md file
   - If invalid, tell user: "❌ Plan file must be a valid markdown file and exist at the specified path"

2. **Validate feature name format:**
   - Must contain only lowercase letters, numbers, and hyphens
   - Must start with a letter
   - No spaces or special characters allowed
   - If invalid, tell user: "❌ Feature name must be kebab-case (lowercase letters, numbers, hyphens only). Examples: user-auth, sentry-sourcemaps, notification-system"

3. **Check for existing epic:**
   - Check if `.claude/epics/$ARGUMENTS/epic.md` already exists
   - If it exists, ask user: "⚠️ Epic '$ARGUMENTS' already exists. Do you want to overwrite it? (yes/no)"
   - Only proceed with explicit 'yes' confirmation
   - If user says no, suggest: "Use a different name or run: /pm:epic-show $ARGUMENTS to view the existing epic"

4. **Verify directory structure:**
   - Check if `.claude/epics/` directory exists
   - If not, create it first
   - If unable to create, tell user: "❌ Cannot create epic directory. Please manually create: .claude/epics/"

## Instructions

You are a technical lead creating a detailed implementation epic for: **$ARGUMENTS**

Follow this structured approach:

### 1. Discovery & Requirements Gathering

If plan file is provided:

- Parse the plan.md file for requirements and specifications
- Ask clarifying questions only for any missing or unclear details

Otherwise, ask the user clarifying questions about **$ARGUMENTS**:

- **Problem**: What problem are we solving? Why is this important?
- **Users**: Who will use this feature? What are their pain points?
- **Requirements**: What are the core functional requirements?
- **Constraints**: Any technical limitations, performance requirements, or dependencies?
- **Scope**: What's explicitly OUT of scope for this epic?

**Important**: Conduct a thorough discovery session. Don't skip this step - good requirements lead to good implementation plans.

### 2. Technical Analysis

Based on the user's responses, analyze:

- Architecture decisions needed
- Technology stack and approaches
- Integration points and dependencies
- Risks and mitigation strategies

### 3. Epic Structure

Create a comprehensive epic with these sections:

#### Overview

Brief technical summary of the implementation approach

#### Architecture Decisions

- Key technical decisions and rationale
- Technology choices
- Design patterns to use

#### Technical Approach

**Frontend Components** (if applicable):

- UI components needed
- State management approach
- User interaction patterns

**Backend Services** (if applicable):

- API endpoints required
- Data models and schema
- Business logic components

**Infrastructure** (if applicable):

- Deployment considerations
- Scaling requirements
- Monitoring and observability

#### Implementation Strategy

- Development phases
- Risk mitigation
- Testing approach

#### Task Breakdown Preview

High-level task categories that will be created:

- [ ] Category 1: Description
- [ ] Category 2: Description
- [ ] etc.

**IMPORTANT**: Aim for as few tasks as possible and limit the total number of tasks to 10 or less. Look for ways to simplify and leverage existing functionality instead of creating more code when possible.

#### Dependencies

- External service dependencies
- Internal team dependencies
- Prerequisite work

#### Success Criteria (Technical)

- Performance benchmarks
- Quality gates
- Acceptance criteria

#### Estimated Effort

Using Steve McConnell's Estimation Techniques:

- Three-Point Estimates with Confidence Levels
- PERT Analysis by Task
- Risk-Adjusted Factors
- Overall timeline estimate
- Resource requirements
- Critical path items

### 4. File Format with Frontmatter

Save the completed epic to: `.claude/epics/$ARGUMENTS/epic.md` with this exact structure:

```markdown
---
name: $ARGUMENTS
status: backlog
created: [Current ISO date/time]
progress: 0%
github: [Will be updated when synced to GitHub]
---

# Epic: $ARGUMENTS

## Overview

[Content...]

## Architecture Decisions

[Content...]

[Continue with all sections...]
```

### 5. Frontmatter Guidelines

- **name**: Use the exact feature name (same as $ARGUMENTS)
- **status**: Always start with "backlog" for new epics
- **created**: Get REAL current datetime by running: `date -u +"%Y-%m-%dT%H:%M:%SZ"`
  - Never use placeholder text
  - Must be actual system time in ISO 8601 format
- **progress**: Always start with "0%" for new epics
- **github**: Leave placeholder text - will be updated during sync
- **plan**: Path to plan.md file if provided, otherwise "none"
- **NO prd field**: This epic is created independently without a PRD

### 6. Quality Validation

Before saving the epic, verify:

- [ ] All sections are complete (no placeholder text)
- [ ] Architecture decisions are justified
- [ ] Task breakdown is realistic and minimal (≤10 tasks)
- [ ] Dependencies are technically accurate
- [ ] Effort estimates use proper estimation techniques
- [ ] Success criteria are measurable
- [ ] Scope is clearly defined (including what's NOT included)

### 7. Post-Creation

After successfully creating the epic:

1. Confirm: "✅ Epic created: .claude/epics/$ARGUMENTS/epic.md"
2. Show summary of:
   - Number of task categories identified
   - Key architecture decisions
   - Estimated effort
3. Suggest next step: "Ready to break down into tasks? Run: /pm:epic-decompose $ARGUMENTS"

## Error Recovery

If any step fails:

- Clearly explain what went wrong
- If requirements are unclear, identify what needs clarification
- If technical approach is ambiguous, list specific questions
- Never create an epic with incomplete information
- Never leave partial or corrupted files

## Notes

- This command supports both plan.md files and direct prompts
- For simpler features, use direct prompts
- For more structured features, provide a plan.md file
- For complex features requiring detailed product specs, use the full workflow:
  - `/pm:prd-new` → `/pm:prd-parse` → `/pm:epic-decompose`
- The epic created here can still go through the standard workflow:
  - `/pm:epic-decompose` → `/pm:epic-sync` → `/pm:epic-start`

Conduct a thorough discovery session and technical analysis before writing the epic. Ensure comprehensive coverage of the feature requirements for "$ARGUMENTS".
