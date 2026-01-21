/**
 * Dropbox logo icon.
 */

import { cn } from "@/lib/utils";
import type { IconProps } from "./types";

export function DropboxIcon({ className }: IconProps) {
  return (
    <svg className={cn("w-6 h-6", className)} viewBox="0 0 24 24" fill="#0061FF">
      <path d="M6 2L0 6l6 4-6 4 6 4 6-4-6-4 6-4zm12 0l-6 4 6 4-6 4 6 4 6-4-6-4 6-4zm-6 13l-6-4-6 4 6 4zm0 0l6-4 6 4-6 4z" />
    </svg>
  );
}
