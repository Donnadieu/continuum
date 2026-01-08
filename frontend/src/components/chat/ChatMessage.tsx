import { cn } from "@/lib/utils";
import type { EvidenceItem } from "@/types";
import { motion } from "framer-motion";
import { Sparkles } from "lucide-react";

export interface ChatMessageProps {
  role: "user" | "assistant";
  content: string;
  evidence?: EvidenceItem[];
  onEvidenceClick?: (evidence: EvidenceItem) => void;
  isStreaming?: boolean;
}

export function ChatMessage({
  role,
  content,
  evidence,
  onEvidenceClick,
  isStreaming = false
}: ChatMessageProps) {
  // Function to render text with citation links like [1]
  const renderContent = () => {
    if (!evidence || evidence.length === 0) {
      return <p className="whitespace-pre-wrap">{content}</p>;
    }

    // Parse [n] patterns for citation links
    const parts = content.split(/(\[\d+\])/g);

    return (
      <p className="whitespace-pre-wrap">
        {parts.map((part, i) => {
          const match = part.match(/\[(\d+)\]/);
          if (match) {
            const index = parseInt(match[1]) - 1;
            // Only render as clickable citation if index is valid
            if (index >= 0 && index < evidence.length) {
              const evidenceItem = evidence[index];
              if (evidenceItem && onEvidenceClick) {
                return (
                  <button
                    key={i}
                    onClick={() => onEvidenceClick(evidenceItem)}
                    className="inline-flex items-center justify-center min-w-[1.2rem] h-4.5 px-1 mx-0.5 text-[10px] font-bold text-primary bg-primary/10 hover:bg-primary/20 border border-primary/20 rounded cursor-pointer align-super transition-colors"
                    title={evidenceItem.sourceType}
                    aria-label={`View evidence ${match[1]} from ${evidenceItem.sourceType}`}
                  >
                    {match[1]}
                  </button>
                );
              }
              // Valid index but no evidenceItem or no click handler: render as plain text
              return part;
            }
            // Out-of-bounds citation: render as disabled/invalid citation
            return (
              <span
                key={i}
                className="inline-flex items-center justify-center min-w-[1.2rem] h-4.5 px-1 mx-0.5 text-[10px] font-bold text-muted-foreground bg-muted/50 border border-muted rounded align-super cursor-not-allowed"
                title="Citation not found"
              >
                {match[1]}
              </span>
            );
          }
          return part;
        })}
      </p>
    );
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className={cn(
        "flex gap-4 group",
        role === "user" ? "flex-row-reverse" : "flex-row"
      )}
    >
      {/* Avatar */}
      <div className={cn(
        "w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border",
        role === "assistant"
          ? "bg-primary/10 border-primary/20 text-primary"
          : "bg-secondary border-secondary-foreground/10 text-secondary-foreground"
      )}>
        {role === "assistant" ? (
          <Sparkles className={cn("w-4 h-4", isStreaming && "animate-pulse")} />
        ) : (
          <div className="w-4 h-4 bg-foreground/20 rounded-full" />
        )}
      </div>

      {/* Message Content */}
      <div className={cn(
        "flex-1 max-w-[80%]",
        role === "user" ? "text-right" : "text-left"
      )}>
        <div className={cn(
          "inline-block rounded-2xl p-4 text-sm leading-relaxed shadow-sm",
          role === "user"
            ? "bg-primary text-primary-foreground"
            : "bg-card border border-border"
        )}>
          {isStreaming ? (
            <div className="flex items-center gap-1">
              <span className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
              <span className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
              <span className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
            </div>
          ) : (
            renderContent()
          )}
        </div>

        {/* Evidence Footer */}
        {evidence && evidence.length > 0 && !isStreaming && (
          <div className="mt-2 flex flex-wrap gap-2 justify-start">
            {evidence.map((item, idx) => (
              <button
                key={item.id}
                onClick={() => onEvidenceClick?.(item)}
                className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground bg-secondary/30 hover:bg-secondary/50 px-2 py-1 rounded transition-colors"
                aria-label={`View evidence ${idx + 1}: ${item.claim} from ${item.sourceType}`}
              >
                <span className="font-mono text-[10px] bg-background/50 px-1 rounded border border-border">
                  {idx + 1}
                </span>
                <span className="truncate max-w-[150px]">
                  {item.sourceType}: {item.claim.slice(0, 30)}...
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  );
}
