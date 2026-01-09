# Continuum TypeScript Conventions

**Read this file when:** Defining types, adding interfaces, working with complex
types, organizing type definitions

## Strict TypeScript Requirements for Continuum

- Use strict TypeScript typing for all components and functions
- Define proper interfaces for props and data structures
- **Never use `any` type**
- Export types alongside components when reusable

## Props Typing

### Interface for Props

Always use `interface` for component props with `Props` suffix.

```tsx
// ✅ Good: Interface with Props suffix
interface TaskHeaderProps {
  title: string;
  subtitle?: string;
  onClose?: () => void;
  children?: React.ReactNode; // Only when needed
}

const TaskHeader = ({
  title,
  subtitle,
  onClose,
  children
}: TaskHeaderProps) => {
  return (
    <div className="flex flex-col gap-2">
      <h2 className="text-lg font-semibold">{title}</h2>
      {subtitle && <p className="text-sm text-muted-foreground">{subtitle}</p>}
      {children}
    </div>
  );
};
```

### Arrow Functions Without React.FC

```tsx
// ✅ Good: Arrow function without React.FC
const TaskHeader = ({ title }: TaskHeaderProps) => {
  return <div>{title}</div>;
};

// ❌ Avoid: React.FC adds implicit children
const TaskHeader: React.FC<TaskHeaderProps> = ({ title }) => {
  return <div>{title}</div>;
};
```

### Explicit Children

Only include `children` when actually used.

```tsx
// ✅ Good: Explicit children when needed
interface ContainerProps {
  title: string;
  children: React.ReactNode;
}

// ✅ Good: No children when not needed
interface HeaderProps {
  title: string;
  subtitle?: string;
}
```

## Type vs Interface

### Use Interface for Props

```tsx
// ✅ Always interface for props
interface ButtonProps {
  label: string;
  onClick: () => void;
  variant?: 'primary' | 'secondary';
}
```

### Use Type for Everything Else

```tsx
// ✅ Type for unions
type Status = 'pending' | 'active' | 'completed' | 'archived';

// ✅ Type for unions with string literals and arbitrary strings
// Using string & {} allows specific values with autocomplete while accepting any string
type Color = 'primary' | 'secondary' | 'error' | (string & {});

// Example usage:
const primaryColor: Color = 'primary'; // ✅ Autocomplete works
const customColor: Color = '#FF5733'; // ✅ Any string accepted
const dynamicColor: Color = getUserPreferredColor(); // ✅ Works with dynamic strings

// ✅ Type for utility types
type Nullable<T> = T | null;

// ✅ Type for mapped types
type FormErrors<T> = {
  [K in keyof T]?: string;
};

// ✅ Type for intersections
type UserWithRole = User & { role: Role };

// ✅ Type for complex shapes (non-props)
type ApiResponse<T> = {
  data: T;
  status: number;
  message?: string;
};
```

## Type Scoping

### Local Types (Same File)

Keep types in the same file when only used there.

```tsx
// File: components/pages/UserPage/UserPage.tsx

// Local type - only used in this file
type FilterState = {
  search: string;
  status: Status;
  sortBy: 'name' | 'date';
};

interface UserPageProps {
  userId: string;
}

const UserPage = ({ userId }: UserPageProps) => {
  const [filters, setFilters] = useState<FilterState>({
    search: '',
    status: 'active',
    sortBy: 'name'
  });

  // Component logic
};
```

### Global Types (src/types)

Move to global types when used across multiple files.

```tsx
// File: src/types/user.ts
export type User = {
  id: string;
  name: string;
  email: string;
  avatar?: string;
};

export type UserRole = 'admin' | 'member' | 'viewer';

export type UserWithRole = User & {
  role: UserRole;
  permissions: string[];
};
```

## Common Patterns

### Event Handlers

```tsx
interface FormProps {
  onSubmit: (data: FormData) => void;
  onChange?: (field: string, value: unknown) => void;
  onCancel?: () => void;
}

// With event parameter
interface InputProps {
  onChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
  onBlur?: (event: React.FocusEvent<HTMLInputElement>) => void;
}
```

### Generic Components

```tsx
interface DataTableProps<T> {
  data: T[];
  columns: Column<T>[];
  onRowClick?: (row: T) => void;
  keyExtractor: (item: T) => string;
}

const DataTable = <T extends Record<string, unknown>>({
  data,
  columns,
  onRowClick,
  keyExtractor
}: DataTableProps<T>) => {
  return (
    <Table>
      {data.map((row) => (
        <TableRow key={keyExtractor(row)} onClick={() => onRowClick?.(row)}>
          {/* Render columns */}
        </TableRow>
      ))}
    </Table>
  );
};
```

### API Response Types

```tsx
// File: app/javascript/types/api.ts
export type ApiError = {
  message: string;
  code?: string;
  details?: Record<string, unknown>;
};

export type PaginatedResponse<T> = {
  data: T[];
  pagination: {
    total: number;
    page: number;
    perPage: number;
    totalPages: number;
  };
};

// Usage
type UserListResponse = PaginatedResponse<User>;
```

### Form Types

```tsx
// Form data shape
type LoginFormData = {
  email: string;
  password: string;
  rememberMe: boolean;
};

// Form validation errors
type FormErrors<T> = Partial<Record<keyof T, string>>;

// Usage
const [errors, setErrors] = useState<FormErrors<LoginFormData>>({});
```

## Utility Types

### Common React Types

```tsx
// Extending native HTML element props (preferred pattern)
interface ButtonProps extends React.ComponentProps<'button'> {
  variant?: 'primary' | 'secondary';
}

interface InputProps extends React.ComponentProps<'input'> {
  error?: string;
}

interface CardProps extends React.ComponentProps<'div'> {
  elevation?: 'none' | 'sm' | 'md';
}

// Ref types
import type { Ref } from 'react';

interface InputWithRefProps {
  ref?: Ref<HTMLInputElement>;
}
```

### Custom Utility Types

```tsx
// Make all properties optional except specified
type RequireOnly<T, K extends keyof T> = Partial<T> & Pick<T, K>;

// Deep partial
type DeepPartial<T> = {
  [P in keyof T]?: T[P] extends object ? DeepPartial<T[P]> : T[P];
};

// Nullable fields
type Nullable<T> = { [K in keyof T]: T[K] | null };
```

## Best Practices

1. **Avoid `any`** - Use `unknown` if type is truly unknown
2. **Export types** - Export when they might be reused
3. **Descriptive names** - `UserProfileData` not `Data`
4. **Consistent naming** - Props suffix for interfaces, descriptive names for
   types
5. **Type imports** - Use `import type` when importing only types
6. **Strict null checks** - Handle `null` and `undefined` explicitly
7. **Discriminated unions** - Use for complex state modeling

```tsx
// Good discriminated union
type LoadingState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'error'; error: Error };
```
