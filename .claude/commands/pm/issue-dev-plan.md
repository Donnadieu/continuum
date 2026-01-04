---
allowed-tools: Bash, Read, Write, LS, Grep, Glob
---

# Issue Dev Plan

Create a comprehensive developer handoff document following Ryan Singer's "Systemizing Kick-Off" methodology.

## Usage

```
/pm:issue-dev-plan <issue_number>
/pm:issue-dev-plan <issue_number> --output tmp/
/pm:issue-dev-plan <issue_number> --parallel-analysis
```

## Quick Check

1. **Find local task file:**
   - First check if `.claude/epics/*/$ARGUMENTS.md` exists (new naming)
   - If not found, search for file containing `github:.*issues/$ARGUMENTS` in frontmatter (old naming)
   - If not found: "❌ No local task for issue #$ARGUMENTS. Run: /pm:import first"

2. **Check for existing plan:**
   ```bash
   test -f tmp/$ARGUMENTS-dev-plan.md && echo "Dev plan already exists. Overwrite? (yes/no)"
   ```

## Instructions

### 1. Read Issue Context

Read local task file to understand:

- Problem description
- Goals and constraints
- Technical requirements
- Acceptance criteria
- Effort estimate

Get issue details:

```bash
gh issue view $ARGUMENTS --json title,body,labels,assignees
```

### 2. Analyze Codebase

**Research similar patterns:**

- Search for similar implementations in the codebase
- Identify existing patterns to follow
- Find related configuration (feature flags, migrations, etc.)
- Review relevant test patterns

**Identify affected areas:**

- Which models/controllers/services will change?
- Which database tables need modifications?
- Which UI components are impacted?
- Which tests need updates?

### 3. Create Dev Handoff Document

Get current datetime: `date -u +"%Y-%m-%dT%H:%M:%SZ"`

Create `tmp/$ARGUMENTS-dev-plan.md` (or specified output path):

````markdown
# Dev Handoff Document

Ticket: $ARGUMENTS

## 1. Read the Pitch

**Problem**: {Clear 1-2 sentence problem statement}

**Solution**: {Clear 1-2 sentence solution approach}

**Goal**: {What success looks like}

**Context**: {Business justification, user pain, or why this matters now}

**Risk**: {Bucket A/B/C classification} - {Low/Medium/High} risk

## 2. Brain Dump

{Raw unfiltered implementation thoughts as bullet points}

- First thought about implementation
- Edge case to consider
- Technical concern
- Question about existing code
- Idea for testing approach
- Note about deployment
- Potential gotcha
- Reference to similar code
- {etc - be thorough, not polished}

## 3. Affinitize (Group Related Work)

🟢 **Scope 1: {Descriptive Name}**

- Task bullet
- Task bullet
- Task bullet

🟢 **Scope 2: {Descriptive Name}**

- Task bullet
- Task bullet

🟢 **Scope 3: {Descriptive Name}**

- Task bullet

{Continue for all scopes}

## 4. Named Scopes of Work

{Short list with emojis}

- {Scope Name 1} 🟢
- {Scope Name 2} 🟢
- {Scope Name 3} 🟢
- {Scope Name 4} 🟢

## 5. Risky Scopes (Flagged)

{Either list risky scopes OR explain why this is low risk}

**Option A - If there are risks:**
🔴 **Risky Scope: {Name}**

- Why risky: {explain}
- Mitigation: {how to address}

**Option B - If low risk:**
**None!** All scopes are low risk.

**Why This Is Low Risk:**

- ✅ {Reason 1}
- ✅ {Reason 2}
- ✅ {Reason 3}

**Comparison to Similar Work:**
{If applicable, compare complexity/risk to related tickets}

## 6. Review Schedule

**Pre-Implementation Review:**

- **{Review Type}** (Optional/Required)
  - Attendees: {who}
  - Duration: {time}
  - Agenda: {what to discuss}
  - Deliverable: {what's decided}

**Mid-Implementation Review:**

- **Code Review** - After {milestone} complete
  - Reviewer: {who}
  - Focus: {what to check}

**Post-Deployment Review:**

- **Monitoring Check-in** - {timeframe} after deploy
  - Focus: {metrics/logs to check}

**Note**: {Any notes about when reviews are/aren't needed}

## Technical Details

### Current Implementation (To Be Replaced)

```{language}
# {file_path}:{line_numbers}
{Current code that will be changed}
```
````

**Usage:**

```{language}
# {file_path}:{line_numbers}
{How current code is used}
```

### {Technical Detail Section 1} (e.g., Migration)

```{language}
# {file_path}
{Code example}
```

### {Technical Detail Section 2} (e.g., Code Change)

**Before:**

```{language}
# {file_path}
{Old code}
```

**After:**

```{language}
# {file_path}
{New code}
```

### {Technical Detail Section 3} (e.g., Test Changes)

**Before:**

```{language}
# {test_file_path}
{Old test approach}
```

**After:**

```{language}
# {test_file_path}
{New test approach}
```

**New Spec:**

```{language}
# {test_file_path}
{Additional test coverage}
```

## Rollback Plan

If something breaks:

1. **Immediate**: {First action}

   ```bash
   {Command to revert}
   ```

2. **Database**: {If applicable}

   ```bash
   {Migration rollback command}
   ```

3. **Verify**: {How to confirm rollback worked}

4. **Monitor**: {What to check}

**Recovery Time**: {estimate}

**Risk of Needing Rollback**: {Very low/Low/Medium/High}

## Success Criteria

{Checklist format}

- ✅ {Criterion 1}
- ✅ {Criterion 2}
- ✅ {Criterion 3}
- ✅ All tests pass
- ✅ Code reviewed and approved
- ✅ Successfully deployed to production
- ✅ Zero regressions
- ✅ {Monitoring criterion}
- ✅ {Team notification criterion}

## Open Questions (Answer Before Implementation)

1. **{Question 1}**: {Context/why this matters}

2. **{Question 2}**: {Context}

3. **{Question 3}**: {Context}

## Business Context

**Why {affected users/team} {verb}:**

{Quote or explanation of user pain point}

**Key insight**: {Important takeaway}

**Implication**: {What this means for the solution}

## Comparison to {Related Work}

{If applicable - compare to similar tickets to justify approach/effort}

| Aspect         | {Ticket A} | This Ticket |
| -------------- | ---------- | ----------- |
| {Metric 1}     | {value}    | {value}     |
| {Metric 2}     | {value}    | {value}     |
| Risk           | {level}    | {level}     |
| Effort         | {hours}    | {hours}     |
| Recommendation | {decision} | {decision}  |

## Why This Ticket Is Worth Doing

{Bulleted justification}

- **{Reason 1}** - {details}
- **{Reason 2}** - {details}
- **{Reason 3}** - {details}
- **{Reason 4}** - {details}

---

**Estimated Total Effort**: {X hours} over {Y days}

**Risk Level**: {Low/Medium/High} ({Bucket A/B/C} complexity{, additional context})

**Recommendation**: {Proceed immediately/Defer/Needs architecture review/etc}

---

**Created**: {timestamp}
**Author**: Claude (AI Agent)

```

### 4. Optionally Create Parallel Analysis

If `--parallel-analysis` flag is present:
- Run the same logic as `/pm:issue-analyze`
- Create analysis file alongside dev plan
- Reference analysis in dev plan's "Scopes" section

### 5. Validate Plan

Check that plan includes:
- ✅ Concise "Read the Pitch" (not verbose prose)
- ✅ Raw "Brain Dump" section
- ✅ Grouped work in "Affinitize" section
- ✅ Explicit "Risky Scopes" section
- ✅ Code examples in "Technical Details"
- ✅ Step-by-step "Rollback Plan"
- ✅ "Open Questions" section
- ✅ "Business Context" section

### 6. Output

```

✓ Development plan created for issue #$ARGUMENTS

📍 Plan location: tmp/$ARGUMENTS-dev-plan.md

📊 Plan Summary:
Risk Level: {Low/Medium/High}
Scopes: {count}
Estimated effort: {total_hours}h

🎯 Scopes:

1.  {Scope 1 name}
2.  {Scope 2 name}
3.  {Scope 3 name}

⚠️ Risky Scopes:
{List risky scopes OR "None - low risk"}

❓ Open Questions:

- {Question 1}
- {Question 2}

Next steps:

1.  Review plan: cat tmp/$ARGUMENTS-dev-plan.md
2.  Answer open questions
3.  Start implementation: /pm:issue-start $ARGUMENTS

```

## Options

- `--output <path>`: Save plan to different location (default: `tmp/`)
- `--parallel-analysis`: Also create parallel work stream analysis
- `--bucket <A|B|C>`: Force specific bucket classification (config/code/database)

## Error Handling

- "❌ {What failed}: {How to fix}"
- Provide helpful suggestions
- Continue with partial plan if possible

## Important Notes

- Follow **Systemizing Kick-Off** methodology (Ryan Singer)
- **Brain dump first** - don't polish thoughts, just capture everything
- **Affinitize** - group related work, don't worry about order yet
- **Name the scopes** - short, memorable names
- **Flag risky scopes** - explicit is better than implicit
- **Code examples over prose** - show, don't tell
- **Open questions** - capture unknowns upfront
- **Business context** - always explain why this matters
- Be **scannable** - use emojis, bullets, tables
- Be **realistic** about time estimates
- Be **honest** about risks
- Follow `/rules/datetime.md` for timestamps
```
