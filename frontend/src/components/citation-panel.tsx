import { X, ExternalLink, Calendar, Tag, FileText } from "lucide-react";
import { Button } from "./ui/button";
import { ScrollArea } from "./ui/scroll-area";
import type { FactWithSource } from "@/types";
import { format } from "date-fns";

interface CitationPanelProps {
  citation: FactWithSource | null;
  onClose: () => void;
}

export function CitationPanel({ citation, onClose }: CitationPanelProps) {
  if (!citation) return null;

  return (
    <div className="h-full flex flex-col bg-card border-l border-border shadow-2xl animate-in slide-in-from-right duration-300 w-80 md:w-96 absolute right-0 top-0 bottom-0 z-20">
      <div className="flex items-center justify-between p-4 border-b border-border">
        <h3 className="font-semibold text-sm flex items-center gap-2">
          <FileText className="w-4 h-4 text-primary" />
          Source Provenance
        </h3>
        <Button variant="ghost" size="icon" className="h-8 w-8" onClick={onClose} aria-label="Close citation panel">
          <X className="w-4 h-4" />
        </Button>
      </div>

      <ScrollArea className="flex-1 p-6">
        <div className="space-y-6">
          {/* Fact Details */}
          <div>
            <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2 block">Extracted Fact</span>
            <div className="p-4 rounded-lg bg-secondary/50 border border-border text-sm">
              "{citation.content}"
            </div>
            <div className="flex items-center gap-2 mt-2">
              <div className="flex items-center gap-1 text-xs text-muted-foreground bg-secondary px-2 py-0.5 rounded">
                <Tag className="w-3 h-3" />
                {citation.category}
              </div>
              <div className="text-xs text-muted-foreground">
                Confidence: {Math.round((citation.confidence || 0) * 100)}%
              </div>
            </div>
          </div>

          <div className="h-px bg-border/50" />

          {/* Source Context */}
          {citation.source ? (
            <div>
              <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2 block">Original Source</span>
              <div className="bg-background border border-border rounded-lg overflow-hidden">
                <div className="px-3 py-2 bg-secondary/30 border-b border-border flex items-center justify-between">
                  <span className="text-xs font-medium uppercase text-primary">{citation.source.type}</span>
                  {citation.source.createdAt && (
                    <span className="text-[10px] text-muted-foreground flex items-center gap-1">
                      <Calendar className="w-3 h-3" />
                      {format(new Date(citation.source.createdAt), "MMM d, yyyy")}
                    </span>
                  )}
                </div>
                <div className="p-3 text-xs text-muted-foreground leading-relaxed whitespace-pre-wrap font-mono">
                  {citation.source.content}
                </div>
              </div>

              {citation.source.externalId && (
                <Button variant="outline" size="sm" className="w-full mt-4 gap-2 text-xs" aria-label={`Open in ${citation.source.type}`}>
                  <ExternalLink className="w-3 h-3" />
                  Open in {citation.source.type}
                </Button>
              )}
            </div>
          ) : (
             <div className="text-sm text-muted-foreground italic text-center p-4 border border-dashed rounded-lg">
               Source data unavailable or deleted.
             </div>
          )}
        </div>
      </ScrollArea>
    </div>
  );
}
