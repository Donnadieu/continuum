# Continuum Frontend Core Patterns

## Project Overview

Continuum is an AI-powered personal context platform with a React frontend.

**Tech Stack:**

- React 18 with TypeScript
- Vite for bundling and dev server
- Tailwind CSS + shadcn/ui for styling
- @tanstack/react-query for data fetching
- @supabase/supabase-js for auth
- React Router v7 for navigation

## Directory Structure

```
frontend/src/
├── components/
│   ├── ui/                # shadcn/ui primitives
│   │   ├── button.tsx
│   │   ├── card.tsx
│   │   └── ...
│   ├── chat/              # Chat feature components
│   │   ├── chat-interface.tsx
│   │   ├── message-list.tsx
│   │   └── citation-panel.tsx
│   ├── onboarding/        # Onboarding flow
│   └── layout.tsx         # App shell
├── hooks/                 # Custom React hooks
│   ├── use-auth.ts
│   ├── use-continuum.ts
│   └── use-toast.ts
├── lib/                   # Core utilities
│   ├── api.ts            # API wrapper
│   ├── queryClient.ts    # React Query config
│   ├── supabase.ts       # Supabase client
│   └── utils.ts          # cn() utility
├── pages/                 # Route pages
│   ├── dashboard/
│   ├── chat/
│   └── settings/
├── types/                 # TypeScript types
│   └── index.ts
└── router.tsx            # React Router config
```

## Import Path Alias

Use `@/` for absolute imports from `frontend/src/`:

```typescript
// ✅ Good - use @/ alias
import { Button } from '@/components/ui/button';
import { useAuth } from '@/hooks/use-auth';
import { cn } from '@/lib/utils';

// ❌ Bad - relative imports for deep paths
import { Button } from '../../../components/ui/button';
```

## UI Component Priority

1. **shadcn/ui** (in `@/components/ui/`) - Use first
2. **Custom components** (in `@/components/`) - Build from shadcn primitives

```typescript
// ✅ Import from local ui folder
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardContent } from '@/components/ui/card';
import { Dialog, DialogContent, DialogTrigger } from '@/components/ui/dialog';
```

## API Client Pattern

All API calls use the configured wrapper from `@/lib/api`:

```typescript
import { api } from '@/lib/api';

// GET request
const entities = await api.get<EntityResponse[]>('/api/v1/entities');

// POST request
const response = await api.post<ChatResponse>('/api/v1/chat', {
  message: 'Who is John?',
});

// With path params
const entity = await api.get<EntityResponse>(`/api/v1/entities/${id}`);
```

**Never use:**
- Direct `fetch()` - use `api` wrapper for auth headers
- Direct axios - not installed

## React Query Pattern

Data fetching uses @tanstack/react-query:

```typescript
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';

// Query hook
function useEntities() {
  return useQuery({
    queryKey: ['entities'],
    queryFn: () => api.get<Entity[]>('/api/v1/entities'),
  });
}

// Mutation hook
function useCreateEntity() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CreateEntityData) =>
      api.post<Entity>('/api/v1/entities', data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['entities'] });
    },
  });
}
```

## Supabase Client

Auth uses Supabase JS client:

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
```

## Auth Hook Pattern

```typescript
// hooks/use-auth.ts
import { useQuery } from '@tanstack/react-query';
import { supabase } from '@/lib/supabase';

export function useAuth() {
  const { data: user, isLoading } = useQuery({
    queryKey: ['user'],
    queryFn: async () => {
      const { data: { user } } = await supabase.auth.getUser();
      return user;
    },
  });

  const signOut = async () => {
    await supabase.auth.signOut();
  };

  return { user, isLoading, signOut };
}
```

## Component Organization Rules

### Page Components

Located in `frontend/src/pages/PageName/`:

- Entry page component uses **default export**
- Page-specific subcomponents use **named exports**

```
pages/
└── dashboard/
    ├── index.tsx           # Default export - DashboardPage
    ├── DashboardHeader.tsx # Named export
    └── DashboardStats.tsx  # Named export
```

### Shared Components

Located in `frontend/src/components/`:

- Always use **named exports**
- Promote from page-specific after 2+ pages use it

## Type Organization

### Local Types

Define in the same file when only used there:

```typescript
// File: ChatInterface.tsx
interface MessageProps {
  content: string;
  role: 'user' | 'assistant';
  citations?: Citation[];
}
```

### Global Types

Move to `frontend/src/types/` when used across files:

```typescript
// File: types/index.ts
export interface Entity {
  id: string;
  name: string;
  entity_type: string;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  content: string;
  role: 'user' | 'assistant';
  citations?: Citation[];
}
```

## Common Continuum Patterns

### cn() Utility for Class Names

```typescript
import { cn } from '@/lib/utils';

// Conditional classes
<button
  className={cn(
    'px-4 py-2 rounded-md font-medium',
    variant === 'primary' && 'bg-primary text-white',
    variant === 'secondary' && 'bg-secondary text-black',
    disabled && 'opacity-50 cursor-not-allowed'
  )}
>
```

### Loading States

Always handle loading and error states:

```typescript
const { data, isLoading, error } = useQuery(queryOptions);

if (isLoading) return <Spinner />;
if (error) return <ErrorDisplay message={error.message} />;

return <DataDisplay data={data} />;
```

### Component with ForwardRef

For input components that need ref forwarding:

```typescript
import { forwardRef } from 'react';
import { cn } from '@/lib/utils';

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

### React Router v7

```typescript
// router.tsx
import { createBrowserRouter, Navigate } from 'react-router-dom';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    children: [
      { path: 'dashboard', element: <DashboardPage /> },
      { path: 'chat', element: <ChatPage /> },
      { path: 'settings', element: <SettingsPage /> },
    ],
  },
  { path: '/login', element: <LoginPage /> },
  { path: '*', element: <Navigate to="/dashboard" /> },
]);
```

## Reference File Guide

When working on specific tasks, read the appropriate reference:

- **Styling work** → `styling.md`
- **API/data work** → `data-fetching.md`
- **Component structure** → `components.md`
- **TypeScript types** → `typescript.md`
- **Testing** → `testing.md`
- **Chat UI** → `chat-patterns.md`
- **Auth flows** → `auth-patterns.md`

## Best Practices

1. **Use @/ imports** - Never relative imports across directories
2. **Use TypeScript strictly** - No `any` types
3. **Component-level styling** - Tailwind classes, not CSS files
4. **React Query for data** - Not direct fetch
5. **Named exports preferred** - Except page entry points
6. **Test user behavior** - Not implementation details
7. **Keep components small** - ≤50 LOC per function
8. **Extract early** - Custom hooks for complex logic
9. **Handle all states** - Loading, error, empty, success
