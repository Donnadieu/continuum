---
description: Commit current changes (auto-mode)
---

## Behavior

This is an automated commit command for Ralph Simple. It commits without user confirmation (no auto-push - orchestrator controls push timing).

### Step 1: Check Repository State

- [ ] Run `git status`, `git diff --cached`, `git diff`, and `git log --oneline -5` in parallel
- [ ] Review all changes and determine if this is a simple or complex change
- [ ] If there are no changes to commit, report "Nothing to commit" and exit

### Step 2: Draft Commit Message

- [ ] Write title (50 chars max, imperative mood)
- [ ] Write body following style guidelines below
- [ ] Keep it concise (no "First pass"/"Second pass" iterations)

### Step 3: Commit

- [ ] Stage all relevant files with `git add`
- [ ] Commit immediately using HEREDOC format
- [ ] Use `--no-gpg-sign` if GPG signing fails
- [ ] Do NOT push - orchestrator controls push timing

## Commit Message Style

**Structure:**

- Title: 50 characters max, imperative mood (e.g., "Add", "Fix", "Refactor")
- Body: Lines wrapped at 72 characters, explain what and why (not how)

**Simple changes:** State what changed in one sentence, then briefly explain why
in one sentence. Prefer brevity over completeness when the change is
self-explanatory.

**Complex changes:**

1. Describe the problem or current state that motivated the change
2. Explain what was changed to solve it
3. State the benefits achieved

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

## Key Requirements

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

- Only commit staged/modified files, never create empty commits
- If pre-commit hooks modify files, amend the commit to include them
- Never include any co-author trailers, AI attribution, or references to Claude Code
- Write commit messages as if they were written entirely by the human developer
- Use `--no-gpg-sign` flag if GPG signing fails

## Example

```bash
git add -A
git commit --no-gpg-sign -m "$(cat <<'EOF'
Add user validation endpoint

This commit adds a new `/api/validate` endpoint that checks user
credentials before allowing access to protected resources. The
endpoint returns a 401 status for invalid tokens.
EOF
)"
# No auto-push - commit only, orchestrator controls push timing
```
