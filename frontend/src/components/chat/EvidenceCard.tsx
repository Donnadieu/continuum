import { X, ExternalLink, Calendar, FileText, Shield } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import type { EvidenceItem } from "@/types";
import { format } from "date-fns";

interface EvidenceCardProps {
  evidence: EvidenceItem | null;
  onClose: () => void;
}

export function EvidenceCard({ evidence, onClose }: EvidenceCardProps) {
  if (!evidence) return null;

  const confidencePercent = Math.round(evidence.confidence * 100);

  // Determine confidence color
  const getConfidenceColor = (confidence: number) => {
    if (confidence >= 0.8) return "text-green-500";
    if (confidence >= 0.5) return "text-yellow-500";
    return "text-red-500";
  };

  const getConfidenceLabel = (confidence: number) => {
    if (confidence >= 0.8) return "High";
    if (confidence >= 0.5) return "Medium";
    return "Low";
  };

  return (
    <div className="h-full flex flex-col bg-card border-l border-border shadow-2xl animate-in slide-in-from-right duration-300 w-80 md:w-96 absolute right-0 top-0 bottom-0 z-20">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-border">
        <h3 className="font-semibold text-sm flex items-center gap-2">
          <FileText className="w-4 h-4 text-primary" />
          Source Evidence
        </h3>
        <Button variant="ghost" size="icon" className="h-8 w-8" onClick={onClose} aria-label="Close evidence panel">
          <X className="w-4 h-4" />
        </Button>
      </div>

      <ScrollArea className="flex-1 p-6">
        <div className="space-y-6">
          {/* Claim Section */}
          <div>
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2 block">
              Claim
            </span>
            <div className="p-4 rounded-lg bg-secondary/50 border border-border text-sm">
              "{evidence.claim}"
            </div>
          </div>

          {/* Confidence Indicator */}
          <div>
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2 block">
              Confidence Score
            </span>
            <div className="p-4 rounded-lg bg-background border border-border">
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  <Shield className={`w-4 h-4 ${getConfidenceColor(evidence.confidence)}`} />
                  <span className={`font-medium ${getConfidenceColor(evidence.confidence)}`}>
                    {getConfidenceLabel(evidence.confidence)}
                  </span>
                </div>
                <span className="text-sm font-mono">{confidencePercent}%</span>
              </div>
              <Progress value={confidencePercent} className="h-2" />
            </div>
          </div>

          <div className="h-px bg-border/50" />

          {/* Source Details */}
          <div>
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2 block">
              Source Details
            </span>
            <div className="bg-background border border-border rounded-lg overflow-hidden">
              <div className="px-3 py-2 bg-secondary/30 border-b border-border flex items-center justify-between">
                <Badge variant="outline" className="text-xs uppercase">
                  {evidence.sourceType}
                </Badge>
                {evidence.sourceDate && (
                  <span className="text-[10px] text-muted-foreground flex items-center gap-1">
                    <Calendar className="w-3 h-3" />
                    {format(new Date(evidence.sourceDate), "MMM d, yyyy")}
                  </span>
                )}
              </div>
              <div className="p-3">
                <span className="text-xs text-muted-foreground block mb-1">
                  Extraction Method
                </span>
                <Badge variant="secondary" className="text-xs">
                  {evidence.extractionMethod}
                </Badge>
              </div>
            </div>
          </div>

          {/* Source Snippet */}
          <div>
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2 block">
              Original Excerpt
            </span>
            <div className="p-3 bg-secondary/20 rounded-lg border border-border">
              <p className="text-xs text-muted-foreground leading-relaxed whitespace-pre-wrap font-mono">
                {evidence.sourceSnippet}
              </p>
            </div>
          </div>

          {/* Action Button */}
          <Button variant="outline" size="sm" className="w-full gap-2 text-xs" aria-label="View full source">
            <ExternalLink className="w-3 h-3" />
            View Full Source
          </Button>
        </div>
      </ScrollArea>
    </div>
  );
}
