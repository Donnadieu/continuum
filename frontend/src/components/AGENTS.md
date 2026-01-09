# Components Module

React UI components using shadcn/ui and Tailwind CSS.

## Quick Reference

- **Primary files**: `chat-interface.tsx`, `citation-panel.tsx`, `layout.tsx`, `error-boundary.tsx`
- **Depends on**: `ui/`, `hooks/`, `lib/`, `types/`
- **Used by**: `pages/`
- **Test location**: `components/__tests__/`

## Key Patterns

- Use shadcn/ui primitives from `ui/` subdirectory
- Tailwind CSS for styling - no CSS modules
- TypeScript interfaces for all component props
- React Query hooks from `hooks/` for data fetching
- Error boundaries wrap async components

## Entry Points

**Feature Components:**
- `ChatInterface` - Main chat UI with message list and input
- `CitationPanel` - Evidence display panel with sources
- `Layout` - App shell with navigation and sidebar
- `ErrorBoundary` - Error catching wrapper

**Subdirectories:**
- `ui/` - shadcn/ui primitives (Button, Card, Dialog, etc.)
- `chat/` - Chat-specific components
- `onboarding/` - Onboarding flow components

## Common Tasks

### Create a new component
```typescript
import { cn } from '@/lib/utils';

interface MyComponentProps {
  title: string;
  className?: string;
}

export function MyComponent({ title, className }: MyComponentProps) {
  return (
    <div className={cn('p-4 rounded-lg', className)}>
      <h2>{title}</h2>
    </div>
  );
}
```

### Use shadcn/ui components
```typescript
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardContent } from '@/components/ui/card';

function MyCard() {
  return (
    <Card>
      <CardHeader>Title</CardHeader>
      <CardContent>
        <Button onClick={handleClick}>Click me</Button>
      </CardContent>
    </Card>
  );
}
```

### Wrap with error boundary
```typescript
import { ErrorBoundary } from '@/components/error-boundary';

<ErrorBoundary fallback={<ErrorMessage />}>
  <AsyncComponent />
</ErrorBoundary>
```

## Pitfalls

- Import shadcn from `@/components/ui/`, not external packages
- Use `cn()` utility for conditional classnames
- Always provide `key` prop in lists
- Wrap async data components in `ErrorBoundary`

## Related

- `ui/` - shadcn/ui primitive components
- `../hooks/AGENTS.md` - Data fetching hooks
- `../pages/AGENTS.md` - Pages that compose components
