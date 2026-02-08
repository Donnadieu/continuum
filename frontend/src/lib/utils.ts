import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"
import { format } from "date-fns"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

/**
 * Format a date string as "MMM d, yyyy" (e.g., "Jan 15, 2025").
 * Returns the original string on parse failure, or null if input is null.
 */
export function formatDate(dateStr: string): string;
export function formatDate(dateStr: string | null): string | null;
export function formatDate(dateStr: string | null): string | null {
  if (!dateStr) return null;
  try {
    return format(new Date(dateStr), "MMM d, yyyy");
  } catch {
    return dateStr;
  }
}
