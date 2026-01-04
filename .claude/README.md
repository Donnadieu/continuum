# Claude Code Configuration

Quick start guide for custom Claude Code agents, commands, and scripts.

**For detailed agent documentation and patterns, see [AGENTS.md](AGENTS.md).**

## 📁 Directory Structure

```
.claude/
├── README.md                  # Quick start guide (this file)
├── AGENTS.md                  # Agent patterns, testing & contribution guide
├── EDGE_CASE_TEMPLATE.md      # Standard edge case handling template
├── agents/                    # Agent definitions
│   ├── code-analyzer.md
│   ├── file-analyzer.md
│   ├── test-runner.md
│   └── parallel-worker.md
├── commands/                  # Custom slash commands
│   ├── commit.md
│   └── code-review.md
└── scripts/                   # Utility scripts
    └── test-and-log.sh        # Test execution with logging
```

## 🤖 Custom Agents (Quick Reference)

We use 4 specialized agents. Choose based on your task:

| Need to...                | Use Agent           | Returns                            |
| ------------------------- | ------------------- | ---------------------------------- |
| Find bugs in code changes | **code-analyzer**   | Bug report with fixes              |
| Understand log files      | **file-analyzer**   | Concise summary (80-90% reduction) |
| Run and analyze tests     | **test-runner**     | Test results with failure analysis |
| Coordinate parallel work  | **parallel-worker** | Consolidated status                |

**→ See [AGENTS.md](AGENTS.md) for complete usage guide, workflow patterns, and
when NOT to use agents.**

## 🎯 Quick Start

### Using Agents

Agents work best for tasks requiring context reduction:

```bash
# ✅ Good use cases
"Analyze error.log and tell me what failed"           → file-analyzer
"Check my auth changes for security issues"           → code-analyzer
"Run the user tests and summarize failures"           → test-runner
"Implement dashboard across frontend/backend"         → parallel-worker

# ❌ Don't use agents for simple tasks
"Read config.yml"                                     → Use Read tool
"Find all TODO comments"                              → Use Grep tool
"Fix typo in README"                                  → Edit directly
```

### Using Slash Commands

```bash
/commit     # Structured commit workflow with simplified messages
```

### Using Scripts

```bash
# Run tests with automatic logging
./.claude/scripts/test-and-log.sh backend/spec/models/user_spec.rb
./.claude/scripts/test-and-log.sh frontend/src/components/Button.test.tsx
./.claude/scripts/test-and-log.sh frontend/e2e/login.spec.ts
```

## 📖 Further Reading

- **[AGENTS.md](AGENTS.md)** - Architecture principles, workflow patterns,
  testing strategies, contribution guidelines
- **[EDGE_CASE_TEMPLATE.md](EDGE_CASE_TEMPLATE.md)** - Standard edge case
  handling for all agents
- [Anthropic: Building Effective Agents](https://www.anthropic.com/research/building-effective-agents) -
  Research foundation
- [Claude Code Documentation](https://github.com/anthropics/claude-code) -
  Official documentation
- [Model Context Protocol](https://modelcontextprotocol.io/) - MCP integration
  guide
