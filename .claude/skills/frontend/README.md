# Frontend Skill for Ellis

This skill provides comprehensive guidance for React and TypeScript development
in the Ellis B2B immigration case management platform.

## Overview

The frontend skill helps with all React/TypeScript UI development work
including:

- Creating new components
- Styling with Material UI/Boundless UI
- Data fetching with React Query
- TypeScript type definitions
- Writing tests with Vitest
- Refactoring legacy code

## Skill Structure

### SKILL.md

The main skill file that Claude reads. Contains:

- When to use this skill
- Core principles for Ellis frontend development
- Quick decision tree for selecting the right reference file
- Common Ellis patterns and workflows

### References (Selective Loading)

Reference files are loaded on-demand based on the task at hand:

- **`core-patterns.md`** - Ellis project overview, directory structure, import
  patterns
- **`styling.md`** - Box + sx prop, Boundless UI/Material UI, theme colors,
  icons, SCSS migration
- **`data-fetching.md`** - React Query patterns, queryOptions factories,
  mutations, Ellis services structure
- **`components.md`** - Component organization, file structure, custom hooks,
  export conventions
- **`typescript.md`** - Type vs interface, props typing, type organization
- **`testing.md`** - Vitest patterns, API mocking, user interaction testing
- **`refactoring.md`** - Migration guides for SCSS → sx, Redux → React Query,
  legacy code updates

## How It Works

When you invoke the frontend skill, Claude:

1. **Reads SKILL.md** to understand the task context
2. **Identifies the task type** using the decision tree
3. **Selectively loads** only the relevant reference files needed for that
   specific task
4. **Applies Ellis-specific patterns** from the loaded references

This approach minimizes context usage while providing comprehensive guidance.

## Key Ellis Patterns

### Directory Structure

```
app/javascript/
├── components/
│   ├── pages/              # Page components (default exports)
│   ├── ComponentLibrary/   # Shared Boundless components
│   └── modals/            # Modal components
├── services/              # React Query queryOptions factories
├── types/                 # Global TypeScript types
├── hooks/                 # Custom React hooks
└── test/                  # Vitest tests (mirror source structure)
```

### Import Aliases

- Use `~/` for absolute imports from `app/javascript/`
- Example: `import API from '~/utils/api'`

### UI Component Priority

1. Boundless UI first (custom library)
2. Material UI as fallback

### Data Fetching

- Always use React Query with queryOptions pattern
- Services in `app/javascript/services/`
- Use centralized `API` client from `~/utils/api`

### Styling

- Box component with sx prop
- Direct theme access: `({ palette }) => palette.bui.primaryMain`
- No SCSS for new code

### TypeScript

- Interface for props (with `Props` suffix)
- Type for everything else
- No `any` types allowed

### Testing

- Vitest in `app/javascript/test/`
- Test files use `.jsx` (simpler mocking)
- Test user behavior, not implementation

## Usage Examples

**Creating a new component:**

- Claude reads: `SKILL.md` → `components.md` + `typescript.md` + `styling.md`

**Fetching data from API:**

- Claude reads: `SKILL.md` → `data-fetching.md`

**Updating legacy code:**

- Claude reads: `SKILL.md` → `refactoring.md` + relevant pattern files

**Writing tests:**

- Claude reads: `SKILL.md` → `testing.md`

## Contributing to This Skill

When updating this skill:

1. Keep SKILL.md lean and focused on workflow/decision-making
2. Put detailed documentation in reference files
3. Add Ellis-specific examples and patterns
4. Update this README when structure changes
5. Use skill-creator's package script to validate before sharing

## Related Documentation

- Main project docs: `CLAUDE.md` and `AGENTS.md` in project root
- Ellis architecture overview: See `core-patterns.md`
