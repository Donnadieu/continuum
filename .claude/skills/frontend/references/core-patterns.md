# Ellis Frontend Core Patterns

## Project Overview

Ellis is Boundless Immigration's B2B platform for immigration case management.

**Tech Stack:**

- React 18.x with TypeScript 4.x
- Material UI 5.x + Boundless UI (custom component library)
- TanStack Query (React Query) for data fetching
- Redux (legacy, being migrated to React Query)
- Vitest for testing

## Directory Structure

```
app/javascript/
├── components/
│   ├── pages/              # Page components
│   │   ├── MatterPageV2/
│   │   ├── Dashboard/
│   │   ├── Cases/
│   │   └── ...
│   ├── ComponentLibrary/   # Shared Boundless component library
│   ├── modals/            # Modal components
│   └── shared/            # Other shared components
├── services/              # React Query queryOptions factories
│   ├── users.ts          # User-related queries
│   ├── matters.ts        # Matter-related queries
│   ├── evidence.ts       # Evidence queries
│   └── ...
├── types/                 # Global TypeScript types
│   └── index.ts
├── hooks/                 # Custom React hooks
├── utils/                 # Utility functions
│   └── api.ts            # Centralized API client
├── state/                 # Redux (legacy, avoid for new code)
└── test/                  # Vitest tests
    └── components/       # Mirrors source structure
```

## Import Path Alias

Use `~/` for absolute imports from `app/javascript/`:

```typescript
// ✅ Good
import API from '~/utils/api';
import { User } from '~/types';
import { usePalette } from '~/hooks/usePalette';

// ❌ Bad - relative imports for deep paths
import API from '../../../utils/api';
```

## UI Component Priority

1. **Boundless UI** (custom library) - Use first when available
2. **Material UI** - Fallback for components not in Boundless UI

```typescript
// ✅ Preferred
import { Button } from '@boundless-immigration/boundless-ui';

// ✅ Fallback
import { Tooltip } from '@mui/material';

// ❌ Avoid aliasing unless you need both
import { Button as MUIButton } from '@mui/material';
```

## API Client Pattern

All API calls use centralized client from `~/utils/api`:

```typescript
import API from '~/utils/api';

// GET request
const { data } = await API.get('/users/123.json');

// POST request
const { data } = await API.post('/matters.json', payload);

// PATCH request
const { data } = await API.patch('/users/123.json', updates);

// DELETE request
await API.delete('/users/123.json');
```

**Never use:**

- Direct `fetch()`
- `axios` directly imported
- `XMLHttpRequest`

## Services Pattern

Data fetching logic lives in `app/javascript/services/` using queryOptions
factories:

```typescript
// app/javascript/services/users.ts
import { queryOptions } from '@tanstack/react-query';
import API from '~/utils/api';

export const userQueryOptions = (userId: string | null) =>
  queryOptions({
    queryKey: ['users', userId],
    queryFn: async () => {
      const { data } = await API.get(`/users/${userId}.json`);
      return data;
    },
    enabled: !!userId
  });
```

**Service file organization:**

- One file per resource domain (users, matters, evidence, etc.)
- Export queryOptions factories
- Export related types specific to that domain
- Keep services focused and cohesive

## Component Organization Rules

### Page Components

Located in `app/javascript/components/pages/PageName/`:

- Entry page component uses **default export**
- Page-specific subcomponents use **named exports**
- Create subfolder when 3+ related components

```
pages/
└── MatterPageV2/
    ├── MatterPageV2.tsx           # Default export
    ├── MatterPageHeader.tsx       # Named export
    └── MatterPageTabs/            # Subfolder for 3+ components
        ├── OverviewTab.tsx
        ├── FamilyTab.tsx
        └── DocumentsTab.tsx
```

### Shared Components

Located in `app/javascript/components/`:

- Always use **named exports**
- Promote from page-specific after 2-3 pages use it
- Keep focused and reusable

## Type Organization

### Local Types

Define in the same file when only used there:

```typescript
// File: MatterPage.tsx
type FilterState = {
  status: 'active' | 'archived';
  assignee: string | null;
};

interface MatterPageProps {
  matterId: string;
}
```

### Global Types

Move to `app/javascript/types/` when used across multiple files:

```typescript
// File: app/javascript/types/index.ts
export type User = {
  id: string;
  name: string;
  email: string;
};

export type UserRole = 'admin' | 'member' | 'viewer';
```

## Common Ellis Patterns

### Authentication State

```typescript
import { CurrentUser } from '~/types';

// CurrentUser is available in Redux state
// Prefer passing as prop rather than connecting to Redux
```

### Loading States

Always handle loading and error states:

```typescript
const { data, isLoading, error } = useQuery(queryOptions)

if (isLoading) return <LoadingIndicator />
if (error) return <ErrorDisplay message={error.message} />

return <DataDisplay data={data} />
```

### Modal Pattern

Modals live in `app/javascript/components/modals/`:

```typescript
import { Modal } from '@mui/material'

interface MyModalProps {
  open: boolean
  onClose: () => void
}

export const MyModal = ({ open, onClose }: MyModalProps) => {
  return (
    <Modal open={open} onClose={onClose}>
      {/* Modal content */}
    </Modal>
  )
}
```

## Reference File Guide

When working on specific tasks, read the appropriate reference:

- **Styling work** → `styling.md`
- **API/data work** → `data-fetching.md`
- **Component structure** → `components.md`
- **TypeScript types** → `typescript.md`
- **Testing** → `testing.md`
- **Legacy code updates** → `refactoring.md`

## Best Practices

1. **Read files completely** before modifying
2. **Use TypeScript strictly** - no `any` types
3. **Component-level styling** - sx prop, not SCSS
4. **React Query for data** - not direct fetch
5. **Named exports preferred** - except page entries
6. **Test user behavior** - not implementation
7. **Keep components small** - ≤50 LOC per function
8. **Extract early** - custom hooks for complex logic
