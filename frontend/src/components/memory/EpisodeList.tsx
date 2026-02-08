import { useState } from "react";
import { useEpisodes } from "@/hooks/use-memory";
import { EpisodeCard } from "@/components/memory/EpisodeCard";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Inbox, ChevronLeft, ChevronRight } from "lucide-react";

const EPISODE_TYPES = [
  { label: "All", value: undefined },
  { label: "Meeting", value: "meeting" },
  { label: "Conversation", value: "conversation" },
  { label: "Milestone", value: "milestone" },
  { label: "Experience", value: "experience" },
  { label: "Task", value: "task" },
  { label: "Travel", value: "travel" },
] as const;

export function EpisodeList() {
  const [episodeType, setEpisodeType] = useState<string | undefined>(undefined);
  const [page, setPage] = useState(1);

  const { data, isLoading } = useEpisodes({ episodeType, page });

  const episodes = data?.items ?? [];
  const pagination = data?.pagination;

  function handleTypeChange(type: string | undefined) {
    setEpisodeType(type);
    setPage(1);
  }

  return (
    <div className="space-y-4">
      {/* Filter buttons */}
      <div className="flex flex-wrap gap-2">
        {EPISODE_TYPES.map((type) => (
          <Button
            key={type.label}
            variant={episodeType === type.value ? "default" : "outline"}
            size="sm"
            onClick={() => handleTypeChange(type.value)}
            className="text-xs"
          >
            {type.label}
          </Button>
        ))}
      </div>

      {/* Loading state */}
      {isLoading && (
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full rounded-xl" />
          ))}
        </div>
      )}

      {/* Episode list */}
      {!isLoading && episodes.length > 0 && (
        <div className="space-y-3">
          {episodes.map((episode) => (
            <EpisodeCard key={episode.id} episode={episode} />
          ))}
        </div>
      )}

      {/* Empty state */}
      {!isLoading && episodes.length === 0 && (
        <div className="flex flex-col items-center justify-center py-12 text-muted-foreground">
          <Inbox className="h-12 w-12 mb-4 opacity-20" />
          <p className="text-sm">No episodes found.</p>
          {episodeType && (
            <p className="text-xs mt-1">
              Try selecting a different type filter.
            </p>
          )}
        </div>
      )}

      {/* Pagination */}
      {pagination && pagination.totalPages > 1 && (
        <div className="flex items-center justify-between pt-2">
          <p className="text-xs text-muted-foreground">
            Page {pagination.page} of {pagination.totalPages} ({pagination.total} total)
          </p>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={pagination.page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="h-4 w-4" />
              Prev
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!pagination.hasMore}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
