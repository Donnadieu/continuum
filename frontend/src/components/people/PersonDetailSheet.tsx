import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetDescription,
} from "@/components/ui/sheet";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { PersonInfoForm } from "@/components/people/PersonInfoForm";
import { RelationshipBadge } from "@/components/people/RelationshipBadge";
import { usePerson, useVerifyPerson } from "@/hooks/use-people";
import {
  CheckCircle2,
  Calendar,
  Mail,
  Video,
  MessageSquare,
  FileText,
} from "lucide-react";
import { formatDate } from "@/lib/utils";
import type { EpisodeSummary, PersonVerifyRequest } from "@/types";

interface PersonDetailSheetProps {
  personId: string | null;
  open: boolean;
  onClose: () => void;
}

const EPISODE_ICONS: Record<string, typeof Calendar> = {
  meeting: Video,
  email: Mail,
  calendar: Calendar,
  message: MessageSquare,
};

function EpisodeItem({ episode }: { episode: EpisodeSummary }) {
  const Icon = EPISODE_ICONS[episode.episodeType.toLowerCase()] || FileText;
  const dateStr = formatDate(episode.occurredAt);

  return (
    <div className="flex items-start gap-3 py-3 border-b border-border/50 last:border-0">
      <div className="mt-0.5 rounded-md bg-secondary p-1.5 shrink-0">
        <Icon className="w-3.5 h-3.5 text-muted-foreground" />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm leading-snug">{episode.summary}</p>
        <div className="flex items-center gap-2 mt-1">
          {dateStr && (
            <span className="text-[11px] text-muted-foreground">
              {dateStr}
            </span>
          )}
          <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
            {episode.episodeType}
          </Badge>
          {episode.significance && (
            <Badge
              variant="outline"
              className="text-[10px] px-1.5 py-0 capitalize"
            >
              {episode.significance}
            </Badge>
          )}
        </div>
      </div>
    </div>
  );
}

function LoadingSkeleton() {
  return (
    <div className="space-y-6 pt-4">
      <div className="flex items-center gap-3">
        <Skeleton className="h-12 w-12 rounded-full" />
        <div className="space-y-2">
          <Skeleton className="h-4 w-32" />
          <Skeleton className="h-3 w-24" />
        </div>
      </div>
      <div className="space-y-3">
        <Skeleton className="h-3 w-full" />
        <Skeleton className="h-3 w-3/4" />
        <Skeleton className="h-3 w-1/2" />
      </div>
      <div className="space-y-3">
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-8 w-full" />
      </div>
    </div>
  );
}

export function PersonDetailSheet({
  personId,
  open,
  onClose,
}: PersonDetailSheetProps) {
  const { data: person, isLoading } = usePerson(personId);
  const verifyMutation = useVerifyPerson();

  function handleSave(data: PersonVerifyRequest) {
    if (!personId) return;
    verifyMutation.mutate({ id: personId, data });
  }

  return (
    <Sheet open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <SheetContent className="w-full sm:max-w-lg overflow-y-auto">
        <SheetHeader>
          <SheetTitle>
            {isLoading ? (
              <Skeleton className="h-5 w-40" />
            ) : (
              person?.name ?? "Person Details"
            )}
          </SheetTitle>
          <SheetDescription>
            {isLoading ? (
              <Skeleton className="h-3 w-56" />
            ) : person ? (
              <span className="flex items-center gap-2">
                {[person.title, person.company]
                  .filter(Boolean)
                  .join(" at ") || "No title or company"}
                {person.isVerified && (
                  <CheckCircle2 className="w-3.5 h-3.5 text-green-500 inline" />
                )}
              </span>
            ) : (
              "Loading person details..."
            )}
          </SheetDescription>
        </SheetHeader>

        {isLoading ? (
          <LoadingSkeleton />
        ) : person ? (
          <div className="mt-6">
            {/* Avatar + summary */}
            <div className="flex items-center gap-3 mb-6">
              <Avatar className="h-12 w-12">
                <AvatarFallback className="bg-primary/10 text-primary font-semibold">
                  {person.name.charAt(0).toUpperCase()}
                </AvatarFallback>
              </Avatar>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <h2 className="font-semibold truncate">{person.name}</h2>
                  {person.isVerified && (
                    <CheckCircle2 className="w-4 h-4 text-green-500 shrink-0" />
                  )}
                </div>
                <div className="flex items-center gap-2 mt-1">
                  <RelationshipBadge type={person.relationshipType} />
                  <span className="text-xs text-muted-foreground">
                    {person.episodeCount} episode
                    {person.episodeCount !== 1 ? "s" : ""}
                  </span>
                </div>
              </div>
            </div>

            {/* Tags */}
            {person.tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mb-4">
                {person.tags.map((tag) => (
                  <Badge key={tag} variant="secondary" className="text-xs">
                    {tag}
                  </Badge>
                ))}
              </div>
            )}

            {/* Tabs */}
            <Tabs defaultValue="overview" className="w-full">
              <TabsList className="w-full">
                <TabsTrigger value="overview" className="flex-1">
                  Overview
                </TabsTrigger>
                <TabsTrigger value="episodes" className="flex-1">
                  Episodes
                </TabsTrigger>
                <TabsTrigger value="evidence" className="flex-1">
                  Evidence
                </TabsTrigger>
              </TabsList>

              <TabsContent value="overview" className="mt-4">
                <PersonInfoForm
                  person={person}
                  onSave={handleSave}
                  isSaving={verifyMutation.isPending}
                  isSaveError={verifyMutation.isError}
                />

                {/* Aliases */}
                {person.aliases.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-border/50">
                    <h3 className="text-xs font-medium text-muted-foreground mb-2">
                      Also known as
                    </h3>
                    <div className="flex flex-wrap gap-1.5">
                      {person.aliases.map((alias) => (
                        <Badge
                          key={alias}
                          variant="outline"
                          className="text-xs"
                        >
                          {alias}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}
              </TabsContent>

              <TabsContent value="episodes" className="mt-4">
                {person.recentEpisodes.length > 0 ? (
                  <div>
                    {person.recentEpisodes.map((episode) => (
                      <EpisodeItem key={episode.id} episode={episode} />
                    ))}
                  </div>
                ) : (
                  <div className="text-center py-8 text-muted-foreground">
                    <Calendar className="w-8 h-8 mx-auto mb-2 opacity-30" />
                    <p className="text-sm">No episodes recorded yet.</p>
                  </div>
                )}
              </TabsContent>

              <TabsContent value="evidence" className="mt-4">
                <div className="text-center py-8 text-muted-foreground">
                  <FileText className="w-8 h-8 mx-auto mb-2 opacity-30" />
                  <p className="text-sm">Evidence coming soon.</p>
                  <p className="text-xs mt-1">
                    Source evidence and provenance tracking will appear here.
                  </p>
                </div>
              </TabsContent>
            </Tabs>
          </div>
        ) : (
          <div className="text-center py-12 text-muted-foreground">
            <p className="text-sm">Person not found.</p>
          </div>
        )}
      </SheetContent>
    </Sheet>
  );
}
