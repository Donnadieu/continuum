/**
 * Manual notes input card for onboarding.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ChevronDown, Loader2, FileText } from "lucide-react";

interface ManualNotesCardProps {
  onAdd: (content: string) => void;
  isAdding: boolean;
  isConnected: boolean;
  error?: string;
}

export function ManualNotesCard({
  onAdd,
  isAdding,
  isConnected,
  error,
}: ManualNotesCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [content, setContent] = useState("");

  const handleAdd = () => {
    if (content.trim()) {
      onAdd(content.trim());
      setContent("");
    }
  };

  return (
    <div className="border border-border rounded-xl p-4 mb-4 bg-card/50">
      <div
        className="flex items-center justify-between cursor-pointer"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center">
          {/* Notes icon */}
          <div className="w-10 h-10 bg-purple-500 rounded-lg flex items-center justify-center mr-3">
            <FileText className="w-6 h-6 text-white" />
          </div>
          <div>
            <h3 className="text-foreground font-medium">Manual Notes</h3>
            <p className="text-muted-foreground text-sm">
              {isConnected ? "Notes added" : "Add personal context"}
            </p>
          </div>
        </div>
        <div className="flex items-center">
          {isConnected && (
            <span className="text-green-500 text-sm mr-3">Added</span>
          )}
          <ChevronDown
            className={`w-5 h-5 text-muted-foreground transition-transform ${
              expanded ? "rotate-180" : ""
            }`}
          />
        </div>
      </div>

      {expanded && (
        <div className="mt-4 pt-4 border-t border-border">
          <p className="text-muted-foreground text-sm mb-4">
            Add any personal notes or context about people, companies, or
            relationships you want Continuum to know about.
          </p>

          {/* Suggestions */}
          <div className="bg-secondary/50 rounded-lg p-3 mb-4">
            <h4 className="text-foreground text-sm font-medium mb-2">
              Ideas for what to include:
            </h4>
            <ul className="text-muted-foreground text-xs space-y-1">
              <li>• Important people in your life and how you know them</li>
              <li>• Companies you've worked with or are interested in</li>
              <li>• Key relationships between people you know</li>
              <li>• Personal preferences or important dates</li>
              <li>• Any context that would help Continuum assist you</li>
            </ul>
          </div>

          {/* Text area */}
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Example: John Smith is my colleague at Acme Corp. We work on the marketing team together. His birthday is in March..."
            className="w-full h-32 bg-secondary border border-border rounded-lg p-3 text-foreground placeholder-muted-foreground resize-none focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent"
          />

          {error && <p className="text-destructive text-sm mt-2">{error}</p>}

          <Button
            onClick={handleAdd}
            disabled={!content.trim() || isAdding}
            className="w-full mt-3"
          >
            {isAdding ? (
              <>
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                Adding...
              </>
            ) : (
              "Add Notes"
            )}
          </Button>
        </div>
      )}
    </div>
  );
}
