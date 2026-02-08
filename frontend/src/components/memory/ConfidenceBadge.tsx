import { cn } from "@/lib/utils";

interface ConfidenceBadgeProps {
  confidence: number;
  size?: "sm" | "md";
}

function getConfidenceColorClass(confidence: number): string {
  if (confidence >= 0.7) {
    return "bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400";
  }
  if (confidence >= 0.4) {
    return "bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400";
  }
  return "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400";
}

const SIZE_CLASSES = {
  sm: "px-2 py-0.5 text-xs",
  md: "px-2.5 py-1 text-sm",
} as const;

export function ConfidenceBadge({ confidence, size = "sm" }: ConfidenceBadgeProps) {
  const percentage = Math.round(confidence * 100);

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full font-medium",
        getConfidenceColorClass(confidence),
        SIZE_CLASSES[size],
      )}
    >
      {percentage}%
    </span>
  );
}
