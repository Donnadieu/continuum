import { Card, CardContent } from "@/components/ui/card";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { RelationshipBadge } from "@/components/people/RelationshipBadge";
import { cn, formatDate } from "@/lib/utils";
import type { PersonSummary } from "@/types";

interface PersonCardProps {
  person: PersonSummary;
  onClick: () => void;
}

function getInitials(name: string): string {
  return name.charAt(0).toUpperCase();
}

function getConfidenceBarColor(confidence: number): string {
  if (confidence >= 0.8) return "bg-green-500";
  if (confidence >= 0.5) return "bg-yellow-500";
  return "bg-red-500";
}

export function PersonCard({ person, onClick }: PersonCardProps) {
  const lastInteraction = formatDate(person.lastInteraction);

  return (
    <Card
      className="cursor-pointer transition-all duration-200 hover:shadow-md hover:border-primary/30 overflow-hidden group"
      onClick={onClick}
    >
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          <Avatar className="h-10 w-10 shrink-0">
            <AvatarFallback className="bg-primary/10 text-primary font-semibold text-sm">
              {getInitials(person.name)}
            </AvatarFallback>
          </Avatar>

          <div className="flex-1 min-w-0">
            <h3 className="font-semibold text-sm truncate group-hover:text-primary transition-colors">
              {person.name}
            </h3>
            {(person.title || person.company) && (
              <p className="text-xs text-muted-foreground truncate mt-0.5">
                {[person.title, person.company].filter(Boolean).join(" at ")}
              </p>
            )}
          </div>
        </div>

        <div className="flex items-center justify-between mt-3">
          <RelationshipBadge type={person.relationshipType} />
          {lastInteraction && (
            <span className="text-[11px] text-muted-foreground">
              {lastInteraction}
            </span>
          )}
        </div>
      </CardContent>

      {/* Confidence bar */}
      <div className="h-1 w-full bg-secondary">
        <div
          className={cn(
            "h-full transition-all duration-500",
            getConfidenceBarColor(person.confidence)
          )}
          style={{ width: `${Math.round(person.confidence * 100)}%` }}
        />
      </div>
    </Card>
  );
}
