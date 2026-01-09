# Continuum Frontend Data Fetching

**Read this file when:** Calling APIs, fetching data, handling responses,
working with backend endpoints

## Core Principles for Continuum

- **Use React Query** (@tanstack/react-query) for server state management
- **Use the `api` wrapper** from `@/lib/api` for HTTP requests
- **Use Supabase client** for authentication operations
- **Type-safe responses** with TypeScript generics

## API Client

### The api Wrapper

Located at `@/lib/api.ts`:

```typescript
import { supabase } from './supabase';

class ApiClient {
  private async getHeaders(): Promise<HeadersInit> {
    const { data: { session } } = await supabase.auth.getSession();
    const token = session?.access_token;

    return {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
    };
  }

  async get<T>(url: string): Promise<T> {
    const response = await fetch(url, {
      headers: await this.getHeaders(),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    return response.json();
  }

  async post<T>(url: string, data: unknown): Promise<T> {
    const response = await fetch(url, {
      method: 'POST',
      headers: await this.getHeaders(),
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    return response.json();
  }

  // Similar for patch, delete...
}

export const api = new ApiClient();
```

### Usage

```typescript
import { api } from '@/lib/api';

// GET request
const entities = await api.get<Entity[]>('/api/v1/entities');

// POST request
const response = await api.post<ChatResponse>('/api/v1/chat', {
  message: 'Who is John?',
});
```

## React Query Patterns

### Basic Query

```typescript
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';

function useEntities() {
  return useQuery({
    queryKey: ['entities'],
    queryFn: () => api.get<Entity[]>('/api/v1/entities'),
  });
}

// In component
function EntityList() {
  const { data: entities, isLoading, error } = useEntities();

  if (isLoading) return <Spinner />;
  if (error) return <Error message={error.message} />;

  return entities?.map(entity => (
    <EntityCard key={entity.id} entity={entity} />
  ));
}
```

### Query with Parameters

```typescript
function useEntity(id: string) {
  return useQuery({
    queryKey: ['entities', id],
    queryFn: () => api.get<Entity>(`/api/v1/entities/${id}`),
    enabled: !!id, // Only run when id exists
  });
}
```

### Mutation

```typescript
import { useMutation, useQueryClient } from '@tanstack/react-query';

function useCreateEntity() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CreateEntityData) =>
      api.post<Entity>('/api/v1/entities', data),
    onSuccess: () => {
      // Invalidate entities list to refetch
      queryClient.invalidateQueries({ queryKey: ['entities'] });
    },
  });
}

// In component
function CreateEntityForm() {
  const createEntity = useCreateEntity();

  const handleSubmit = (data: CreateEntityData) => {
    createEntity.mutate(data, {
      onSuccess: (entity) => {
        toast({ title: 'Entity created!' });
      },
      onError: (error) => {
        toast({ title: 'Error', description: error.message });
      },
    });
  };

  return (
    <form onSubmit={handleSubmit}>
      {/* form fields */}
      <Button disabled={createEntity.isPending}>
        {createEntity.isPending ? 'Creating...' : 'Create'}
      </Button>
    </form>
  );
}
```

### Update Mutation

```typescript
function useUpdateEntity(id: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: UpdateEntityData) =>
      api.patch<Entity>(`/api/v1/entities/${id}`, data),
    onSuccess: (updatedEntity) => {
      // Update cache directly
      queryClient.setQueryData(['entities', id], updatedEntity);
      // Invalidate list
      queryClient.invalidateQueries({ queryKey: ['entities'] });
    },
  });
}
```

### Delete Mutation

```typescript
function useDeleteEntity() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) =>
      api.delete(`/api/v1/entities/${id}`),
    onSuccess: (_, deletedId) => {
      // Remove from cache
      queryClient.removeQueries({ queryKey: ['entities', deletedId] });
      // Invalidate list
      queryClient.invalidateQueries({ queryKey: ['entities'] });
    },
  });
}
```

## Chat API Pattern

Chat endpoint with streaming support:

```typescript
function useSendMessage() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (data: { message: string; conversationId?: string }) => {
      return api.post<ChatResponse>('/api/v1/chat', data);
    },
    onSuccess: (response, variables) => {
      // Invalidate conversations to update list
      queryClient.invalidateQueries({ queryKey: ['conversations'] });

      // If it was a new conversation, invalidate the specific one
      if (response.conversationId) {
        queryClient.invalidateQueries({
          queryKey: ['conversations', response.conversationId],
        });
      }
    },
  });
}
```

## Authentication with Supabase

### Auth Hook

```typescript
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { supabase } from '@/lib/supabase';

export function useAuth() {
  const queryClient = useQueryClient();

  const { data: user, isLoading } = useQuery({
    queryKey: ['user'],
    queryFn: async () => {
      const { data: { user } } = await supabase.auth.getUser();
      return user;
    },
    staleTime: Infinity,
  });

  const signIn = async (email: string, password: string) => {
    const { data, error } = await supabase.auth.signInWithPassword({
      email,
      password,
    });
    if (error) throw error;
    queryClient.setQueryData(['user'], data.user);
    return data;
  };

  const signOut = async () => {
    await supabase.auth.signOut();
    queryClient.setQueryData(['user'], null);
    queryClient.clear(); // Clear all cached data
  };

  return { user, isLoading, signIn, signOut };
}
```

### Protected Route

```typescript
import { Navigate } from 'react-router-dom';
import { useAuth } from '@/hooks/use-auth';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();

  if (isLoading) return <Spinner />;
  if (!user) return <Navigate to="/login" replace />;

  return <>{children}</>;
}
```

## Query Client Setup

In `@/lib/queryClient.ts`:

```typescript
import { QueryClient } from '@tanstack/react-query';

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60, // 1 minute
      retry: 1,
      refetchOnWindowFocus: false,
    },
    mutations: {
      retry: 0,
    },
  },
});
```

In `main.tsx`:

```typescript
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from '@/lib/queryClient';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={queryClient}>
    <App />
  </QueryClientProvider>
);
```

## Error Handling

### Global Error Handler

```typescript
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      onError: (error) => {
        if (error.message.includes('401')) {
          // Redirect to login
          window.location.href = '/login';
        }
      },
    },
  },
});
```

### Component-Level Error Handling

```typescript
function EntityList() {
  const { data, isLoading, error, refetch } = useEntities();

  if (isLoading) return <Spinner />;

  if (error) {
    return (
      <ErrorCard
        title="Failed to load entities"
        message={error.message}
        onRetry={() => refetch()}
      />
    );
  }

  return <EntityGrid entities={data} />;
}
```

## Loading States

### Suspense Pattern (Optional)

```typescript
import { Suspense } from 'react';
import { useSuspenseQuery } from '@tanstack/react-query';

function EntityListSuspense() {
  const { data } = useSuspenseQuery({
    queryKey: ['entities'],
    queryFn: () => api.get<Entity[]>('/api/v1/entities'),
  });

  return <EntityGrid entities={data} />;
}

// In parent
<Suspense fallback={<Spinner />}>
  <EntityListSuspense />
</Suspense>
```

### Skeleton Loading

```typescript
function EntityList() {
  const { data, isLoading } = useEntities();

  if (isLoading) {
    return (
      <div className="grid gap-4">
        {Array.from({ length: 3 }).map((_, i) => (
          <Skeleton key={i} className="h-24" />
        ))}
      </div>
    );
  }

  return <EntityGrid entities={data} />;
}
```

## Custom Hooks Pattern

### Complete Example

```typescript
// hooks/use-entities.ts
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { Entity, CreateEntityData, UpdateEntityData } from '@/types';

export function useEntities() {
  return useQuery({
    queryKey: ['entities'],
    queryFn: () => api.get<Entity[]>('/api/v1/entities'),
  });
}

export function useEntity(id: string) {
  return useQuery({
    queryKey: ['entities', id],
    queryFn: () => api.get<Entity>(`/api/v1/entities/${id}`),
    enabled: !!id,
  });
}

export function useCreateEntity() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CreateEntityData) =>
      api.post<Entity>('/api/v1/entities', data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['entities'] });
    },
  });
}

export function useUpdateEntity() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: UpdateEntityData }) =>
      api.patch<Entity>(`/api/v1/entities/${id}`, data),
    onSuccess: (entity) => {
      queryClient.setQueryData(['entities', entity.id], entity);
      queryClient.invalidateQueries({ queryKey: ['entities'] });
    },
  });
}

export function useDeleteEntity() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/entities/${id}`),
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: ['entities', id] });
      queryClient.invalidateQueries({ queryKey: ['entities'] });
    },
  });
}
```

## Best Practices

1. **Use React Query for server state** - Not useState for fetched data
2. **Use consistent query keys** - `['entities']`, `['entities', id]`
3. **Invalidate queries after mutations** - Keep data fresh
4. **Handle loading/error states** - Show appropriate UI
5. **Type your API responses** - `api.get<Entity[]>()`
6. **Extract reusable hooks** - One hook per resource
7. **Use optimistic updates** - For better UX on mutations
8. **Configure stale time** - Reduce unnecessary refetches

## Anti-Patterns to Avoid

### ❌ Don't use useState for server data

```tsx
// Bad
const [entities, setEntities] = useState([]);
useEffect(() => {
  fetchEntities().then(setEntities);
}, []);

// Good
const { data: entities } = useQuery({
  queryKey: ['entities'],
  queryFn: fetchEntities,
});
```

### ❌ Don't forget error handling

```tsx
// Bad
const { data } = useQuery({ queryKey: ['entities'], queryFn });
return data.map(...); // Crashes if loading or error!

// Good
const { data, isLoading, error } = useQuery({ queryKey: ['entities'], queryFn });
if (isLoading) return <Spinner />;
if (error) return <Error />;
return data.map(...);
```

### ❌ Don't use direct fetch

```tsx
// Bad - no auth headers
const response = await fetch('/api/v1/entities');

// Good - uses api wrapper with auth
const entities = await api.get<Entity[]>('/api/v1/entities');
```

## Summary

1. Use `api` wrapper from `@/lib/api` for HTTP requests
2. Use React Query for data fetching and caching
3. Use Supabase client for authentication
4. Create custom hooks for each resource (useEntities, useCreateEntity, etc.)
5. Always handle loading and error states
6. Invalidate queries after mutations
7. Type all API responses with TypeScript
