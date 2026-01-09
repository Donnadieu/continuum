# Pages Module

Page-level components for routing and data orchestration.

## Quick Reference

- **Primary files**: `chat.tsx`, `dashboard.tsx`, `sources.tsx`, `memory.tsx`, `onboarding.tsx`
- **Depends on**: `components/`, `hooks/`, `lib/`
- **Used by**: Router (App.tsx)
- **Test location**: E2E tests or page-specific tests

## Key Patterns

- Pages handle routing and top-level data fetching
- Compose feature components from `components/`
- Use hooks for auth checks and data
- Protected pages redirect unauthenticated users
- Page-level error boundaries for graceful failures

## Entry Points

- `ChatPage` - Main chat interface
- `DashboardPage` - Overview dashboard with stats
- `SourcesPage` - Data source management
- `MemoryPage` - Memory/entity browser
- `OnboardingPage` - New user onboarding flow
- `LandingPage` - Public landing page
- `HomePage` - Authenticated home/redirect

## Common Tasks

### Create a protected page
```typescript
import { useAuth } from '@/hooks/use-auth';
import { Navigate } from 'react-router-dom';
import { Layout } from '@/components/layout';

export function MyPage() {
  const { user, isLoading } = useAuth();

  if (isLoading) return <LoadingSpinner />;
  if (!user) return <Navigate to="/login" />;

  return (
    <Layout>
      <h1>My Page</h1>
      {/* Page content */}
    </Layout>
  );
}
```

### Fetch page data
```typescript
import { useContinuum } from '@/hooks/use-continuum';

export function EntitiesPage() {
  const { entities, isLoading, error } = useContinuum();

  if (isLoading) return <PageSkeleton />;
  if (error) return <PageError error={error} />;

  return (
    <Layout>
      <EntityList entities={entities} />
    </Layout>
  );
}
```

## Pitfalls

- Always check `isLoading` before rendering data
- Protected pages need auth check at top of component
- Use `Layout` wrapper for consistent page structure
- Handle error states gracefully

## Related

- `../components/AGENTS.md` - Components composed by pages
- `../hooks/AGENTS.md` - Data and auth hooks
- `../lib/AGENTS.md` - API client
