import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ConfidenceBadge } from "@/components/memory/ConfidenceBadge";

interface KnowledgeCardProps {
  record: Record<string, unknown>;
}

function getRecordType(record: Record<string, unknown>): string {
  const type = record["@type"];
  if (typeof type === "string") {
    // Strip namespace prefix if present (e.g., "continuum:SemanticKnowledge" -> "SemanticKnowledge")
    const parts = type.split(":");
    return parts[parts.length - 1];
  }
  return "Knowledge";
}

function getRecordContent(record: Record<string, unknown>): string {
  // Try common content fields in priority order
  for (const key of ["claim_text", "content", "summary", "description", "name", "title"]) {
    const value = record[key];
    if (typeof value === "string" && value.length > 0) {
      return value;
    }
  }
  return "No content available";
}

function getRecordConfidence(record: Record<string, unknown>): number | null {
  const confidence = record["confidence"];
  if (typeof confidence === "number") {
    return confidence;
  }
  return null;
}

function getRecordDomain(record: Record<string, unknown>): string | null {
  const domain = record["domain"];
  if (typeof domain === "string" && domain.length > 0) {
    return domain;
  }
  return null;
}

export function KnowledgeCard({ record }: KnowledgeCardProps) {
  const type = getRecordType(record);
  const content = getRecordContent(record);
  const confidence = getRecordConfidence(record);
  const domain = getRecordDomain(record);

  return (
    <Card className="hover:shadow-md transition-shadow">
      <CardContent className="p-4 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <Badge variant="secondary" className="text-[10px] font-mono uppercase shrink-0">
            {type}
          </Badge>
          {confidence !== null && (
            <ConfidenceBadge confidence={confidence} size="sm" />
          )}
        </div>
        <p className="text-sm leading-relaxed line-clamp-3">{content}</p>
        {domain && (
          <p className="text-xs text-muted-foreground">
            Domain: {domain}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
