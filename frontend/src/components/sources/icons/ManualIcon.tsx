/**
 * Manual/Notes icon using lucide-react.
 */

import { cn } from "@/lib/utils";
import { FileText } from "lucide-react";
import type { IconProps } from "./types";

export function ManualIcon({ className }: IconProps) {
  return <FileText className={cn("w-6 h-6", className)} />;
}
