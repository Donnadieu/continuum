# Hooks Module

Custom React hooks for authentication, data fetching, and UI state.

## Quick Reference

- **Primary files**: `use-auth.ts`, `use-continuum.ts`, `use-onboarding.ts`, `use-toast.ts`
- **Depends on**: `lib/`, `@tanstack/react-query`, `@supabase/supabase-js`
- **Used by**: `pages/`, `components/`
- **Test location**: Component tests that use hooks

## Key Patterns

- `useAuth()` for authentication state and actions
- `useContinuum()` for main data queries (entities, conversations)
- React Query for server state management
- Toast notifications via `useToast()`

## Entry Points

- `useAuth()` - Auth state, login, logout, user info
- `useContinuum()` - Entities, conversations, chat operations
- `useOnboarding()` - Onboarding flow state
- `useToast()` - Toast notifications
- `useMobile()` - Mobile viewport detection

## Common Tasks

### Check auth state
```typescript
import { useAuth } from '@/hooks/use-auth';

function Component() {
  const { user, isLoading, signOut } = useAuth();

  if (isLoading) return <Spinner />;
  if (!user) return <Navigate to="/login" />;

  return <div>Welcome, {user.email}</div>;
}
```

### Fetch and display data
```typescript
import { useContinuum } from '@/hooks/use-continuum';

function EntityList() {
  const { entities, isLoading, error } = useContinuum();

  if (isLoading) return <Spinner />;
  if (error) return <Error message={error.message} />;

  return entities.map(e => <EntityCard key={e.id} entity={e} />);
}
```

### Show toast notification
```typescript
import { useToast } from '@/hooks/use-toast';

function Component() {
  const { toast } = useToast();

  const handleSave = () => {
    // ... save logic
    toast({ title: 'Saved!', description: 'Changes saved successfully' });
  };
}
```

## Pitfalls

- `useAuth()` must be used within `AuthProvider` context
- React Query caches data - use `invalidateQueries` to refresh
- Don't call hooks conditionally (React rules of hooks)

## Related

- `../lib/AGENTS.md` - API client used by hooks
- `../components/AGENTS.md` - Components that use hooks
- `../pages/AGENTS.md` - Pages that use hooks
