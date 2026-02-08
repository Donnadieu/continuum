import { useState } from "react";
import { SidebarLayout } from "@/components/layout";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PersonCard } from "@/components/people/PersonCard";
import { PersonDetailSheet } from "@/components/people/PersonDetailSheet";
import { usePeople } from "@/hooks/use-people";
import { Users, Search, ChevronLeft, ChevronRight } from "lucide-react";

export default function PeoplePage() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selectedPersonId, setSelectedPersonId] = useState<string | null>(null);

  const { data, isLoading } = usePeople({ search, page });

  const people = data?.items ?? [];
  const pagination = data?.pagination;
  const hasMore = pagination?.hasMore ?? false;
  const totalPages = pagination?.totalPages ?? 1;

  function handleSearchChange(value: string) {
    setSearch(value);
    setPage(1);
  }

  return (
    <SidebarLayout>
      <div className="flex flex-col h-full max-w-6xl mx-auto w-full p-4 md:p-8 space-y-6">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Users className="w-6 h-6 text-primary" />
              People & Relationships
            </h1>
            <p className="text-muted-foreground text-sm mt-1">
              People extracted from your connected data sources.
            </p>
          </div>

          <div className="relative w-full md:w-72">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search people..."
              className="pl-9 bg-card"
              value={search}
              onChange={(e) => handleSearchChange(e.target.value)}
            />
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto">
          {isLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {Array.from({ length: 9 }).map((_, i) => (
                <div
                  key={i}
                  className="rounded-xl border border-border p-4 space-y-3"
                >
                  <div className="flex items-start gap-3">
                    <Skeleton className="h-10 w-10 rounded-full" />
                    <div className="space-y-2 flex-1">
                      <Skeleton className="h-4 w-3/4" />
                      <Skeleton className="h-3 w-1/2" />
                    </div>
                  </div>
                  <div className="flex items-center justify-between">
                    <Skeleton className="h-5 w-20" />
                    <Skeleton className="h-3 w-16" />
                  </div>
                  <Skeleton className="h-1 w-full" />
                </div>
              ))}
            </div>
          ) : people.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {people.map((person) => (
                <PersonCard
                  key={person.id}
                  person={person}
                  onClick={() => setSelectedPersonId(person.id)}
                />
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
              <Users className="w-12 h-12 mb-4 opacity-20" />
              <p className="font-medium">No people found.</p>
              <p className="text-sm mt-1">
                {search
                  ? "Try a different search term."
                  : "Connect data sources to start discovering people in your network."}
              </p>
            </div>
          )}
        </div>

        {/* Pagination */}
        {!isLoading && people.length > 0 && totalPages > 1 && (
          <div className="flex items-center justify-between border-t border-border pt-4">
            <p className="text-sm text-muted-foreground">
              Page {page} of {totalPages}
              {pagination?.total != null && (
                <span className="ml-1">({pagination.total} total)</span>
              )}
            </p>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="w-4 h-4 mr-1" />
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={!hasMore}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
                <ChevronRight className="w-4 h-4 ml-1" />
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* Detail Sheet */}
      <PersonDetailSheet
        personId={selectedPersonId}
        open={selectedPersonId !== null}
        onClose={() => setSelectedPersonId(null)}
      />
    </SidebarLayout>
  );
}
