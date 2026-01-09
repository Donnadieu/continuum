# Continuum Frontend Styling Patterns

**Read this file when:** Adding styles, updating UI appearance, working with
colors/theme, creating responsive layouts

## Core Approach: Tailwind CSS + shadcn/ui

Continuum uses **Tailwind CSS** for styling with **shadcn/ui** components.
Use the `cn()` utility for conditional class composition.

### The cn() Utility

Located at `@/lib/utils.ts`, combines `clsx` and `tailwind-merge`:

```typescript
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
```

### Usage Patterns

```tsx
import { cn } from '@/lib/utils';

// Basic usage
<div className="flex items-center gap-4">

// Conditional classes
<button className={cn(
  'px-4 py-2 rounded-md font-medium',
  variant === 'primary' && 'bg-primary text-white',
  variant === 'secondary' && 'bg-secondary text-black',
  disabled && 'opacity-50 cursor-not-allowed'
)}>

// With className prop passthrough
<div className={cn('default-classes', className)}>
```

## shadcn/ui Components

Import from `@/components/ui/`:

```tsx
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardContent, CardFooter } from '@/components/ui/card';
import { Dialog, DialogContent, DialogTrigger } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
```

### Button Variants

```tsx
<Button variant="default">Primary</Button>
<Button variant="secondary">Secondary</Button>
<Button variant="outline">Outline</Button>
<Button variant="ghost">Ghost</Button>
<Button variant="destructive">Destructive</Button>
<Button variant="link">Link</Button>

<Button size="sm">Small</Button>
<Button size="default">Default</Button>
<Button size="lg">Large</Button>
```

### Card Component

```tsx
<Card>
  <CardHeader>
    <CardTitle>Title</CardTitle>
    <CardDescription>Description text</CardDescription>
  </CardHeader>
  <CardContent>
    Main content here
  </CardContent>
  <CardFooter>
    <Button>Action</Button>
  </CardFooter>
</Card>
```

## Component Theming Pattern

Support multiple variants via props:

```tsx
interface CardProps extends React.ComponentProps<'div'> {
  variant?: 'default' | 'elevated' | 'outline';
}

const variantStyles = {
  default: 'bg-card text-card-foreground',
  elevated: 'bg-card shadow-lg',
  outline: 'border-2 border-primary bg-transparent'
};

export function CustomCard({
  variant = 'default',
  className,
  ...props
}: CardProps) {
  return (
    <div
      className={cn(
        'rounded-lg p-4',
        variantStyles[variant],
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

// Full width container with max width
<div className="w-full max-w-4xl mx-auto px-4">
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

// Gap (in flex/grid)
<div className="flex gap-4">
```

### Typography

```tsx
<h1 className="text-3xl font-bold text-foreground">
<p className="text-base text-muted-foreground leading-relaxed">
<span className="text-sm font-medium text-primary">
```

### Borders & Shadows

```tsx
<div className="border border-border rounded-lg">
<div className="rounded-xl shadow-md">
<div className="border-b border-border">
```

### Interactive States

```tsx
<button className="
  bg-primary text-primary-foreground
  hover:bg-primary/90
  focus:outline-none focus:ring-2 focus:ring-ring
  disabled:opacity-50 disabled:cursor-not-allowed
">
```

## Icons with Lucide

Use Lucide React for icons:

```tsx
import { Check, X, ChevronDown, Search, Loader2 } from 'lucide-react';

<Check className="h-4 w-4 text-green-500" />
<X className="h-5 w-5 text-red-500" />
<ChevronDown className="h-4 w-4 text-muted-foreground" />
<Loader2 className="h-4 w-4 animate-spin" />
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

<div className="
  grid grid-cols-1     // Mobile: single column
  md:grid-cols-2       // Tablet: two columns
  lg:grid-cols-3       // Desktop: three columns
">
```

## Dark Mode

Continuum uses CSS variables for theming. Dark mode classes are automatic:

```tsx
// These work automatically based on system preference or toggle
<div className="bg-background text-foreground">
<div className="bg-card text-card-foreground">
<div className="border-border">
```

For explicit dark mode overrides:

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

### ❌ Don't import external UI libraries

```tsx
// Bad - external UI library
import { Button } from '@chakra-ui/react';

// Good - local shadcn/ui
import { Button } from '@/components/ui/button';
```

## File Organization

Keep styles colocated with components:

```
components/
├── ui/
│   ├── button.tsx      # shadcn/ui primitive
│   └── card.tsx        # shadcn/ui primitive
└── chat/
    ├── chat-interface.tsx  # Feature component with Tailwind
    └── message-list.tsx    # Feature component with Tailwind
```

## CSS Variables (Theme)

Located in `src/index.css`:

```css
:root {
  --background: 0 0% 100%;
  --foreground: 240 10% 3.9%;
  --card: 0 0% 100%;
  --card-foreground: 240 10% 3.9%;
  --primary: 240 5.9% 10%;
  --primary-foreground: 0 0% 98%;
  --secondary: 240 4.8% 95.9%;
  --secondary-foreground: 240 5.9% 10%;
  --muted: 240 4.8% 95.9%;
  --muted-foreground: 240 3.8% 46.1%;
  --border: 240 5.9% 90%;
  --ring: 240 5.9% 10%;
}
```

Use with Tailwind:

```tsx
<div className="bg-background text-foreground">
<div className="text-primary">
<div className="text-muted-foreground">
<div className="border-border">
```

## Summary

1. Use Tailwind CSS utility classes for all styling
2. Use `cn()` for conditional class composition
3. Use shadcn/ui components from `@/components/ui/`
4. Use Lucide React for icons
5. Keep styles in component files, not separate CSS
6. Follow responsive mobile-first approach
7. Use CSS variables for theme colors
