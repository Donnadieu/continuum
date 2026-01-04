# Andela Data Fetching with Custom API Wrapper

**Read this file when:** Calling APIs, fetching data, handling responses,
working with backend endpoints

## Core Principles for Andela

- **Use the custom `Api` wrapper** from `lib/api.ts` for all data fetching
- **No React Query** - Andela uses a custom API wrapper, not
  @tanstack/react-query
- **Type-safe responses** with `ApiResponse<T, E>` discriminated union
- **Handle success/error states explicitly** in components
- **Use `authStore`** for authentication state management

## API Client Structure

### The Api Wrapper

Located at `src/lib/api.ts`:

```typescript
import { authStore } from './authStore';

export type ApiResponse<T, E = string> =
  | { success: true; data: T }
  | { success: false; error: E };

export const Api = {
  async get<T, E = string>(url: string): Promise<ApiResponse<T, E>> {
    try {
      const response = await fetch(url, {
        headers: getHeaders()
      });
      return handleResponse<T, E>(response);
    } catch (error) {
      return { success: false, error: 'Network error' as E };
    }
  },

  async post<T, E = string>(
    url: string,
    body: unknown
  ): Promise<ApiResponse<T, E>> {
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify(body)
      });
      return handleResponse<T, E>(response);
    } catch (error) {
      return { success: false, error: 'Network error' as E };
    }
  },

  async patch<T, E = string>(
    url: string,
    body: unknown
  ): Promise<ApiResponse<T, E>> {
    // Similar to post with PATCH method
  },

  async delete<T, E = string>(url: string): Promise<ApiResponse<T, E>> {
    // Similar to get with DELETE method
  }
};
```

### Response Handling

```typescript
async function handleResponse<T, E>(
  response: Response
): Promise<ApiResponse<T, E>> {
  if (response.ok) {
    const data = await response.json();
    return { success: true, data };
  }

  const error = await response.json().catch(() => ({ error: 'Unknown error' }));
  return { success: false, error: error.error as E };
}

function getHeaders(): HeadersInit {
  const token = authStore.getToken();
  return {
    'Content-Type': 'application/json',
    ...(token && { Authorization: `Bearer ${token}` })
  };
}
```

## Usage in Components

### Basic GET Request

```tsx
import { useState, useEffect } from 'react';
import { Api, type ApiResponse } from '@/lib/api';

interface User {
  id: string;
  email: string;
  firstName: string;
  lastName: string;
}

export function UserProfile({ userId }: { userId: string }) {
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchUser() {
      setLoading(true);
      const response = await Api.get<User>(`/api/users/${userId}`);

      if (response.success) {
        setUser(response.data);
        setError(null);
      } else {
        setError(response.error);
        setUser(null);
      }

      setLoading(false);
    }

    fetchUser();
  }, [userId]);

  if (loading) return <div>Loading...</div>;
  if (error) return <div>Error: {error}</div>;
  if (!user) return null;

  return (
    <div>
      <h1>
        {user.firstName} {user.lastName}
      </h1>
      <p>{user.email}</p>
    </div>
  );
}
```

### POST Request with Form

```tsx
import { useState } from 'react';
import { Api } from '@/lib/api';

interface CreateUserData {
  email: string;
  firstName: string;
  lastName: string;
}

interface User {
  id: string;
  email: string;
  firstName: string;
  lastName: string;
}

export function CreateUserForm() {
  const [formData, setFormData] = useState<CreateUserData>({
    email: '',
    firstName: '',
    lastName: ''
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    const response = await Api.post<User>('/api/users', formData);

    if (response.success) {
      // Handle success - redirect, show message, etc.
      console.log('User created:', response.data);
    } else {
      setError(response.error);
    }

    setSubmitting(false);
  }

  return (
    <form onSubmit={handleSubmit}>
      <input
        type="email"
        value={formData.email}
        onChange={(e) => setFormData({ ...formData, email: e.target.value })}
        placeholder="Email"
      />
      <input
        type="text"
        value={formData.firstName}
        onChange={(e) =>
          setFormData({ ...formData, firstName: e.target.value })
        }
        placeholder="First Name"
      />
      <input
        type="text"
        value={formData.lastName}
        onChange={(e) => setFormData({ ...formData, lastName: e.target.value })}
        placeholder="Last Name"
      />

      {error && <div className="text-red-500">{error}</div>}

      <button type="submit" disabled={submitting}>
        {submitting ? 'Creating...' : 'Create User'}
      </button>
    </form>
  );
}
```

## Authentication with authStore

### The Auth Store Pattern

Located at `src/lib/authStore.ts`:

```typescript
interface User {
  id: string;
  email: string;
  firstName: string;
  lastName: string;
  role: string;
}

interface AuthStore {
  user: User | null;
  token: string | null;
  getToken: () => string | null;
  getUser: () => Promise<User | null>;
  setUser: (user: User, token: string) => void;
  clearUser: () => void;
  isAuthenticated: () => boolean;
}

export const authStore: AuthStore = {
  user: null,
  token: null,

  getToken() {
    if (this.token) return this.token;
    return localStorage.getItem('authToken');
  },

  async getUser() {
    if (this.user) return this.user;

    const token = this.getToken();
    if (!token) return null;

    const response = await Api.get<User>('/api/users/me');
    if (response.success) {
      this.user = response.data;
      return this.user;
    }

    return null;
  },

  setUser(user: User, token: string) {
    this.user = user;
    this.token = token;
    localStorage.setItem('authToken', token);
  },

  clearUser() {
    this.user = null;
    this.token = null;
    localStorage.removeItem('authToken');
  },

  isAuthenticated() {
    return !!this.getToken();
  }
};
```

### Using authStore in React Router Loaders

```typescript
// router.tsx
import { redirect } from 'react-router-dom';
import { authStore } from '@/lib/authStore';

{
  path: '/dashboard',
  lazy: async () => {
    const { DashboardPage } = await import('@/pages/dashboard');
    return {
      Component: DashboardPage,
      loader: async () => {
        const user = await authStore.getUser();
        if (!user) {
          return redirect('/login');
        }
        return { user };
      },
    };
  },
}
```

### Using Loader Data in Components

```tsx
import { useLoaderData } from 'react-router-dom';

interface DashboardLoaderData {
  user: User;
}

export function DashboardPage() {
  const { user } = useLoaderData() as DashboardLoaderData;

  return (
    <div>
      <h1>Welcome, {user.firstName}!</h1>
    </div>
  );
}
```

## Custom Hooks for Data Fetching

### Creating a Custom Hook

```typescript
// hooks/use-user.ts
import { useState, useEffect, useCallback } from 'react';
import { Api } from '@/lib/api';

interface User {
  id: string;
  email: string;
  firstName: string;
  lastName: string;
}

interface UseUserReturn {
  user: User | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useUser(userId: string): UseUserReturn {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchUser = useCallback(async () => {
    setLoading(true);
    const response = await Api.get<User>(`/api/users/${userId}`);

    if (response.success) {
      setUser(response.data);
      setError(null);
    } else {
      setError(response.error);
      setUser(null);
    }

    setLoading(false);
  }, [userId]);

  useEffect(() => {
    fetchUser();
  }, [fetchUser]);

  return { user, loading, error, refetch: fetchUser };
}
```

### Using the Custom Hook

```tsx
import { useUser } from '@/hooks/use-user';

export function UserCard({ userId }: { userId: string }) {
  const { user, loading, error, refetch } = useUser(userId);

  if (loading) return <div>Loading...</div>;
  if (error)
    return (
      <div>
        Error: {error}
        <button onClick={refetch}>Retry</button>
      </div>
    );
  if (!user) return null;

  return (
    <div className="rounded-lg border p-4">
      <h2>
        {user.firstName} {user.lastName}
      </h2>
      <p>{user.email}</p>
    </div>
  );
}
```

## Error Handling Patterns

### Typed Error Responses

```typescript
interface ValidationError {
  field: string;
  message: string;
}

interface CreateUserError {
  error: string;
  details?: ValidationError[];
}

async function createUser(data: CreateUserData) {
  const response = await Api.post<User, CreateUserError>('/api/users', data);

  if (response.success) {
    return { user: response.data };
  }

  // Handle typed error
  if (response.error.details) {
    const fieldErrors = response.error.details.reduce(
      (acc, err) => {
        acc[err.field] = err.message;
        return acc;
      },
      {} as Record<string, string>
    );
    return { fieldErrors };
  }

  return { generalError: response.error.error };
}
```

### Global Error Handling

```typescript
// lib/api.ts
async function handleResponse<T, E>(
  response: Response
): Promise<ApiResponse<T, E>> {
  // Handle 401 globally
  if (response.status === 401) {
    authStore.clearUser();
    window.location.href = '/login';
    return { success: false, error: 'Session expired' as E };
  }

  // Handle other errors
  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ error: 'Unknown error' }));
    return { success: false, error: error.error as E };
  }

  const data = await response.json();
  return { success: true, data };
}
```

## Loading and Error States

### Consistent Loading Component

```tsx
interface LoadingStateProps {
  loading: boolean;
  error: string | null;
  children: React.ReactNode;
  onRetry?: () => void;
}

export function LoadingState({
  loading,
  error,
  children,
  onRetry
}: LoadingStateProps) {
  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-4">
        <p className="text-red-600">{error}</p>
        {onRetry && (
          <button
            onClick={onRetry}
            className="mt-2 text-sm text-red-600 underline"
          >
            Try again
          </button>
        )}
      </div>
    );
  }

  return <>{children}</>;
}
```

### Usage

```tsx
export function UserProfile({ userId }: { userId: string }) {
  const { user, loading, error, refetch } = useUser(userId);

  return (
    <LoadingState loading={loading} error={error} onRetry={refetch}>
      {user && (
        <div>
          <h1>
            {user.firstName} {user.lastName}
          </h1>
        </div>
      )}
    </LoadingState>
  );
}
```

## Best Practices

1. **Always handle both success and error states** - Never assume API calls
   succeed
2. **Use TypeScript generics** - `Api.get<User>()` for type-safe responses
3. **Extract reusable hooks** - For data fetching patterns used in multiple
   places
4. **Use loaders for route data** - Fetch data before component renders
5. **Show loading indicators** - Always provide feedback during API calls
6. **Handle 401 globally** - Redirect to login on authentication errors
7. **Type your errors** - Use `ApiResponse<T, E>` for typed error handling
8. **Use authStore for auth state** - Don't store tokens in component state

## Anti-Patterns to Avoid

### Don't use React Query or other data fetching libraries

```tsx
// Bad - using React Query
import { useQuery } from '@tanstack/react-query';

const { data } = useQuery({
  queryKey: ['user'],
  queryFn: fetchUser
});

// Good - using custom Api wrapper
const [user, setUser] = useState<User | null>(null);

useEffect(() => {
  Api.get<User>('/api/users/me').then((res) => {
    if (res.success) setUser(res.data);
  });
}, []);
```

### Don't use fetch directly

```tsx
// Bad - direct fetch
const response = await fetch('/api/users');
const data = await response.json();

// Good - using Api wrapper
const response = await Api.get<User[]>('/api/users');
if (response.success) {
  // Use response.data
}
```

### Don't ignore error states

```tsx
// Bad - ignoring errors
const response = await Api.get<User>('/api/users/me');
setUser(response.data); // TypeScript error! response might be error

// Good - handling both cases
const response = await Api.get<User>('/api/users/me');
if (response.success) {
  setUser(response.data);
} else {
  setError(response.error);
}
```

## Summary

1. Use the custom `Api` wrapper from `lib/api.ts` for all data fetching
2. Handle success/error with `ApiResponse<T, E>` discriminated union
3. Use `authStore` for authentication state and token management
4. Create custom hooks for reusable data fetching patterns
5. Use React Router loaders for route-level data fetching
6. Always show loading and error states to users
7. Type your API responses for type safety
