# Ralph Simple (Claude Code Edition)

An autonomous AI agent loop for iterative feature development. Adapted from [snarktank/ralph](https://github.com/snarktank/ralph) for Claude Code.

## How It Works

Ralph runs in a loop, with each iteration being a fresh Claude Code instance:

1. **Read PRD** - Loads `prd.json` with user stories
2. **Pick Story** - Selects highest priority story where `passes: false`
3. **Implement** - Completes the story, runs quality checks
4. **Commit** - Commits changes with story reference
5. **Update** - Marks story as `passes: true`, logs progress
6. **Repeat** - Next iteration picks up remaining stories

Memory persists via git commits, `progress.txt`, and `prd.json`.

## Prerequisites

- [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code) installed
- `jq` for JSON parsing
- Git repository initialized

## Quick Start

```bash
# 1. Copy this folder to your project
cp -r ralph-simple /path/to/your/project/

# 2. Run Ralph with a PRD file (auto-converts to prd.json)
cd /path/to/your/project/ralph-simple
./ralph.sh path/to/your-prd.md 10

# Or if you already have prd.json:
./ralph.sh 10  # Run up to 10 iterations
```

## Files

| File | Purpose |
|------|---------|
| `ralph.sh` | Main loop script |
| `prompt.md` | Instructions given to each Claude instance |
| `prd.json` | Your feature's user stories (you create this) |
| `prd.json.example` | Example PRD format |
| `progress.txt` | Log of completed work (auto-generated) |
| `AGENTS.md` | Reusable patterns for future iterations |

## Commands

Two Claude Code commands are included in `.claude/commands/`:

### `/prd` - Create a PRD
```bash
claude /prd "Add user authentication"
```
Creates a structured PRD with clarifying questions.

### `/ralph` - Convert PRD to JSON
```bash
claude /ralph tasks/prd-user-auth.md
```
Converts a PRD to `prd.json` format.

## Usage

### 1. Create Your PRD

Either use the `/prd` command or write a PRD manually with:
- User stories (small, focused)
- Acceptance criteria (verifiable)
- Dependencies ordered correctly

### 2. Convert to prd.json

```bash
claude /ralph tasks/prd-my-feature.md
```

Or manually create `prd.json`:

```json
{
  "project": "MyApp",
  "branchName": "ralph/my-feature",
  "description": "Feature description",
  "userStories": [
    {
      "id": "US-001",
      "title": "Add database schema",
      "description": "As a developer...",
      "acceptanceCriteria": [
        "Add column X to table Y",
        "Typecheck passes"
      ],
      "priority": 1,
      "passes": false,
      "notes": ""
    }
  ]
}
```

### 3. Run Ralph

```bash
# With PRD file (auto-converts to prd.json)
./ralph.sh .claude/prds/my-feature.md 10

# Or with existing prd.json
./ralph.sh 10  # Max 10 iterations
```

Ralph will:
- Create/checkout the branch from `branchName`
- Work through stories in priority order
- Commit after each completed story
- Stop when all stories pass or max iterations reached

### 4. Monitor Progress

Check `progress.txt` for:
- Completed stories
- Learnings and patterns discovered
- Any issues encountered

## Story Sizing

**Critical:** Each story must be completable in ONE iteration.

Good (right-sized):
- Add a database column
- Create a single UI component
- Add one API endpoint

Bad (too big):
- "Build the dashboard" - split into multiple stories
- "Add authentication" - split into schema, middleware, UI, etc.

## Completion Signal

When all stories pass, Ralph outputs:
```
<promise>COMPLETE</promise>
```

And exits successfully.

## Archiving

When you start a new feature, Ralph automatically archives the previous run to `archive/YYYY-MM-DD-feature-name/`.

## Differences from Original

| Aspect | Original (Amp) | This Version (Claude Code) |
|--------|---------------|---------------------------|
| CLI | `amp --dangerously-allow-all` | `claude --dangerously-skip-permissions --print` |
| Skills | `~/.config/amp/skills/` | `.claude/commands/` |
| Thread URLs | Included in progress | Not applicable |

## Tips

1. **Start small** - Try with 2-3 simple stories first
2. **Check progress** - Read `progress.txt` between iterations
3. **Quality gates** - Ensure your project has typecheck/lint/test
4. **Browser verification** - UI stories should verify in browser

## Troubleshooting

**Ralph exits immediately:**
- Check `prd.json` exists and is valid JSON
- Ensure `jq` is installed

**Stories not completing:**
- Stories may be too big - split them
- Check `progress.txt` for errors

**Wrong branch:**
- Ralph creates/switches to `branchName` from prd.json
- Ensure you're in the right repository
