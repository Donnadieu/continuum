# Continuum Refactoring Guide

**Read this file when:** Updating legacy code, improving patterns, converting to
React Query, modernizing components

A step-by-step guide for modernizing Continuum frontend code.

## Refactoring Priorities

1. **Direct API to React Query** - Standardize data fetching
2. **Extract custom hooks** - Separate logic from presentation
3. **TypeScript improvements** - Add missing types
4. **Component organization** - Improve file structure
5. **Export standardization** - Named exports preferred

## API Calls to React Query

### Step 1: Identify Direct API Calls

```tsx
// ❌ Before: Direct fetch in component
const UserProfile = ({ userId }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.get(`/api/v1/users/${userId}`)
      .then((data) => {
        setUser(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, [userId]);

  if (loading) return <div>Loading...</div>;
  if (error) return <div>Error: {error}</div>;
  return <div>{user.name}</div>;
};
```

### Step 2: Create React Query Hook

```tsx
// Create new file: src/hooks/use-user.ts
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { User } from '@/types';

export function useUser(userId: string) {
  return useQuery({
    queryKey: ['users', userId],
    queryFn: () => api.get<User>(`/api/v1/users/${userId}`),
    enabled: !!userId,
  });
}
```

### Step 3: Update Component

```tsx
// ✅ After: Using React Query hook
import { useUser } from '@/hooks/use-user';
import { Spinner } from '@/components/ui/spinner';

const UserProfile = ({ userId }: { userId: string }) => {
  const { data: user, isLoading, error } = useUser(userId);

  if (isLoading) return <Spinner />;
  if (error) return <div>Error: {error.message}</div>;

  return <div>{user.name}</div>;
};
```

## Extract Custom Hooks

### Step 1: Identify Complex State Logic

```tsx
// ❌ Before: State logic mixed with UI
const SearchPage = () => {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [debouncedQuery, setDebouncedQuery] = useState('');

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(query);
    }, 300);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    if (!debouncedQuery) return;
    setLoading(true);
    api.get(`/api/v1/search?q=${debouncedQuery}`)
      .then(setResults)
      .finally(() => setLoading(false));
  }, [debouncedQuery]);

  return (
    // 100+ lines of JSX
  );
};
```

### Step 2: Extract Hook

```tsx
// src/hooks/use-search.ts
import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';

export function useSearch(initialQuery = '') {
  const [query, setQuery] = useState(initialQuery);
  const [debouncedQuery, setDebouncedQuery] = useState(initialQuery);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), 300);
    return () => clearTimeout(timer);
  }, [query]);

  const { data: results = [], isLoading } = useQuery({
    queryKey: ['search', debouncedQuery],
    queryFn: () => api.get(`/api/v1/search?q=${debouncedQuery}`),
    enabled: !!debouncedQuery,
  });

  return { query, setQuery, results, isLoading };
}
```

### Step 3: Simplify Component

```tsx
// ✅ After: Clean component
const SearchPage = () => {
  const { query, setQuery, results, isLoading } = useSearch();

  return (
    <div className="space-y-4">
      <SearchInput value={query} onChange={setQuery} />
      {isLoading ? <Spinner /> : <SearchResults results={results} />}
    </div>
  );
};
```

## Directory Restructuring

### Step 1: Identify Page-Specific Components

```
# ❌ Before: Flat structure
src/components/
├── ChatHeader.tsx
├── ChatInput.tsx
├── ChatMessageList.tsx
├── Button.tsx
└── Card.tsx
```

### Step 2: Create Feature Folders

```bash
mkdir -p src/components/chat
```

### Step 3: Move Page-Specific Components

```
# ✅ After: Organized structure
src/components/
├── chat/
│   ├── chat-interface.tsx
│   ├── chat-header.tsx
│   ├── chat-input.tsx
│   └── message-list.tsx
├── ui/
│   ├── button.tsx
│   └── card.tsx
```

### Step 4: Update Imports

```tsx
// Update all imports
- import { ChatHeader } from '@/components/ChatHeader'
+ import { ChatHeader } from '@/components/chat/chat-header'
```

## TypeScript Improvements

### Step 1: Add Missing Props Interfaces

```tsx
// ❌ Before: No types
const EntityCard = ({ entity, onSelect, onDelete }) => {
  // Component logic
};

// ✅ After: Proper interface
interface EntityCardProps {
  entity: Entity;
  onSelect: (entity: Entity) => void;
  onDelete: (entityId: string) => void;
}

const EntityCard = ({ entity, onSelect, onDelete }: EntityCardProps) => {
  // Component logic
};
```

### Step 2: Replace any with Specific Types

```tsx
// ❌ Before: Using any
const processData = (data: any) => {
  return data.items.map((item: any) => item.name);
};

// ✅ After: Specific types
interface DataResponse {
  items: Array<{ id: string; name: string }>;
}

const processData = (data: DataResponse) => {
  return data.items.map((item) => item.name);
};
```

### Step 3: Type API Responses

```tsx
// ❌ Before: Untyped API call
const entities = await api.get('/api/v1/entities');

// ✅ After: Typed API call
import type { Entity } from '@/types';

const entities = await api.get<Entity[]>('/api/v1/entities');
```

## Export Standardization

### Step 1: Convert Default to Named Exports

```tsx
// ❌ Before: Default export
const EntityList = () => {
  /* ... */
};
export default EntityList;

// ✅ After: Named export (except page entry points)
export const EntityList = () => {
  /* ... */
};
```

### Step 2: Update Imports

```tsx
// Update all imports
- import EntityList from '@/components/EntityList'
+ import { EntityList } from '@/components/EntityList'
```

## State Management Cleanup

### Replace useState + useEffect with React Query

```tsx
// ❌ Before: Manual data management
const [entities, setEntities] = useState<Entity[]>([]);
const [loading, setLoading] = useState(true);

useEffect(() => {
  api.get<Entity[]>('/api/v1/entities')
    .then(setEntities)
    .finally(() => setLoading(false));
}, []);

const handleDelete = (id: string) => {
  api.delete(`/api/v1/entities/${id}`).then(() => {
    setEntities(prev => prev.filter(e => e.id !== id));
  });
};

// ✅ After: React Query
const { data: entities = [], isLoading } = useEntities();
const deleteEntity = useDeleteEntity();

const handleDelete = (id: string) => {
  deleteEntity.mutate(id);
};
```

### Replace Derived State with useMemo

```tsx
// ❌ Before: useEffect for derived state
const [filteredItems, setFilteredItems] = useState([]);

useEffect(() => {
  setFilteredItems(items.filter(item => item.active));
}, [items]);

// ✅ After: Calculate during render
const filteredItems = useMemo(
  () => items.filter(item => item.active),
  [items]
);
```

## Component Composition

### Extract Smaller Components

```tsx
// ❌ Before: Large component (200+ lines)
const Dashboard = () => {
  return (
    <div>
      {/* 50 lines of header JSX */}
      {/* 100 lines of stats JSX */}
      {/* 50 lines of table JSX */}
    </div>
  );
};

// ✅ After: Composed from smaller components
const Dashboard = () => {
  return (
    <div className="space-y-6">
      <DashboardHeader />
      <StatsOverview />
      <RecentActivity />
    </div>
  );
};
```

## Refactoring Checklist

For each component you refactor:

- [ ] Replace direct API calls with React Query hooks
- [ ] Extract complex state logic to custom hooks
- [ ] Add TypeScript interfaces for props
- [ ] Replace `any` types with specific types
- [ ] Move to appropriate directory (feature vs shared)
- [ ] Convert to named exports (unless page entry)
- [ ] Break large components into smaller pieces
- [ ] Use `cn()` for conditional class composition
- [ ] Add loading and error states
- [ ] Update tests if they exist
- [ ] Verify no regressions

## Maintaining Backward Compatibility

When refactoring shared components:

1. **Keep old exports temporarily**

   ```tsx
   // New location with named export
   export const EntityList = () => {
     /* ... */
   };

   // Temporary compatibility export
   export default EntityList;
   ```

2. **Add deprecation comments**

   ```tsx
   /**
    * @deprecated Import from '@/components/entities/entity-list' instead
    */
   ```

3. **Update imports gradually**
   - Update imports file by file
   - Run tests after each change
   - Remove compatibility exports after all updates
