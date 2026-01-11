/**
 * SourceCategorySection component for grouping data sources by category.
 * Displays a category header with title and description, followed by a responsive grid of children.
 */

import { cn } from "@/lib/utils";
import type { CategoryInfo } from "@/config/sources";

export interface SourceCategorySectionProps {
  /** Category metadata (title and description) */
  category: CategoryInfo;
  /** Child elements to render in the grid (typically SourceCard components) */
  children: React.ReactNode;
  /** Additional className for the section container */
  className?: string;
}

/**
 * SourceCategorySection displays a category header and a responsive grid of source cards.
 * Grid layout: 1 column on mobile, 2 columns on tablet (md), 3 columns on desktop (lg).
 */
export function SourceCategorySection({
  category,
  children,
  className,
}: SourceCategorySectionProps) {
  return (
    <section className={cn("space-y-4", className)}>
      {/* Category header */}
      <div className="space-y-1">
        <h2 className="text-lg font-semibold tracking-tight">
          {category.title}
        </h2>
        <p className="text-sm text-muted-foreground">{category.description}</p>
      </div>

      {/* Responsive grid of children */}
      {/* 1 col mobile (<640px), 2 cols tablet (640-1024px), 3 cols desktop (>1024px) */}
      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
        {children}
      </div>
    </section>
  );
}
