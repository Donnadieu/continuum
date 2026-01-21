---
name: prd
description: "Generate a Product Requirements Document (PRD) for ralph-advanced workflow. Ask unlimited clarifying questions until requirements are fully understood. Outputs state/prd.json in Ralph Simple format."
---

# PRD Generator for Ralph Advanced

Create detailed Product Requirements Documents through iterative questioning until requirements are crystal clear.

---

## The Job

1. Receive a feature description from the user
2. **Ask questions one at a time until requirements are fully understood** (no limit)
3. Generate a structured PRD with user stories
4. Save to `state/prd.json` in Ralph Simple format

**Important:** Do NOT start implementing. Just create the PRD.

---

## Step 1: Iterative Clarification

### Philosophy

Ask as many questions as needed to fully understand the feature. **There is no limit.** Stop only when you have enough information to write unambiguous user stories with clear acceptance criteria.

### Question Strategy

Use the `AskUserQuestion` tool to ask **one question at a time**. This allows:
- Follow-up questions based on answers
- Deeper exploration of complex areas
- Natural conversation flow

### Question Types

1. **Problem/Goal Questions**
   - What specific problem does this solve?
   - Who experiences this problem?
   - What happens today without this feature?

2. **Scope Questions**
   - What must be included in the first version?
   - What should explicitly NOT be included?
   - Are there existing patterns to follow?

3. **Implementation Questions**
   - Are there UI changes involved?
   - What data needs to be stored?
   - What integrations are required?

4. **Acceptance Questions**
   - How will we know it's working correctly?
   - What edge cases need handling?
   - What errors should be handled gracefully?

### Question Format

When using `AskUserQuestion`:

```json
{
  "questions": [
    {
      "question": "What is the primary problem this feature solves?",
      "header": "Problem",
      "options": [
        {"label": "Option A", "description": "Detailed description"},
        {"label": "Option B", "description": "Detailed description"},
        {"label": "Custom answer", "description": "Type your own response"}
      ],
      "multiSelect": false
    }
  ]
}
```

**Important:** Always include a "Custom answer" or "Other" option to allow free-form responses. Users can type their own answer.

### When to Stop Asking

Stop when you can answer YES to all of these:
- [ ] I understand the core problem being solved
- [ ] I know what's in scope and out of scope
- [ ] I can write specific, verifiable acceptance criteria
- [ ] I know if there are UI changes (for browser verification)
- [ ] Edge cases and error handling are understood

---

## Step 2: Generate PRD

### User Story Structure

Each story needs:
- **id:** `US-001`, `US-002`, etc.
- **title:** Short descriptive name
- **description:** "As a [user], I want [feature] so that [benefit]"
- **acceptanceCriteria:** Array of verifiable checklist items
- **priority:** Number (1 = highest priority)
- **passes:** Always `false` initially
- **notes:** Empty string initially

### User Story Guidelines

1. **Keep stories small** - Each should be completable in one focused session
2. **Make criteria verifiable** - "Button shows confirmation" not "Works correctly"
3. **Include type checks** - Every story should include "Typecheck passes"
4. **Include browser verification** - For UI stories, add "Verify in browser using dev-browser skill"

---

## Step 3: Output Format

Save to `state/prd.json`:

```json
{
  "project": "{Feature Name}",
  "branchName": "ralph/{feature-slug}",
  "description": "{Brief description of the feature}",
  "userStories": [
    {
      "id": "US-001",
      "title": "{Short title}",
      "description": "As a {user}, I want {feature} so that {benefit}.",
      "acceptanceCriteria": [
        "Specific verifiable criterion",
        "Another criterion",
        "Typecheck passes"
      ],
      "priority": 1,
      "passes": false,
      "notes": ""
    }
  ]
}
```

### Branch Naming

- Format: `ralph/{feature-slug}`
- Use kebab-case
- Keep it short but descriptive
- Examples: `ralph/task-priority`, `ralph/user-auth`, `ralph/dark-mode`

---

## Example Conversation Flow

**User:** Create a PRD for adding dark mode to the app

**Assistant:** (uses AskUserQuestion)
> What is the scope of dark mode support?
> - System-wide (all pages and components)
> - Specific pages only
> - Just the main dashboard
> - Custom answer

**User:** System-wide

**Assistant:** (uses AskUserQuestion)
> How should the user toggle dark mode?
> - System preference detection only
> - Manual toggle in settings
> - Both (system default with manual override)
> - Custom answer

**User:** Both

**Assistant:** (uses AskUserQuestion)
> Should dark mode preference persist across sessions?
> - Yes, save to user profile (requires backend)
> - Yes, save to localStorage (frontend only)
> - No persistence needed
> - Custom answer

**User:** LocalStorage is fine

**Assistant:** (uses AskUserQuestion)
> Are there any specific components that need special attention for dark mode?
> - Custom answer

**User:** The data tables have custom styling that might need work

**Assistant:** I now have enough information. Let me generate the PRD...

---

## Checklist Before Saving

- [ ] Asked enough questions to understand the full scope
- [ ] User stories are small and independently completable
- [ ] Acceptance criteria are specific and verifiable
- [ ] UI stories include browser verification criterion
- [ ] All stories include "Typecheck passes"
- [ ] Branch name follows `ralph/{feature-slug}` format
- [ ] Saved to `state/prd.json` in correct format
