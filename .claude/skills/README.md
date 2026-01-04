# Skills

Modular, self-contained packages that extend Claude's capabilities with
specialized knowledge and workflows for Andela development. Skills use selective
loading to minimize context usage while providing comprehensive guidance.

## 📁 Available Skills

### [Backend](./backend/)

**Complete Ruby on Rails API development skill for Andela**

Provides Andela-specific patterns and guidance for all backend work including:

- **Core patterns** - Andela project structure, ServiceActor actors, Grape API
- **API development** - Grape endpoints, parameter validation, response helpers
- **Serialization** - Grape-Entity for JSON responses, auto-representation
- **Service objects** - ServiceActor patterns, `fail!(error:)`, composition with `play`
- **Database** - Migrations, ActiveRecord models, queries
- **Testing** - RSpec actor specs, API request specs, FactoryBot

### [Frontend](./frontend/)

**Complete React/TypeScript development skill for Andela**

Provides Andela-specific patterns and guidance for all frontend work including:

- **Core patterns** - Andela project structure, directory organization, import
  conventions
- **Styling** - Tailwind CSS with cn() utility, Radix UI primitives
- **Data fetching** - Custom API wrapper from lib/api.ts, authStore pattern
- **Component structure** - File organization, custom hooks, export conventions
- **TypeScript** - Type vs interface, props typing, type organization
- **Testing** - Vitest + RTL + Storybook patterns, API mocking
- **Routing** - React Router v7 with loaders

**How it works:** Claude automatically selects and loads only the relevant
reference files based on the task at hand, reducing context usage while
maintaining comprehensive coverage.

See [frontend/README.md](./frontend/README.md) for detailed documentation.

## 🎯 How Skills Work

Skills follow a three-level progressive disclosure pattern:

1. **Metadata (always loaded)** - Skill name and description (~100 words)
2. **SKILL.md (loaded when invoked)** - Core workflows and decision trees (<5k
   words)
3. **References (selectively loaded)** - Detailed documentation loaded on-demand

This approach minimizes context usage while providing comprehensive guidance
when needed.

## 🔗 Quick Links

- [CLAUDE.md](../../CLAUDE.md) - Main project instructions
- [skill-creator](./skill-creator/) - Guide for creating new skills

## 📝 Creating New Skills

To create a new skill:

1. Use the skill-creator: Invoke the `skill-creator` skill for guidance
2. Initialize with script:
   `python3 .claude/skills/skill-creator/scripts/init_skill.py <skill-name>`
3. Follow the skill creation process in the skill-creator documentation
4. Package and validate:
   `python3 .claude/skills/skill-creator/scripts/package_skill.py <skill-path>`

### Skill Structure

```
skill-name/
├── SKILL.md (required)          # Main skill file with YAML frontmatter
│   ├── name: skill-name
│   ├── description: when to use this skill
│   └── Markdown content with workflows and guidance
├── README.md (recommended)      # Human-readable documentation
└── references/ (optional)       # Detailed docs loaded on-demand
    ├── pattern-a.md
    └── pattern-b.md
```

### Best Practices

- **Keep SKILL.md lean** - Focus on workflows and decision-making
- **Use references for details** - Detailed documentation in reference files
- **Enable selective loading** - Clear guidance on when to load each reference
- **Add domain context** - Include Andela-specific patterns and examples
- **Update both README files** - Keep both skills/README.md and
  skill-name/README.md current
