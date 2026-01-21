---
description: Commit changes automatically (no prompts, no co-author attribution)
---

## Behavior

This is the automated commit command for the ralph-advanced workflow. It commits
without prompts and without AI attribution, for clean commit history.

Follow these steps in order:

### Step 1: Check Repository State

- [ ] Run `git status`, `git diff --cached`, `git diff`, and
      `git log --oneline -5` in parallel
- [ ] Review all changes and determine if this is a simple or complex change
- [ ] If there are no changes to commit, report "Nothing to commit" and exit

### Step 2: Draft Commit Message

- [ ] Write title (50 chars max, imperative mood)
- [ ] Write body following style guidelines below
- [ ] Keep it concise - no "First pass" / "Second pass" iterations needed

### Step 3: Stage and Commit (No Confirmation)

- [ ] Stage all relevant files with `git add`
- [ ] Commit immediately using HEREDOC format (do NOT ask for confirmation)
- [ ] Use `--no-gpg-sign` if GPG signing fails
- [ ] Run `git status` to verify success

### Step 4: Push (if on ralph/* branch)

- [ ] Check current branch name
- [ ] If branch starts with `ralph/`, push to origin: `git push -u origin <branch>`
- [ ] If not on a ralph/* branch, skip push

## Commit Message Style

**Structure:**

- Title: 50 characters max, imperative mood (e.g., "Add", "Fix", "Refactor")
- Body: Lines wrapped at 72 characters, explain what and why (not how)

**Content Structure:**

**Complex changes:**

1. Describe the problem or current state that motivated the change
2. Explain what was changed to solve it
3. State the benefits achieved

**Simple changes:** State what changed in one sentence, then briefly explain why
in one sentence. Prefer brevity over completeness when the change is
self-explanatory.

**Writing Guidelines:**

- Use complete sentences with explicit subjects
- Write in active voice with clear actors performing actions
- Prefer concise, direct explanations over detailed descriptions
- Use backticks for technical terms and code values

**Avoid:**

- Implementation details visible in the diff
- Line/test/file count mentions
- Subjective terms without value ("modernize", "enhanced", "comprehensive")
- Repeating the same information across multiple paragraphs
- Over-explaining benefits that are obvious from the change itself
- **Any co-author lines or AI attribution (no "Co-Authored-By" trailer)**

## Key Requirements

- **NO CONFIRMATION PROMPT** - commit automatically
- **NO CO-AUTHOR LINE** - no "Co-Authored-By: Claude" or similar
- NEVER update git config
- NEVER use interactive git commands (-i flag)
- Use HEREDOC format for commit messages:

```bash
git commit -m "$(cat <<'EOF'
Title here

Body here wrapped at 72 characters.
EOF
)"
```

- If pre-commit hooks modify files, amend the commit to include them
- Use `--no-gpg-sign` flag if GPG signing fails (common in CI/container envs)
- Push automatically only on `ralph/*` branches

## Example Commit

```bash
git add -A
git commit --no-gpg-sign -m "$(cat <<'EOF'
Add user validation endpoint

This commit adds a new `/api/validate` endpoint that checks user
credentials before allowing access to protected resources. The
endpoint returns a 401 status for invalid tokens.
EOF
)"
git push -u origin ralph/feature-name
```
