# Lib Module

Utility libraries: API client, Supabase setup, React Query configuration.

## Quick Reference

- **Primary files**: `api.ts`, `queryClient.ts`, `auth-utils.ts`, `utils.ts`
- **Depends on**: `@supabase/supabase-js`, `@tanstack/react-query`
- **Used by**: `hooks/`, `pages/`, `components/`
- **Test location**: `lib/*.test.ts`

## Key Patterns

- `api.ts` wraps fetch with auth headers and error handling
- React Query client configured in `queryClient.ts`
- Supabase client initialized with env vars
- Utility functions in `utils.ts` (cn for classnames, etc.)

## Entry Points

- `api` - Configured fetch wrapper with auth
- `queryClient` - React Query client instance
- `supabase` - Supabase client instance
- `cn()` - Classname merge utility (tailwind-merge)

## Common Tasks

### Make an API call
```typescript
import { api } from '@/lib/api';

const response = await api.get<EntityResponse>('/api/v1/entities');
const data = await api.post<ChatResponse>('/api/v1/chat', { message });
```

### Use with React Query
```typescript
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';

const { data, isLoading } = useQuery({
  queryKey: ['entities'],
  queryFn: () => api.get('/api/v1/entities'),
});
```

### Merge classnames
```typescript
import { cn } from '@/lib/utils';

<div className={cn('base-class', isActive && 'active-class')} />
```

## Pitfalls

- API calls throw on non-2xx responses - wrap in try/catch or use React Query
- Supabase client reads from `VITE_SUPABASE_*` env vars
- Auth token automatically attached by `api` wrapper

## Related

- `../hooks/AGENTS.md` - Hooks that use api client
- `../types/AGENTS.md` - Response type definitions
