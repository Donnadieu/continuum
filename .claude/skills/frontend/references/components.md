# Andela Component Structure and Organization

**Read this file when:** Creating new components, organizing files, extracting
logic to hooks, deciding component structure

## Andela Directory Structure

### Project Layout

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

### Base Components

Reusable UI components live in `src/components/base/`:

```
components/base/
├── Button/
│   ├── button.tsx          # Component implementation
│   ├── Button.test.tsx     # Vitest tests
│   └── Button.stories.tsx  # Storybook stories
├── Input/
│   └── input.tsx
├── MultiSelect/
│   └── multi-select.tsx
```

### Blocks (Composed Components)

More complex components composed from base components:

```
components/blocks/
├── ResumeUpload/
│   ├── resume-upload.tsx
│   ├── ResumeUpload.test.tsx
│   └── ResumeUpload.stories.tsx
├── UserCard/
│   └── user-card.tsx
```

## Component Patterns

### Standard Component Structure

```tsx
import { forwardRef } from 'react';
import cn from '@/utils/cn';

interface ButtonProps extends React.ComponentProps<'button'> {
  variant?: 'primary' | 'secondary' | 'outline';
  size?: 'sm' | 'md' | 'lg';
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    { variant = 'primary', size = 'md', className, children, ...props },
    ref
  ) => {
    return (
      <button
        ref={ref}
        className={cn(
          'rounded-4xl font-sans font-semibold whitespace-nowrap',
          variantStyles[variant],
          sizeStyles[size],
          className
        )}
        {...props}
      >
        {children}
      </button>
    );
  }
);

Button.displayName = 'Button';

const variantStyles = {
  primary: 'bg-primary text-white hover:bg-primary-dark',
  secondary: 'bg-secondary-lighter text-black hover:bg-secondary',
  outline: 'border border-current bg-transparent'
};

const sizeStyles = {
  sm: 'px-3 py-1 text-sm',
  md: 'px-4 py-2 text-base',
  lg: 'px-6 py-3 text-lg'
};
```

### Props Pattern with ComponentProps

Always extend native HTML element props:

```tsx
// For button elements
interface ButtonProps extends React.ComponentProps<'button'> {
  variant?: 'primary' | 'secondary';
}

// For input elements
interface InputProps extends React.ComponentProps<'input'> {
  error?: string;
}

// For div elements
interface CardProps extends React.ComponentProps<'div'> {
  elevation?: 'none' | 'sm' | 'md';
}
```

### ForwardRef Pattern

Use forwardRef for input components:

```tsx
import { forwardRef } from 'react';
import cn from '@/utils/cn';

interface InputProps extends React.ComponentProps<'input'> {
  error?: string;
  label?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className, error, label, id, ...props }, ref) => {
    return (
      <div className="flex flex-col gap-1">
        {label && (
          <label htmlFor={id} className="text-sm font-medium text-gray-700">
            {label}
          </label>
        )}
        <input
          ref={ref}
          id={id}
          className={cn(
            'rounded-md border px-3 py-2',
            'focus:outline-none focus:ring-2 focus:ring-primary',
            error ? 'border-red-500' : 'border-gray-300',
            className
          )}
          {...props}
        />
        {error && <p className="text-sm text-red-500">{error}</p>}
      </div>
    );
  }
);

Input.displayName = 'Input';
```

### Compound Component Pattern

For complex components with multiple related parts:

```tsx
import { createContext, useContext, useState } from 'react';

// Context
interface TabsContextValue {
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

const TabsContext = createContext<TabsContextValue | null>(null);

function useTabsContext() {
  const context = useContext(TabsContext);
  if (!context) {
    throw new Error('Tabs components must be used within Tabs');
  }
  return context;
}

// Root component
interface TabsProps {
  defaultTab: string;
  children: React.ReactNode;
}

export function Tabs({ defaultTab, children }: TabsProps) {
  const [activeTab, setActiveTab] = useState(defaultTab);

  return (
    <TabsContext.Provider value={{ activeTab, setActiveTab }}>
      <div className="flex flex-col">{children}</div>
    </TabsContext.Provider>
  );
}

// Tab list
interface TabListProps {
  children: React.ReactNode;
}

Tabs.List = function TabList({ children }: TabListProps) {
  return <div className="flex gap-2 border-b">{children}</div>;
};

// Tab trigger
interface TabTriggerProps {
  value: string;
  children: React.ReactNode;
}

Tabs.Trigger = function TabTrigger({ value, children }: TabTriggerProps) {
  const { activeTab, setActiveTab } = useTabsContext();

  return (
    <button
      onClick={() => setActiveTab(value)}
      className={cn(
        'px-4 py-2 font-medium',
        activeTab === value
          ? 'border-b-2 border-primary text-primary'
          : 'text-gray-500 hover:text-gray-700'
      )}
    >
      {children}
    </button>
  );
};

// Tab content
interface TabContentProps {
  value: string;
  children: React.ReactNode;
}

Tabs.Content = function TabContent({ value, children }: TabContentProps) {
  const { activeTab } = useTabsContext();

  if (activeTab !== value) return null;

  return <div className="py-4">{children}</div>;
};
```

Usage:

```tsx
<Tabs defaultTab="overview">
  <Tabs.List>
    <Tabs.Trigger value="overview">Overview</Tabs.Trigger>
    <Tabs.Trigger value="details">Details</Tabs.Trigger>
  </Tabs.List>
  <Tabs.Content value="overview">Overview content</Tabs.Content>
  <Tabs.Content value="details">Details content</Tabs.Content>
</Tabs>
```

## Custom Hooks

### Hook Organization

```
hooks/
├── file-upload/
│   ├── use-file-upload.ts
│   ├── use-drag-and-drop.ts
│   └── index.ts
├── use-debounce.ts
└── use-local-storage.ts
```

### Basic Custom Hook

```typescript
import { useState, useCallback } from 'react';

interface UseToggleReturn {
  value: boolean;
  toggle: () => void;
  setTrue: () => void;
  setFalse: () => void;
}

export function useToggle(initialValue = false): UseToggleReturn {
  const [value, setValue] = useState(initialValue);

  const toggle = useCallback(() => setValue((v) => !v), []);
  const setTrue = useCallback(() => setValue(true), []);
  const setFalse = useCallback(() => setValue(false), []);

  return { value, toggle, setTrue, setFalse };
}
```

### Complex Business Logic Hook

```typescript
import { useState, useCallback } from 'react';
import { Api } from '@/lib/api';

interface UseFileUploadOptions {
  maxSize?: number;
  allowedTypes?: string[];
  onSuccess?: (url: string) => void;
  onError?: (error: string) => void;
}

interface UseFileUploadReturn {
  file: File | null;
  uploading: boolean;
  progress: number;
  error: string | null;
  selectFile: (file: File) => void;
  upload: () => Promise<void>;
  reset: () => void;
}

export function useFileUpload(
  options: UseFileUploadOptions = {}
): UseFileUploadReturn {
  const {
    maxSize = 10 * 1024 * 1024,
    allowedTypes,
    onSuccess,
    onError
  } = options;

  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const selectFile = useCallback(
    (selectedFile: File) => {
      setError(null);

      if (selectedFile.size > maxSize) {
        setError(`File size must be less than ${maxSize / 1024 / 1024}MB`);
        return;
      }

      if (allowedTypes && !allowedTypes.includes(selectedFile.type)) {
        setError(`File type must be one of: ${allowedTypes.join(', ')}`);
        return;
      }

      setFile(selectedFile);
    },
    [maxSize, allowedTypes]
  );

  const upload = useCallback(async () => {
    if (!file) return;

    setUploading(true);
    setProgress(0);
    setError(null);

    const formData = new FormData();
    formData.append('file', file);

    const response = await Api.post<{ url: string }>('/api/upload', formData);

    if (response.success) {
      setProgress(100);
      onSuccess?.(response.data.url);
    } else {
      setError(response.error);
      onError?.(response.error);
    }

    setUploading(false);
  }, [file, onSuccess, onError]);

  const reset = useCallback(() => {
    setFile(null);
    setUploading(false);
    setProgress(0);
    setError(null);
  }, []);

  return { file, uploading, progress, error, selectFile, upload, reset };
}
```

## Export Conventions

### Named Exports (Preferred)

```tsx
// components/base/Button/button.tsx
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(...);

// Import
import { Button } from '@/components/base/Button/button';
```

### Default Exports (Page Components Only)

Only use for entry page components:

```tsx
// pages/signup/signup-page.tsx
export default function SignupPage() {
  return <div>Signup Page</div>;
}

// Import in router
const { default: SignupPage } = await import('@/pages/signup/signup-page');
```

## File Organization Rules

### When to Create Subfolders

Create a subfolder when you have related files:

```
components/base/Button/
├── button.tsx          # Component
├── Button.test.tsx     # Tests
└── Button.stories.tsx  # Storybook
```

### When to Promote to Shared

Promote to shared components when used in 3+ places:

```tsx
// Started in a specific page
pages / signup / StatusBadge.tsx;

// After reuse, promote to shared
components / base / StatusBadge / status - badge.tsx;
```

## Component Size Guidelines

### Keep Components Small (~50-100 lines)

```tsx
// Good: Small, focused component
const TaskItem = ({ task, onComplete }: TaskItemProps) => {
  return (
    <div className="flex items-center gap-4 p-4">
      <Checkbox checked={task.completed} onChange={() => onComplete(task.id)} />
      <span className="flex-1">{task.title}</span>
      <Badge variant={task.priority}>{task.priority}</Badge>
    </div>
  );
};
```

### Split Large Components

```tsx
// Bad: Component doing too much
const MassiveForm = () => {
  // 20+ state variables
  // Multiple useEffects
  // 200+ lines of JSX
};

// Good: Split into smaller pieces
const CreateUserForm = () => {
  const form = useUserForm();

  return (
    <form onSubmit={form.handleSubmit}>
      <FormHeader title="Create User" />
      <PersonalInfoSection form={form} />
      <AddressSection form={form} />
      <FormActions loading={form.submitting} />
    </form>
  );
};
```

## React Guidelines

### Avoid Unnecessary useEffect

**Before using useEffect, ask:** Can this be calculated during render?

```tsx
// Bad: useEffect for derived state
const [filteredItems, setFilteredItems] = useState([]);

useEffect(() => {
  setFilteredItems(items.filter((item) => item.active));
}, [items]);

// Good: Calculate during render
const filteredItems = useMemo(
  () => items.filter((item) => item.active),
  [items]
);

// Or just calculate inline if cheap
const filteredItems = items.filter((item) => item.active);
```

### Use React.memo for Performance

```tsx
import { memo } from 'react';

interface ExpensiveListItemProps {
  item: Item;
  onSelect: (id: string) => void;
}

export const ExpensiveListItem = memo(function ExpensiveListItem({
  item,
  onSelect
}: ExpensiveListItemProps) {
  return <div onClick={() => onSelect(item.id)}>{/* Expensive render */}</div>;
});
```

### Use useCallback for Callbacks

```tsx
const handleSelect = useCallback(
  (id: string) => {
    setSelectedId(id);
    onSelect?.(id);
  },
  [onSelect]
);
```

## Barrel Exports - Use with Caution

### Avoid Large Barrels

```tsx
// Bad: Large barrel that exports everything
// components/index.ts
export * from './Button';
export * from './Card';
export * from './Modal';
// ... 50+ more

// This hurts performance - bundler must parse all files
import { Button } from '@/components';
```

### Use Direct Imports

```tsx
// Good: Direct imports
import { Button } from '@/components/base/Button/button';
import { Card } from '@/components/base/Card/card';
```

### Small Barrels Are OK

```tsx
// OK: Small, related barrel (3-5 exports)
// components/base/Form/index.ts
export { TextField } from './text-field';
export { SelectField } from './select-field';
export { CheckboxField } from './checkbox-field';
```

## Best Practices Summary

1. **Use `cn()` for class composition** - Always for conditional classes
2. **Extend native props** - `React.ComponentProps<'element'>`
3. **Use forwardRef for inputs** - Enable refs for form libraries
4. **Named exports** - Default only for page entry components
5. **One component per file** - Easy to find and maintain
6. **Extract hooks early** - Don't wait for components to get huge
7. **Direct imports** - Avoid large barrel files
8. **Memoize expensive operations** - `useMemo`, `useCallback`, `memo`
9. **Avoid unnecessary useEffect** - Calculate during render when possible
10. **Type everything** - No `any` types
