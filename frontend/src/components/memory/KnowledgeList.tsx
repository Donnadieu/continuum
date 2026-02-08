import { useState, useMemo } from "react";
import { useKnowledge } from "@/hooks/use-memory";
import { KnowledgeCard } from "@/components/memory/KnowledgeCard";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Search, Inbox } from "lucide-react";

export function KnowledgeList() {
  const [search, setSearch] = useState("");
  const { data, isLoading } = useKnowledge();

  const records = data?.records ?? [];

  const filtered = useMemo(() => {
    if (!search.trim()) return records;
    const lower = search.toLowerCase();
    return records.filter((record) => {
      // Search across all string values in the record
      return Object.values(record).some(
        (value) =>
          typeof value === "string" && value.toLowerCase().includes(lower),
      );
    });
  }, [records, search]);

  return (
    <div className="space-y-4">
      {/* Search input */}
      <div className="relative">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search knowledge..."
          className="pl-9 bg-card"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {/* Loading state */}
      {isLoading && (
        <div className="grid gap-3 sm:grid-cols-2">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full rounded-xl" />
          ))}
        </div>
      )}

      {/* Knowledge grid */}
      {!isLoading && filtered.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          {filtered.map((record, index) => {
            const id =
              typeof record["@id"] === "string"
                ? record["@id"]
                : `knowledge-${index}`;
            return <KnowledgeCard key={id} record={record} />;
          })}
        </div>
      )}

      {/* Empty state */}
      {!isLoading && filtered.length === 0 && (
        <div className="flex flex-col items-center justify-center py-12 text-muted-foreground">
          <Inbox className="h-12 w-12 mb-4 opacity-20" />
          <p className="text-sm">
            {search.trim()
              ? "No knowledge records match your search."
              : "No knowledge records found."}
          </p>
          {search.trim() && (
            <p className="text-xs mt-1">Try a different search term.</p>
          )}
        </div>
      )}
    </div>
  );
}
