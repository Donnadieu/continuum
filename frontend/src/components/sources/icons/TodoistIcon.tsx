/**
 * Todoist logo icon.
 */

import { cn } from "@/lib/utils";
import type { IconProps } from "./types";

export function TodoistIcon({ className }: IconProps) {
  return (
    <svg className={cn("w-6 h-6", className)} viewBox="0 0 24 24" fill="#E44332">
      <path d="M21 0H3C1.35 0 0 1.35 0 3v18c0 1.65 1.35 3 3 3h18c1.65 0 3-1.35 3-3V3c0-1.65-1.35-3-3-3zM10.68 17.04l-4.4-2.55 1.34-.78 3.05 1.77 6.95-4.03 1.34.78-8.28 4.81zM10.68 13.12l-4.4-2.55 1.34-.78 3.05 1.77 6.95-4.03 1.34.78-8.28 4.81zM10.68 9.2l-4.4-2.55L7.62 5.87l3.05 1.77 6.95-4.03 1.34.78-8.28 4.81z" />
    </svg>
  );
}
