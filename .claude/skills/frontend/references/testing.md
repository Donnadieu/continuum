# Continuum Frontend Testing Patterns

**Read this file when:** Writing or updating tests, mocking APIs, testing user
interactions, working with Storybook

## Test Framework and Structure

- **Framework**: Vitest + React Testing Library
- **Stories**: Storybook for component documentation
- **Location**: Tests colocated with components
- **Focus**: User interactions and behavior, not implementation

## File Structure

### Colocated Tests

```
components/base/Button/
├── button.tsx           # Component
├── Button.test.tsx      # Vitest tests
└── Button.stories.tsx   # Storybook stories
```

### Test File Naming

```
ComponentName.test.tsx    # Unit/integration tests
ComponentName.stories.tsx # Storybook stories
```

## Basic Component Test

```tsx
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi } from 'vitest';
import { Button } from './button';

describe('Button', () => {
  it('renders children', () => {
    render(<Button>Click me</Button>);
    expect(
      screen.getByRole('button', { name: /click me/i })
    ).toBeInTheDocument();
  });

  it('calls onClick when clicked', async () => {
    const user = userEvent.setup();
    const handleClick = vi.fn();

    render(<Button onClick={handleClick}>Click me</Button>);

    await user.click(screen.getByRole('button'));

    expect(handleClick).toHaveBeenCalledTimes(1);
  });

  it('is disabled when disabled prop is true', () => {
    render(<Button disabled>Click me</Button>);

    expect(screen.getByRole('button')).toBeDisabled();
  });

  it('applies variant styles', () => {
    render(<Button variant="primary">Primary</Button>);

    expect(screen.getByRole('button')).toHaveClass('bg-primary');
  });
});
```

## Testing with User Interactions

### Using userEvent

Always use `userEvent` over `fireEvent` for realistic interactions:

```tsx
import userEvent from '@testing-library/user-event';

describe('LoginForm', () => {
  it('submits form with entered values', async () => {
    const user = userEvent.setup();
    const handleSubmit = vi.fn();

    render(<LoginForm onSubmit={handleSubmit} />);

    // Type in fields
    await user.type(screen.getByLabelText(/email/i), 'test@example.com');
    await user.type(screen.getByLabelText(/password/i), 'password123');

    // Submit form
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    expect(handleSubmit).toHaveBeenCalledWith({
      email: 'test@example.com',
      password: 'password123'
    });
  });

  it('shows validation error for invalid email', async () => {
    const user = userEvent.setup();

    render(<LoginForm onSubmit={vi.fn()} />);

    await user.type(screen.getByLabelText(/email/i), 'invalid-email');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    expect(screen.getByText(/valid email/i)).toBeInTheDocument();
  });
});
```

### Testing Async Interactions

```tsx
import { render, screen, waitFor } from '@testing-library/react';

describe('SearchBox', () => {
  it('debounces search input', async () => {
    const user = userEvent.setup();
    const onSearch = vi.fn();

    render(<SearchBox onSearch={onSearch} debounceMs={300} />);

    await user.type(screen.getByRole('searchbox'), 'test query');

    // Should not call immediately
    expect(onSearch).not.toHaveBeenCalled();

    // Wait for debounce
    await waitFor(
      () => {
        expect(onSearch).toHaveBeenCalledWith('test query');
      },
      { timeout: 400 }
    );
  });
});
```

## Mocking the API

### Mocking the Api Module

```tsx
import { vi } from 'vitest';
import { Api } from '@/lib/api';

// Mock the Api module
vi.mock('@/lib/api', () => ({
  Api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn()
  }
}));

describe('UserProfile', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('displays user data after loading', async () => {
    // Mock successful response
    vi.mocked(Api.get).mockResolvedValue({
      success: true,
      data: {
        id: '123',
        firstName: 'John',
        lastName: 'Doe',
        email: 'john@example.com'
      }
    });

    render(<UserProfile userId="123" />);

    // Check loading state
    expect(screen.getByText(/loading/i)).toBeInTheDocument();

    // Wait for data
    await waitFor(() => {
      expect(screen.getByText('John Doe')).toBeInTheDocument();
    });

    expect(screen.getByText('john@example.com')).toBeInTheDocument();
    expect(Api.get).toHaveBeenCalledWith('/api/users/123');
  });

  it('handles API errors', async () => {
    // Mock error response
    vi.mocked(Api.get).mockResolvedValue({
      success: false,
      error: 'User not found'
    });

    render(<UserProfile userId="123" />);

    await waitFor(() => {
      expect(screen.getByText(/user not found/i)).toBeInTheDocument();
    });
  });
});
```

### Testing Form Submissions

```tsx
describe('CreateUserForm', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('submits form and shows success', async () => {
    const user = userEvent.setup();

    vi.mocked(Api.post).mockResolvedValue({
      success: true,
      data: {
        id: '1',
        firstName: 'John',
        lastName: 'Doe',
        email: 'john@example.com'
      }
    });

    render(<CreateUserForm onSuccess={vi.fn()} />);

    await user.type(screen.getByLabelText(/first name/i), 'John');
    await user.type(screen.getByLabelText(/last name/i), 'Doe');
    await user.type(screen.getByLabelText(/email/i), 'john@example.com');

    await user.click(screen.getByRole('button', { name: /create/i }));

    await waitFor(() => {
      expect(Api.post).toHaveBeenCalledWith('/api/users', {
        firstName: 'John',
        lastName: 'Doe',
        email: 'john@example.com'
      });
    });
  });

  it('displays error on failure', async () => {
    const user = userEvent.setup();

    vi.mocked(Api.post).mockResolvedValue({
      success: false,
      error: 'Email already exists'
    });

    render(<CreateUserForm onSuccess={vi.fn()} />);

    await user.type(screen.getByLabelText(/email/i), 'existing@example.com');
    await user.click(screen.getByRole('button', { name: /create/i }));

    await waitFor(() => {
      expect(screen.getByText(/email already exists/i)).toBeInTheDocument();
    });
  });
});
```

## Testing Custom Hooks

```tsx
import { renderHook, act } from '@testing-library/react';
import { useToggle } from '@/hooks/use-toggle';

describe('useToggle', () => {
  it('starts with initial value', () => {
    const { result } = renderHook(() => useToggle(false));

    expect(result.current.value).toBe(false);
  });

  it('toggles value', () => {
    const { result } = renderHook(() => useToggle(false));

    act(() => {
      result.current.toggle();
    });

    expect(result.current.value).toBe(true);

    act(() => {
      result.current.toggle();
    });

    expect(result.current.value).toBe(false);
  });

  it('sets true/false explicitly', () => {
    const { result } = renderHook(() => useToggle(false));

    act(() => {
      result.current.setTrue();
    });

    expect(result.current.value).toBe(true);

    act(() => {
      result.current.setFalse();
    });

    expect(result.current.value).toBe(false);
  });
});
```

## Accessible Queries

Use accessibility-first queries. Priority (highest to lowest):

1. `getByRole` - Best for interactive elements
2. `getByLabelText` - Best for form fields
3. `getByPlaceholderText` - When label is not available
4. `getByText` - For non-interactive text
5. `getByDisplayValue` - For filled form fields
6. `getByAltText` - For images
7. `getByTitle` - For elements with title attribute
8. `getByTestId` - **Last resort only**

### Good Query Examples

```tsx
// Buttons
screen.getByRole('button', { name: /submit/i });
screen.getByRole('button', { name: /cancel/i });

// Links
screen.getByRole('link', { name: /home/i });

// Form fields
screen.getByLabelText(/email address/i);
screen.getByLabelText(/password/i);

// Headings
screen.getByRole('heading', { name: /welcome/i, level: 1 });

// Lists
screen.getByRole('list');
screen.getAllByRole('listitem');

// Checkboxes/Radio
screen.getByRole('checkbox', { name: /agree to terms/i });
screen.getByRole('radio', { name: /option 1/i });
```

### When to Use data-testid

Only use `data-testid` when no accessible handle exists:

```tsx
// Only when truly necessary
<div data-testid="loading-spinner" className="animate-spin" />;

// In test
screen.getByTestId('loading-spinner');
```

## Testing Patterns

### Test User Behavior, Not Implementation

```tsx
// Good: Testing behavior
it('shows error message when form is invalid', async () => {
  render(<ContactForm />);

  await userEvent.click(screen.getByRole('button', { name: /submit/i }));

  expect(screen.getByText(/email is required/i)).toBeInTheDocument();
});

// Bad: Testing implementation
it('sets state.error to true', () => {
  // Don't test internal state
});
```

### Test Edge Cases

```tsx
describe('DataTable', () => {
  it('shows empty state when no data', () => {
    render(<DataTable data={[]} />);

    expect(screen.getByText(/no data available/i)).toBeInTheDocument();
  });

  it('handles null values gracefully', () => {
    const data = [{ id: 1, name: null }];
    render(<DataTable data={data} />);

    expect(screen.getByText('—')).toBeInTheDocument();
  });

  it('shows loading state', () => {
    render(<DataTable isLoading />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });
});
```

## Storybook Stories

### Basic Story

```tsx
import type { Meta, StoryObj } from '@storybook/react';
import { Button } from './button';

const meta: Meta<typeof Button> = {
  title: 'Components/Base/Button',
  component: Button,
  tags: ['autodocs'],
  argTypes: {
    variant: {
      control: 'select',
      options: ['primary', 'secondary', 'outline']
    },
    size: {
      control: 'select',
      options: ['sm', 'md', 'lg']
    }
  }
};

export default meta;
type Story = StoryObj<typeof Button>;

export const Primary: Story = {
  args: {
    variant: 'primary',
    children: 'Primary Button'
  }
};

export const Secondary: Story = {
  args: {
    variant: 'secondary',
    children: 'Secondary Button'
  }
};

export const Outline: Story = {
  args: {
    variant: 'outline',
    children: 'Outline Button'
  }
};

export const Small: Story = {
  args: {
    size: 'sm',
    children: 'Small Button'
  }
};

export const Large: Story = {
  args: {
    size: 'lg',
    children: 'Large Button'
  }
};

export const Disabled: Story = {
  args: {
    disabled: true,
    children: 'Disabled Button'
  }
};
```

### Story with Interactions

```tsx
import { within, userEvent } from '@storybook/testing-library';
import { expect } from '@storybook/jest';

export const WithInteraction: Story = {
  args: {
    children: 'Click me'
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const button = canvas.getByRole('button');

    await userEvent.click(button);

    await expect(button).toHaveFocus();
  }
};
```

### Story with Mock Data

```tsx
import type { Meta, StoryObj } from '@storybook/react';
import { UserCard } from './user-card';

const mockUser = {
  id: '1',
  firstName: 'John',
  lastName: 'Doe',
  email: 'john@example.com',
  avatar: 'https://example.com/avatar.jpg'
};

const meta: Meta<typeof UserCard> = {
  title: 'Components/Blocks/UserCard',
  component: UserCard
};

export default meta;
type Story = StoryObj<typeof UserCard>;

export const Default: Story = {
  args: {
    user: mockUser
  }
};

export const Loading: Story = {
  args: {
    user: null,
    loading: true
  }
};

export const Error: Story = {
  args: {
    user: null,
    error: 'Failed to load user'
  }
};
```

## Running Tests

### Command Line

```bash
# Run all tests
pnpm test

# Run tests in watch mode
pnpm test:watch

# Run tests with coverage
pnpm test:coverage

# Run specific test file
pnpm test src/components/base/Button/Button.test.tsx

# Run tests matching pattern
pnpm test -t "Button"
```

### Storybook

```bash
# Start Storybook
pnpm storybook

# Build Storybook
pnpm build-storybook
```

## Test Utilities

### Custom Render with Providers

```tsx
// test/utils.tsx
import { render, RenderOptions } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';

interface WrapperProps {
  children: React.ReactNode;
}

function AllProviders({ children }: WrapperProps) {
  return <BrowserRouter>{children}</BrowserRouter>;
}

function customRender(ui: React.ReactElement, options?: RenderOptions) {
  return render(ui, { wrapper: AllProviders, ...options });
}

export * from '@testing-library/react';
export { customRender as render };
```

### Test Helper Functions

```tsx
// test/helpers.ts
export function createMockUser(overrides = {}) {
  return {
    id: '1',
    firstName: 'John',
    lastName: 'Doe',
    email: 'john@example.com',
    ...overrides
  };
}

export function mockSuccessResponse<T>(data: T) {
  return { success: true as const, data };
}

export function mockErrorResponse(error: string) {
  return { success: false as const, error };
}
```

## Best Practices Summary

1. **Test behavior, not implementation** - Test what users see and do
2. **Use userEvent over fireEvent** - More realistic interactions
3. **Prefer accessible queries** - `getByRole`, `getByLabelText`
4. **Use data-testid as last resort** - Only when no accessible handle exists
5. **Mock API at module level** - Use `vi.mock('@/lib/api')`
6. **Clear mocks between tests** - Use `vi.clearAllMocks()` in `beforeEach`
7. **Test loading and error states** - Cover all UI states
8. **Keep tests focused** - One concept per test
9. **Use Storybook for documentation** - Visual component catalog
10. **Extract test helpers** - Reduce boilerplate
