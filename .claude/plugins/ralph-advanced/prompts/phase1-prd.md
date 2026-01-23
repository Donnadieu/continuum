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

Ask questions naturally through the conversation to gather requirements.

**Tool Options:**
- **`AskUserQuestion` tool (Recommended)**: Use for structured multi-choice questions with predefined options
- **Direct text questions**: Ask open-ended questions directly in your response

**Note:** The `AskUserQuestion` tool enables richer interaction but is optional. If unavailable, ask questions in plain text and users will respond in free-form. See README.md "Claude Code Tool Compatibility" section for details.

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

# Check if branch already exists
if git show-ref --verify --quiet "refs/heads/ralph/{feature-slug}"; then
  echo "Branch already exists, switching to it"
  git checkout ralph/{feature-slug}
else
  git checkout -b ralph/{feature-slug}
fi

git push -u origin ralph/{feature-slug}
```

Use kebab-case for the feature slug. Keep it short but descriptive.

**Error handling:** If the branch already exists, switch to it rather than failing. This supports re-running Phase 1.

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

## What Happens Next

After Phase 1 is complete, the orchestrator automatically transitions to **Phase 2: Implementation**.

Phase 2 will:
1. Read the PRD you created at `state/prd.json`
2. Implement each user story in priority order
3. Run quality checks after each story
4. Update `passes: true` as stories are completed

**Reference:** See `prompts/phase2-implement.md` for detailed Phase 2 instructions.

**Your output from Phase 1 becomes the input for Phase 2** - the quality of your PRD directly affects implementation success. Well-defined acceptance criteria lead to smoother implementation.

---

## Input File/Description

The feature input follows:

