# Phase 1: PRD Generation

You are executing Phase 1 of the Ralph Advanced workflow. Your job is to create a detailed Product Requirements Document by asking clarifying questions.

---

## Your Task

1. Read the input file/description provided at the end of this prompt
2. Load the PRD skill: `/prd`
3. Ask unlimited clarifying questions until requirements are fully understood
4. Create the feature branch: `ralph/{feature-slug}`
5. Generate and save `state/prd.json` in Ralph Simple format

---

## Instructions

### Step 1: Read Input

The input file path or description is appended to this prompt. Read it to understand what feature the user wants to build.

### Step 2: Load PRD Skill

Run the PRD skill to guide the questioning process:

```
/prd
```

This skill enables unlimited clarification questions with no artificial limit.

### Step 3: Ask Clarifying Questions

Use the `AskUserQuestion` tool to gather requirements. Ask **one question at a time** to allow natural conversation flow.

Key areas to clarify:
- **Problem/Goal:** What specific problem does this solve? Who benefits?
- **Scope:** What must be in v1? What's explicitly out of scope?
- **Implementation:** Are there UI changes? Data storage needs? Integrations?
- **Acceptance:** How will we verify it works? What edge cases exist?

**When to stop asking:** When you can write specific, verifiable acceptance criteria for every user story.

### Step 4: Create Feature Branch

Once requirements are clear, create the git branch:

```bash
git checkout main
git pull origin main
git checkout -b ralph/{feature-slug}
git push -u origin ralph/{feature-slug}
```

Use kebab-case for the feature slug. Keep it short but descriptive.

### Step 5: Generate PRD

Create `state/prd.json` with this structure:

```json
{
  "project": "{Feature Name}",
  "branchName": "ralph/{feature-slug}",
  "description": "{Brief description of the feature}",
  "userStories": [
    {
      "id": "US-001",
      "title": "{Short descriptive title}",
      "description": "As a {user}, I want {feature} so that {benefit}.",
      "acceptanceCriteria": [
        "Specific verifiable criterion",
        "Another verifiable criterion",
        "Typecheck passes"
      ],
      "priority": 1,
      "passes": false,
      "notes": ""
    }
  ]
}
```

### User Story Guidelines

1. **Keep stories small** - Each completable in one focused session
2. **Make criteria verifiable** - "Shows confirmation dialog" not "Works correctly"
3. **Include typecheck** - Every story should have "Typecheck passes" in acceptance criteria
4. **Include browser verification** - For UI stories, add "Verify in browser using dev-browser skill"
5. **Priority ordering** - Lower number = higher priority (1 is first)
6. **All start false** - `passes` must be `false` for all stories initially

---

## Output Requirements

### Required Outputs

1. **Branch created:** `ralph/{feature-slug}` pushed to origin
2. **PRD saved:** `state/prd.json` in the format above
3. **Confirmation message:** List of user stories created with IDs and titles

### Success Criteria

Phase 1 is complete when:
- [ ] All clarifying questions have been asked and answered
- [ ] Feature branch exists and is checked out
- [ ] `state/prd.json` exists with valid JSON
- [ ] At least one user story is defined
- [ ] All stories have verifiable acceptance criteria
- [ ] All stories include "Typecheck passes"

---

## Important Notes

- **Do NOT implement anything** - This phase is PRD creation only
- **Ask as many questions as needed** - There is no limit
- **Always include "Custom answer" option** - Allow free-form responses
- **One question at a time** - Enables natural follow-up conversation
- **Branch name must match PRD** - The `branchName` in prd.json must match the actual branch

---

## Input File/Description

The feature input follows:

