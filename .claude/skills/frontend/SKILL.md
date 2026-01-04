---
name: frontend
description:
  Use this skill for all React/TypeScript UI development work in the Continuum
  platform. This skill provides Continuum-specific frontend patterns including
  component structure, Tailwind CSS styling, Supabase client for data fetching,
  React Router, TypeScript standards, and Vitest testing. Invoke when writing
  new components, refactoring existing code, implementing UI features, styling
  with Tailwind, working with APIs, or writing tests.
---

# Frontend Development for Continuum

This skill provides comprehensive guidance for React and TypeScript development
in the Continuum platform.

## When to Use This Skill

Invoke this skill for any frontend development task:

- Creating new React components
- Refactoring existing components
- Styling with Tailwind CSS
- Implementing data fetching with the custom API wrapper
- Writing or updating TypeScript types
- Creating or updating tests with Vitest
- Working with React Router v7

## Core Principles

1. **Tailwind for styling** - Use Tailwind CSS with `cn()` utility
2. **Custom API wrapper** - Use `Api` from `lib/api.ts` (no React Query)
3. **TypeScript strict mode** - No `any` types
4. **Radix UI primitives** - Use Radix for accessible components
5. **Named exports** - Default exports only for page entry components
6. **User-focused testing** - Test behavior with Vitest + RTL

## Continuum Project Structure

```
frontend/src/
├── components/
│   ├── base/              # Reusable UI components
│   │   ├── Button/
│   │   │   ├── button.tsx
│   │   │   ├── Button.test.tsx
│   │   │   └── Button.stories.tsx
│   │   ├── Input/
│   │   └── MultiSelect/
│   ├── blocks/            # Composed components
│   │   └── ResumeUpload/
│   └── ...
├── hooks/                 # Custom React hooks
│   └── file-upload/
│       ├── use-file-upload.ts
│       └── use-drag-and-drop.ts
├── layouts/               # Page layouts
│   ├── LoggedIn/
│   └── PublicPagesLayout/
├── lib/                   # Core utilities
│   ├── api.ts            # API wrapper
│   └── authStore.ts      # Auth singleton store
├── pages/                 # Route pages
│   ├── signup/
│   └── upload-resume/
├── services/              # Service layer
│   └── file-upload/
├── types/                 # TypeScript types
├── utils/                 # Utility functions
│   └── cn.ts             # Tailwind class merger
└── router.tsx            # React Router config
```

## Workflow: Choose Your Task

Before proceeding, identify the type of work needed and load the appropriate
reference documentation.

### For Styling Work

**When:** Adding styles, updating UI appearance, using Tailwind classes

**Read:** `references/styling.md`

Common patterns:

- Use `cn()` utility for conditional classes
- Tailwind utility classes for all styling
- Theme variants via props (e.g., `theme?: 'light' | 'dark'`)
- Radix UI for accessible primitives

### For Data Fetching Work

**When:** Calling APIs, fetching data, handling responses

**Read:** `references/data-fetching.md`

Common patterns:

- Use `Api.get()`, `Api.post()`, etc. from `lib/api.ts`
- Type-safe responses with `ApiResponse<T, E>`
- Handle success/error states explicitly
- Use `authStore` for user authentication state

### For Component Structure Work

**When:** Creating new components, organizing files, extracting logic

**Read:** `references/components.md`

Common patterns:

- Functional components with TypeScript
- `React.ComponentProps<'element'>` for extending native props
- ForwardRef for input components
- Compound component pattern for complex UIs
- `React.memo()` for performance optimization

### For TypeScript Work

**When:** Defining types, adding interfaces, working with generics

**Read:** `references/typescript.md`

Common patterns:

- Interface for props (with Props suffix)
- Type for everything else
- Discriminated unions for API responses
- Local types in same file, global in `types/`

### For Testing Work

**When:** Writing tests, mocking APIs, testing interactions

**Read:** `references/testing.md`

Common patterns:

- Vitest + React Testing Library
- Storybook for component documentation
- `userEvent` for simulating interactions
- Semantic queries: `getByRole()`, `getByText()`
- Extract test helper functions

## Quick Decision Tree

```
Is this about...
├─ Appearance/styling? → Read styling.md
├─ API calls/data? → Read data-fetching.md
├─ File organization/hooks? → Read components.md
├─ Types/interfaces? → Read typescript.md
└─ Tests? → Read testing.md
```

## Common Continuum Patterns

### cn() Utility for Class Names

```typescript
import cn from '@/utils/cn';

// Conditional classes
<button className={cn(
  'rounded-4xl font-sans text-sm font-semibold',
  variant === 'primary' && 'bg-primary text-white',
  variant === 'secondary' && 'bg-secondary text-black',
  disabled && 'opacity-50 cursor-not-allowed'
)}>
```

### Supabase Client

```typescript
// lib/supabase.ts
import { createClient } from '@supabase/supabase-js';

export const supabase = createClient(
  import.meta.env.VITE_SUPABASE_URL,
  import.meta.env.VITE_SUPABASE_ANON_KEY
);

// Usage in components
import { supabase } from '@/lib/supabase';

// Auth operations
const { data, error } = await supabase.auth.signInWithPassword({
  email,
  password,
});

// Get current user
const { data: { user } } = await supabase.auth.getUser();

// API calls with auth
const { data, error } = await supabase
  .from('entities')
  .select('*')
  .eq('user_id', user.id);
```

### Auth Hook Pattern

```typescript
// hooks/use-auth.ts
import { useQuery, useMutation } from '@tanstack/react-query';
import { supabase } from '@/lib/supabase';

export function useAuth() {
  const { data: user, isLoading } = useQuery({
    queryKey: ['user'],
    queryFn: async () => {
      const { data: { user } } = await supabase.auth.getUser();
      return user;
    },
  });

  const login = useMutation({
    mutationFn: async ({ email, password }) => {
      const { data, error } = await supabase.auth.signInWithPassword({
        email,
        password,
      });
      if (error) throw error;
      return data;
    },
  });

  return { user, isLoading, login };
}
```

### Component with ForwardRef

```typescript
import { forwardRef } from 'react';
import cn from '@/utils/cn';

interface InputProps extends React.ComponentProps<'input'> {
  error?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className, error, ...props }, ref) => {
    return (
      <div>
        <input
          ref={ref}
          className={cn(
            'border rounded-md px-3 py-2',
            error && 'border-red-500',
            className
          )}
          {...props}
        />
        {error && <p className="text-red-500 text-sm">{error}</p>}
      </div>
    );
  }
);

Input.displayName = 'Input';
```

### Custom Hook Pattern

```typescript
import { useState, useCallback } from 'react';

interface UseFileUploadOptions {
  maxSize?: number;
  allowedTypes?: string[];
}

export function useFileUpload(options: UseFileUploadOptions = {}) {
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  const upload = useCallback(async (file: File) => {
    setUploading(true);
    setError(null);
    try {
      // Upload logic
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  }, []);

  return { file, error, uploading, upload, setFile };
}
```

### React Router v7 with Loaders

```typescript
// router.tsx
{
  path: '/dashboard',
  lazy: async () => {
    const { DashboardPage } = await import('@/pages/dashboard');
    return {
      Component: DashboardPage,
      loader: async () => {
        const user = await authStore.getUser();
        if (!user) return redirect('/login');
        return { user };
      },
    };
  },
}
```

## Multi-File Changes

When making changes that span multiple files:

1. **Read all affected files completely** before making changes
2. **Identify all references** using global search
3. **Update in dependency order**:
   - Types first (`types/`)
   - Utilities next (`utils/`, `lib/`)
   - Hooks (`hooks/`)
   - Components last (`components/`)
4. **Test incrementally** after each major change

## Before You Start

1. Identify the task type using the decision tree above
2. Read the appropriate reference file(s) for your task
3. Review existing similar code for consistency
4. Check `types/` for existing types before creating new ones
5. Verify no duplicate functionality exists

## After Implementation

1. Ensure all imports use `@/` alias for project files
2. Verify TypeScript has no errors (no `any` types)
3. Check loading and error states for data fetching
4. Confirm accessibility with semantic HTML
5. Run tests: `pnpm test`
6. Run Storybook if component has stories

## Getting Help

If uncertain about:

- **Component structure** → Look at `components/base/`
- **API patterns** → Check `lib/api.ts`
- **Styling** → Review existing components for Tailwind patterns
- **Types** → Browse `types/`

## Reference Files

All reference files are in `references/` directory:

- `core-patterns.md` - Project overview and structure
- `styling.md` - Tailwind, cn(), theming
- `data-fetching.md` - API wrapper patterns
- `components.md` - Component structure, hooks
- `typescript.md` - Types and interfaces
- `testing.md` - Vitest, RTL, Storybook patterns
