import { cn, formatDate } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Video,
  MessageSquare,
  Flag,
  Star,
  CheckSquare,
  Plane,
  Calendar,
  Users,
} from "lucide-react";
import type { EpisodeSummary } from "@/types";
import type { LucideIcon } from "lucide-react";

interface EpisodeCardProps {
  episode: EpisodeSummary;
}

const episodeTypeIcons: Record<string, LucideIcon> = {
  meeting: Video,
  conversation: MessageSquare,
  milestone: Flag,
  experience: Star,
  task: CheckSquare,
  travel: Plane,
};

function getEpisodeIcon(episodeType: string): LucideIcon {
  return episodeTypeIcons[episodeType.toLowerCase()] ?? Calendar;
}

function formatEpisodeDate(dateStr: string | null): string {
  return formatDate(dateStr) ?? "Unknown date";
}

type BadgeVariant = "default" | "secondary" | "destructive" | "outline";

const SIGNIFICANCE_CONFIG: Record<
  string,
  { className: string; variant: BadgeVariant }
> = {
  major: { variant: "destructive", className: "" },
  moderate: {
    variant: "outline",
    className: "border-amber-500 text-amber-600 dark:text-amber-400",
  },
  minor: { variant: "secondary", className: "" },
};

const DEFAULT_SIGNIFICANCE = { variant: "secondary" as BadgeVariant, className: "" };

export function EpisodeCard({ episode }: EpisodeCardProps) {
  const Icon = getEpisodeIcon(episode.episodeType);
  const sigConfig =
    SIGNIFICANCE_CONFIG[episode.significance.toLowerCase()] ?? DEFAULT_SIGNIFICANCE;

  return (
    <Card className="hover:shadow-md transition-shadow">
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 rounded-lg bg-muted p-2 shrink-0">
            <Icon className="h-4 w-4 text-muted-foreground" />
          </div>
          <div className="flex-1 min-w-0 space-y-1.5">
            <p className="text-sm font-medium leading-snug line-clamp-2">
              {episode.summary}
            </p>
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <span>{formatEpisodeDate(episode.occurredAt)}</span>
              <Badge
                variant={sigConfig.variant}
                className={cn("text-[10px] px-1.5 py-0", sigConfig.className)}
              >
                {episode.significance}
              </Badge>
              {episode.participantCount > 0 && (
                <span className="inline-flex items-center gap-1">
                  <Users className="h-3 w-3" />
                  {episode.participantCount}
                </span>
              )}
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
