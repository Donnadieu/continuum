# Andela Frontend Styling Patterns

**Read this file when:** Adding styles, updating UI appearance, working with
colors/theme, creating responsive layouts

## Core Approach: Tailwind CSS

Andela uses **Tailwind CSS** for all styling. Use the `cn()` utility for
conditional class composition.

### The cn() Utility

Located at `src/utils/cn.ts`, combines `clsx` and `tailwind-merge`:

```typescript
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export default function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
```

### Usage Patterns

```tsx
import cn from '@/utils/cn';

// Basic usage
<div className="flex items-center gap-4">

// Conditional classes
<button className={cn(
  'rounded-4xl font-sans text-sm font-semibold whitespace-nowrap',
  variant === 'primary' && 'bg-primary text-white',
  variant === 'secondary' && 'bg-secondary-lighter text-black',
  disabled && 'opacity-50 cursor-not-allowed'
)}>

// With className prop passthrough
<div className={cn('default-classes', className)}>
```

## Component Theming Pattern

Support multiple themes via props:

```tsx
interface ButtonProps extends React.ComponentProps<'button'> {
  variant?: 'primary' | 'secondary' | 'outline';
  size?: 'sm' | 'md' | 'lg';
  theme?: 'light' | 'dark' | 'danger';
}

const variantStyles = {
  primary: 'bg-primary text-white hover:bg-primary-dark',
  secondary: 'bg-secondary text-black hover:bg-secondary-dark',
  outline: 'border border-current bg-transparent'
};

const sizeStyles = {
  sm: 'px-3 py-1 text-sm',
  md: 'px-4 py-2 text-base',
  lg: 'px-6 py-3 text-lg'
};

export function Button({
  variant = 'primary',
  size = 'md',
  theme = 'light',
  className,
  ...props
}: ButtonProps) {
  return (
    <button
      className={cn(
        'rounded-4xl font-sans font-semibold',
        variantStyles[variant],
        sizeStyles[size],
        className
      )}
      {...props}
    />
  );
}
```

## Common Tailwind Patterns

### Layout

```tsx
// Flex container
<div className="flex items-center justify-between gap-4">

// Grid layout
<div className="grid grid-cols-3 gap-6">

// Centered content
<div className="flex items-center justify-center min-h-screen">
```

### Spacing

```tsx
// Padding
<div className="p-4">           // all sides
<div className="px-4 py-2">     // horizontal, vertical
<div className="pt-4 pb-2">     // top, bottom

// Margin
<div className="m-4">           // all sides
<div className="mx-auto">       // center horizontally
<div className="mt-8 mb-4">     // top, bottom
```

### Typography

```tsx
<h1 className="text-3xl font-bold text-gray-900">
<p className="text-base text-gray-600 leading-relaxed">
<span className="text-sm font-medium text-primary">
```

### Borders & Shadows

```tsx
<div className="border border-gray-200 rounded-lg">
<div className="rounded-4xl shadow-md">
<div className="border-b border-gray-100">
```

### Interactive States

```tsx
<button className="
  bg-primary text-white
  hover:bg-primary-dark
  focus:outline-none focus:ring-2 focus:ring-primary
  disabled:opacity-50 disabled:cursor-not-allowed
">
```

## Radix UI Primitives

Use Radix for accessible UI primitives, style with Tailwind:

```tsx
import * as Checkbox from '@radix-ui/react-checkbox';
import { Check } from 'lucide-react';

export function CustomCheckbox({ checked, onCheckedChange }) {
  return (
    <Checkbox.Root
      checked={checked}
      onCheckedChange={onCheckedChange}
      className={cn(
        'h-5 w-5 rounded border',
        'data-[state=checked]:bg-primary data-[state=checked]:border-primary',
        'data-[state=unchecked]:border-gray-300'
      )}
    >
      <Checkbox.Indicator className="flex items-center justify-center">
        <Check className="h-4 w-4 text-white" />
      </Checkbox.Indicator>
    </Checkbox.Root>
  );
}
```

## Icons with Lucide

Use Lucide React for icons:

```tsx
import { Check, X, ChevronDown, Search } from 'lucide-react';

<Check className="h-4 w-4 text-green-500" />
<X className="h-5 w-5 text-red-500" />
<ChevronDown className="h-4 w-4 text-gray-400" />
```

## Responsive Design

Use Tailwind breakpoint prefixes:

```tsx
<div className="
  flex flex-col        // Mobile: stack
  md:flex-row          // Tablet+: side by side
  lg:gap-8             // Desktop: larger gap
">

<div className="
  text-sm              // Mobile
  md:text-base         // Tablet
  lg:text-lg           // Desktop
">
```

## Dark Mode (if applicable)

Use `dark:` prefix for dark mode variants:

```tsx
<div className="
  bg-white text-gray-900
  dark:bg-gray-900 dark:text-white
">
```

## Anti-Patterns to Avoid

### ❌ Don't use inline styles

```tsx
// Bad
<div style={{ marginTop: 16, padding: 8 }}>

// Good
<div className="mt-4 p-2">
```

### ❌ Don't create CSS files

```tsx
// Bad - separate CSS file
// styles.css
.my-component { margin-top: 1rem; }

// Good - Tailwind in component
<div className="mt-4">
```

### ❌ Don't use arbitrary values when utilities exist

```tsx
// Bad
<div className="mt-[16px]">

// Good
<div className="mt-4">
```

### ❌ Don't forget cn() for conditionals

```tsx
// Bad - template literals
<div className={`base-class ${isActive ? 'active' : ''}`}>

// Good - cn() utility
<div className={cn('base-class', isActive && 'active')}>
```

## File Organization

Keep styles colocated with components:

```
components/base/Button/
├── button.tsx          // Component with Tailwind classes
├── Button.test.tsx     // Tests
└── Button.stories.tsx  // Storybook stories
```

## Summary

1. Use Tailwind CSS utility classes for all styling
2. Use `cn()` for conditional class composition
3. Use Radix UI for accessible primitives
4. Use Lucide React for icons
5. Keep styles in component files, not separate CSS
6. Follow responsive mobile-first approach
