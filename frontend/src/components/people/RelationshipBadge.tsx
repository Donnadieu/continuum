import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const RELATIONSHIP_STYLES: Record<string, string> = {
  family:
    "bg-rose-100 text-rose-700 border-rose-200 dark:bg-rose-900 dark:text-rose-300 dark:border-rose-700",
  friend:
    "bg-blue-100 text-blue-700 border-blue-200 dark:bg-blue-900 dark:text-blue-300 dark:border-blue-700",
  colleague:
    "bg-green-100 text-green-700 border-green-200 dark:bg-green-900 dark:text-green-300 dark:border-green-700",
  professional:
    "bg-purple-100 text-purple-700 border-purple-200 dark:bg-purple-900 dark:text-purple-300 dark:border-purple-700",
  acquaintance:
    "bg-gray-100 text-gray-700 border-gray-200 dark:bg-gray-800 dark:text-gray-300 dark:border-gray-700",
};

interface RelationshipBadgeProps {
  type: string | null;
  className?: string;
}

export function RelationshipBadge({ type, className }: RelationshipBadgeProps) {
  const label = type || "Unknown";
  const style = type ? RELATIONSHIP_STYLES[type.toLowerCase()] : undefined;

  return (
    <Badge variant="outline" className={cn(style, "capitalize", className)}>
      {label}
    </Badge>
  );
}
