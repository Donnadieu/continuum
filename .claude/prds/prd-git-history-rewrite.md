# PRD: Git History Rewrite for Attribution Consistency

## Introduction

Rewrite the repository's git history to establish consistent author attribution across all 301 commits. Currently, commits are spread across multiple email addresses due to development occurring in different environments (local, Replit, container). This one-time operation will unify all commits under a single identity and GPG-sign them for verification, while preserving all file contents exactly as-is.

## Goals

- Unify author attribution: Change all commits to `Omar Donnadieu M <donnadieu.86@gmail.com>`
- Remove AI co-author markers: Strip `Co-Authored-By: Claude` and similar patterns from commit messages
- GPG-sign all commits for cryptographic verification
- Preserve original commit messages (except AI attribution lines)
- Preserve all file contents with zero changes
- Ensure safe rollback capability before execution

## User Stories

### US-001: Create Backup Branch
**Description:** As a repository owner, I need a backup of the current history so I can restore it if anything goes wrong.

**Acceptance Criteria:**
- [ ] Create local branch `backup-before-rewrite` from current HEAD
- [ ] Push backup branch to remote origin
- [ ] Verify backup branch exists on remote with `git ls-remote`

### US-002: Test Rollback Procedure
**Description:** As a repository owner, I need to verify the rollback procedure works before making destructive changes.

**Acceptance Criteria:**
- [ ] Document rollback steps in executable form
- [ ] Test rollback on a test branch (not main)
- [ ] Confirm rollback restores original commit SHAs
- [ ] Document rollback test results

### US-003: Create History Rewrite Script
**Description:** As a repository owner, I need a script that rewrites author info, strips AI attribution, and GPG-signs commits.

**Acceptance Criteria:**
- [ ] Script changes author/committer name to `Omar Donnadieu M`
- [ ] Script changes author/committer email to `donnadieu.86@gmail.com`
- [ ] Script removes lines matching `Co-Authored-By: Claude*`
- [ ] Script removes lines matching `Generated with [Claude Code]*`
- [ ] Script GPG-signs each commit with configured key
- [ ] Script preserves all other commit message content

### US-004: Execute History Rewrite
**Description:** As a repository owner, I want to run the rewrite script on the full repository history.

**Acceptance Criteria:**
- [ ] Run script from host machine (not container) for GPG access
- [ ] All 301 commits processed without error
- [ ] Script completes without GPG passphrase failures

### US-005: Verify Rewrite Results
**Description:** As a repository owner, I need to spot-check that the rewrite succeeded before force pushing.

**Acceptance Criteria:**
- [ ] `git log --format="%ae" | sort | uniq` shows only `donnadieu.86@gmail.com`
- [ ] `git diff backup-before-rewrite --stat` shows no file changes
- [ ] `git log --show-signature -1` shows valid GPG signature
- [ ] Visual spot-check of 3-5 random commits confirms correct attribution

### US-006: Force Push Rewritten History
**Description:** As a repository owner, I want to push the rewritten history to the remote repository.

**Acceptance Criteria:**
- [ ] Use `--force-with-lease` for safer force push
- [ ] All branches updated on remote
- [ ] Remote history reflects new commit SHAs

### US-007: Cleanup Git Artifacts
**Description:** As a repository owner, I want to clean up temporary artifacts created by the rewrite process.

**Acceptance Criteria:**
- [ ] Remove `.git/refs/original/` backup refs
- [ ] Expire reflog entries
- [ ] Run garbage collection to reclaim space

## Functional Requirements

- FR-1: The script MUST change author name to `Omar Donnadieu M` for all commits
- FR-2: The script MUST change author email to `donnadieu.86@gmail.com` for all commits
- FR-3: The script MUST change committer name to `Omar Donnadieu M` for all commits
- FR-4: The script MUST change committer email to `donnadieu.86@gmail.com` for all commits
- FR-5: The script MUST remove lines containing `Co-Authored-By: Claude` from commit messages
- FR-6: The script MUST remove lines containing `Generated with [Claude Code]` from commit messages
- FR-7: The script MUST GPG-sign each commit using key `02222777F326E42FBC8B2468ABAFD67086BDA7E0`
- FR-8: The script MUST NOT modify any file contents (tree objects)
- FR-9: The script MUST preserve original commit timestamps
- FR-10: A backup branch MUST exist on remote before any rewrite begins

## Non-Goals

- No automation for future history rewrites (one-time operation)
- No CI/CD integration or automated execution
- No handling of merge commits differently than regular commits
- No selective commit rewriting (all commits are processed)
- No preservation of original commit SHAs (impossible with metadata changes)
- No notification to other repository users about history rewrite

## Technical Considerations

- **Execution environment**: Must run from host machine, not container, because:
  - GPG private keys are on host
  - GPG passphrase prompt requires real TTY
  - Container GPG mount is read-only
- **Tool choice**: Using `git filter-branch` since `git-filter-repo` is not installed
- **GPG configuration**: Local `.git/config` already has signing key configured
- **Commit count**: 301 commits total, expect rewrite to take several minutes

## Success Metrics

- 100% of commits attributed to `donnadieu.86@gmail.com`
- 0 commits containing Claude attribution patterns
- 100% of commits have valid GPG signatures
- 0 file content differences between backup and rewritten history
- 301 commits remain after rewrite (no commits lost)

## Open Questions

- Should the backup branch be deleted after successful verification? (Recommend: keep for 30 days)
- If GPG signing fails mid-process, should we retry or abort? (Current plan: script stops, can resume)
