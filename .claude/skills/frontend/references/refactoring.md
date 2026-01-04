# Ellis Refactoring Guide

**Read this file when:** Updating legacy code, migrating SCSS, converting to
React Query, modernizing patterns

A step-by-step guide for modernizing existing Ellis frontend code.

## Refactoring Priorities

1. **SCSS to sx** - Remove global style dependencies
2. **Direct API to React Query** - Standardize data fetching
3. **File reorganization** - Improve discoverability
4. **TypeScript improvements** - Add missing types
5. **Export standardization** - Named exports preferred

## SCSS to sx Migration

### Step 1: Identify SCSS Dependencies

```tsx
// ❌ Before: Component with SCSS
import './TaskList.scss';

const TaskList = ({ tasks }) => (
  <div className="task-list">
    <h2 className="task-list__title">Tasks</h2>
    <div className="task-list__items">
      {tasks.map((task) => (
        <div className="task-list__item" key={task.id}>
          {task.name}
        </div>
      ))}
    </div>
  </div>
);
```

### Step 2: Convert to Box with sx

```tsx
// ✅ After: Using Box and sx
import { Box, Typography } from '@mui/material';

const TaskList = ({ tasks }: TaskListProps) => (
  <Box sx={{ p: 2 }}>
    <Typography variant="h5" sx={{ mb: 2 }}>
      Tasks
    </Typography>
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      {tasks.map((task) => (
        <Box
          key={task.id}
          sx={({ palette }) => ({
            p: 1.5,
            backgroundColor: palette.bui.background0,
            borderRadius: 1,
            '&:hover': {
              backgroundColor: palette.bui.background200
            }
          })}
        >
          {task.name}
        </Box>
      ))}
    </Box>
  </Box>
);
```

### Step 3: Remove SCSS File

```bash
# After verifying no other components use it
rm app/javascript/components/TaskList.scss
```

## API Calls to React Query

### Step 1: Identify Direct API Calls

```tsx
// ❌ Before: Direct fetch in component
const UserProfile = ({ userId }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`/api/users/${userId}`)
      .then((res) => res.json())
      .then((data) => {
        setUser(data);
        setLoading(false);
      });
  }, [userId]);

  if (loading) return <div>Loading...</div>;
  return <div>{user.name}</div>;
};
```

### Step 2: Create QueryOptions Factory

```tsx
// Create new file: app/javascript/services/users.ts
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

### Step 3: Update Component

```tsx
// ✅ After: Using React Query
import { useQuery } from '@tanstack/react-query';
import { userQueryOptions } from '~/services/users';

const UserProfile = ({ userId }: UserProfileProps) => {
  const { data: user, isLoading } = useQuery(userQueryOptions(userId));

  if (isLoading) return <Loading />;
  return <Box>{user.name}</Box>;
};
```

## Directory Restructuring

### Step 1: Identify Page-Specific Components

```
# ❌ Before: Flat structure
app/javascript/components/
├── MatterHeader.tsx
├── MatterTabs.tsx
├── MatterOverview.tsx
├── MatterDocuments.tsx
└── SharedButton.tsx
```

### Step 2: Create Page Folder

```bash
mkdir -p app/javascript/components/pages/MatterPage
```

### Step 3: Move Page-Specific Components

```
# ✅ After: Organized structure
app/javascript/components/
├── pages/
│   └── MatterPage/
│       ├── MatterPage.tsx
│       ├── MatterHeader.tsx
│       └── MatterTabs/
│           ├── OverviewTab.tsx
│           └── DocumentsTab.tsx
└── SharedButton.tsx  # Stays in shared
```

### Step 4: Update Imports

```tsx
// Update all imports
- import { MatterHeader } from '~/components/MatterHeader'
+ import { MatterHeader } from '~/components/pages/MatterPage/MatterHeader'
```

## TypeScript Improvements

### Step 1: Add Missing Props Interfaces

```tsx
// ❌ Before: No types
const TaskCard = ({ task, onComplete, onDelete }) => {
  // Component logic
};

// ✅ After: Proper interface
interface TaskCardProps {
  task: Task;
  onComplete: (taskId: string) => void;
  onDelete: (taskId: string) => void;
}

const TaskCard = ({ task, onComplete, onDelete }: TaskCardProps) => {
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
type DataResponse = {
  items: Array<{ id: string; name: string }>;
};

const processData = (data: DataResponse) => {
  return data.items.map((item) => item.name);
};
```

### Step 3: Extract and Share Types

```tsx
// If type is used in multiple files, move to types/
// app/javascript/types/task.ts
export type Task = {
  id: string;
  name: string;
  completed: boolean;
  dueDate?: Date;
};

export type TaskStatus = 'pending' | 'in_progress' | 'completed';
```

## Export Standardization

### Step 1: Convert Default to Named Exports

```tsx
// ❌ Before: Default export
const TaskList = () => {
  /* ... */
};
export default TaskList;

// ✅ After: Named export (except entry pages)
export const TaskList = () => {
  /* ... */
};
```

### Step 2: Update Imports

```tsx
// Update all imports
- import TaskList from '~/components/TaskList'
+ import { TaskList } from '~/components/TaskList'
```

## Icon Migration

### Replace Material Icons with Lucide

```tsx
// ❌ Before: Material Icons
import DeleteIcon from '@mui/icons-material/Delete';
import EditIcon from '@mui/icons-material/Edit';

<DeleteIcon fontSize="small" />;

// ✅ After: Lucide icons
import { TrashIcon, EditIcon } from 'lucide-react';

<Box component={TrashIcon} sx={{ width: 20, height: 20 }} />;
```

## Refactoring Checklist

For each component you refactor:

- [ ] Remove SCSS imports and files
- [ ] Convert styles to Box with sx prop
- [ ] Replace direct API calls with React Query
- [ ] Add TypeScript interfaces for props
- [ ] Replace `any` types with specific types
- [ ] Move to appropriate directory (pages vs shared)
- [ ] Convert to named exports (unless entry page)
- [ ] Replace Material Icons with Lucide
- [ ] Extract reusable logic to custom hooks
- [ ] Add loading and error states
- [ ] Update tests if they exist
- [ ] Verify no regressions

## Maintaining Backward Compatibility

When refactoring:

1. **Keep old exports temporarily**

   ```tsx
   // New location with named export
   export const TaskList = () => {
     /* ... */
   };

   // Temporary compatibility export
   export default TaskList;
   ```

2. **Add deprecation comments**

   ```tsx
   /**
    * @deprecated Import from '~/components/pages/TaskPage/TaskList' instead
    */
   ```

3. **Update imports gradually**
   - Update imports file by file
   - Run tests after each change
   - Remove compatibility exports after all updates
