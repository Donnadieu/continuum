/**
 * Asana logo icon.
 */

import { cn } from "@/lib/utils";
import type { IconProps } from "./types";

export function AsanaIcon({ className }: IconProps) {
  return (
    <svg className={cn("w-6 h-6", className)} viewBox="0 0 24 24" fill="#F06A6A">
      <path d="M18.79 12.31a5.21 5.21 0 1 1-.01 10.43 5.21 5.21 0 0 1 .01-10.43m-13.58 0a5.21 5.21 0 1 1 0 10.42 5.21 5.21 0 0 1 0-10.42M12 1.26a5.21 5.21 0 1 1 0 10.42 5.21 5.21 0 0 1 0-10.42" />
    </svg>
  );
}
