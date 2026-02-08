import { cn } from "@/lib/utils";
import type { EvidenceItem, SuggestedPrompt } from "@/types";
import { motion } from "framer-motion";
import { Calendar, Check, FileText, Mail, Pencil, Sparkles, ThumbsDown, ThumbsUp, Trash2, User, X } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

// Map source types to icons and display names
const sourceTypeConfig: Record<string, { icon: LucideIcon; label: string }> = {
  google_gmail: { icon: Mail, label: "Email" },
  gmail: { icon: Mail, label: "Email" },
  email: { icon: Mail, label: "Email" },
  google_calendar: { icon: Calendar, label: "Calendar" },
  calendar: { icon: Calendar, label: "Calendar" },
  google_contacts: { icon: User, label: "Contact" },
  contacts: { icon: User, label: "Contact" },
  contact: { icon: User, label: "Contact" },
  person: { icon: User, label: "Person" },
  entity: { icon: User, label: "Source" },
  notes: { icon: FileText, label: "Note" },
  manual_notes: { icon: FileText, label: "Note" },
};

// Patterns for inferring source type from claim content
const claimInferencePatterns: Array<{ patterns: string[]; config: { icon: LucideIcon; label: string } }> = [
  { patterns: ["@gmail.com", "subject:", "from:"], config: { icon: Mail, label: "Email" } },
  { patterns: ["meeting", "calendar", "scheduled", "event"], config: { icon: Calendar, label: "Calendar" } },
  { patterns: ["contact", "phone"], config: { icon: User, label: "Contact" } },
];

const GENERIC_SOURCE_TYPES = new Set(["entity", "person", "source"]);

function getSourceConfig(sourceType: string, claim?: string): { icon: LucideIcon; label: string } {
  const normalized = sourceType.toLowerCase().replace(/[^a-z_]/g, "");

  // Use direct mapping for known non-generic types
  const directConfig = sourceTypeConfig[normalized];
  if (directConfig && !GENERIC_SOURCE_TYPES.has(normalized)) {
    return directConfig;
  }

  // For generic types, try to infer from claim content
  if (claim && GENERIC_SOURCE_TYPES.has(normalized)) {
    const claimLower = claim.toLowerCase();
    for (const { patterns, config } of claimInferencePatterns) {
      if (patterns.some((p) => claimLower.includes(p))) {
        return config;
      }
    }
  }

  return directConfig || { icon: FileText, label: sourceType };
}

export interface ChatMessageProps {
  role: "user" | "assistant";
  content: string;
  backendId?: string;
  feedback?: "up" | "down" | null;
  evidence?: EvidenceItem[];
  onEvidenceClick?: (evidence: EvidenceItem) => void;
  isStreaming?: boolean;
  suggestedPrompts?: SuggestedPrompt[];
  onPromptRespond?: (prompt: SuggestedPrompt, answer: string) => Promise<void>;
  onFeedback?: (rating: "up" | "down") => void;
  onEdit?: (newContent: string) => void;
  onDelete?: () => void;
}

export function ChatMessage({
  role,
  content,
  backendId,
  feedback,
  evidence,
  onEvidenceClick,
  isStreaming = false,
  suggestedPrompts,
  onPromptRespond,
  onFeedback,
  onEdit,
  onDelete,
}: ChatMessageProps) {
  // Track which prompts have been answered/dismissed
  const [answeredPrompts, setAnsweredPrompts] = useState<Set<string>>(
    new Set(),
  );
  const [respondingPrompt, setRespondingPrompt] = useState<string | null>(null);
  const [confirmationMessage, setConfirmationMessage] = useState<string | null>(
    null,
  );
  const [isEditing, setIsEditing] = useState(false);
  const [editContent, setEditContent] = useState(content);

  const handlePromptAnswer = async (
    prompt: SuggestedPrompt,
    answer: string,
  ) => {
    if (!onPromptRespond || respondingPrompt) return;

    const promptKey = prompt.entityId || prompt.question;
    setRespondingPrompt(promptKey);
    try {
      await onPromptRespond(prompt, answer);
      setAnsweredPrompts((prev) => new Set(prev).add(promptKey));
      // Show confirmation message
      const subject = prompt.entityName || "they";
      const answerLower = answer.toLowerCase();
      // Use proper article detection - "an" before vowel sounds
      const needsAn = /^[aeiou]/i.test(answerLower);
      const article = needsAn ? "an " : "a ";
      setConfirmationMessage(
        `Got it! I'll remember that ${subject} is ${article}${answerLower}.`,
      );
      // Clear confirmation after 3 seconds
      setTimeout(() => setConfirmationMessage(null), 3000);
    } catch (error) {
      console.error("Failed to respond to prompt:", error);
    } finally {
      setRespondingPrompt(null);
    }
  };

  const handleDismissPrompt = (promptId: string) => {
    setAnsweredPrompts((prev) => new Set(prev).add(promptId));
  };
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
        role === "user" ? "flex-row-reverse" : "flex-row",
      )}
    >
      {/* Avatar */}
      <div
        className={cn(
          "w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border",
          role === "assistant"
            ? "bg-primary/10 border-primary/20 text-primary"
            : "bg-secondary border-secondary-foreground/10 text-secondary-foreground",
        )}
      >
        {role === "assistant" ? (
          <Sparkles className={cn("w-4 h-4", isStreaming && "animate-pulse")} />
        ) : (
          <div className="w-4 h-4 bg-foreground/20 rounded-full" />
        )}
      </div>

      {/* Message Content */}
      <div
        className={cn(
          "flex-1 max-w-[80%]",
          role === "user" ? "text-right" : "text-left",
        )}
      >
        {/* Edit mode for user messages */}
        {isEditing ? (
          <div className="space-y-2">
            <Textarea
              value={editContent}
              onChange={(e) => setEditContent(e.target.value)}
              className="min-h-[60px] text-sm"
              autoFocus
            />
            <div className="flex gap-2">
              <Button
                size="sm"
                onClick={() => {
                  if (editContent.trim() && onEdit) {
                    onEdit(editContent.trim());
                  }
                  setIsEditing(false);
                }}
              >
                Save
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setEditContent(content);
                  setIsEditing(false);
                }}
              >
                Cancel
              </Button>
            </div>
          </div>
        ) : (
          <div
            className={cn(
              "inline-block rounded-2xl p-4 text-sm leading-relaxed shadow-sm",
              role === "user"
                ? "bg-primary text-primary-foreground"
                : "bg-card border border-border",
            )}
          >
            {isStreaming ? (
              <div className="flex items-center gap-1">
                <span
                  className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce"
                  style={{ animationDelay: "0ms" }}
                />
                <span
                  className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce"
                  style={{ animationDelay: "150ms" }}
                />
                <span
                  className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce"
                  style={{ animationDelay: "300ms" }}
                />
              </div>
            ) : (
              renderContent()
            )}
          </div>
        )}

        {/* Evidence Footer */}
        {evidence && evidence.length > 0 && !isStreaming && (
          <div className="mt-2 flex flex-wrap gap-2 justify-start">
            {evidence.map((item, idx) => {
              const { icon: SourceIcon, label } = getSourceConfig(item.sourceType, item.claim || item.sourceSnippet);
              return (
                <button
                  key={item.id}
                  onClick={() => onEvidenceClick?.(item)}
                  className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground bg-secondary/30 hover:bg-secondary/50 px-2 py-1.5 rounded-lg transition-colors"
                  aria-label={`View evidence ${idx + 1}: ${item.claim} from ${label}`}
                  title={item.claim}
                >
                  <span className="font-mono text-[10px] bg-background/50 px-1 rounded border border-border">
                    {idx + 1}
                  </span>
                  <SourceIcon className="w-3.5 h-3.5" />
                  <span className="text-[11px]">{label}</span>
                </button>
              );
            })}
          </div>
        )}

        {/* Inline Prompts for Progressive Capture */}
        {role === "assistant" &&
          !isStreaming &&
          suggestedPrompts &&
          suggestedPrompts.length > 0 && (
            <div className="mt-3 space-y-2">
              {/* Confirmation message */}
              {confirmationMessage && (
                <motion.div
                  initial={{ opacity: 0, y: -5 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className="flex items-center gap-2 text-xs text-green-600 dark:text-green-400 bg-green-50 dark:bg-green-900/20 px-3 py-2 rounded-lg"
                >
                  <Check className="w-3 h-3" />
                  {confirmationMessage}
                </motion.div>
              )}

              {/* Render prompts that haven't been answered */}
              {suggestedPrompts
                .filter(
                  (prompt) =>
                    !answeredPrompts.has(prompt.entityId || prompt.question),
                )
                .map((prompt) => {
                  const promptKey = prompt.entityId || prompt.question;
                  const isResponding = respondingPrompt === promptKey;

                  return (
                    <motion.div
                      key={promptKey}
                      initial={{ opacity: 0, y: 5 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, height: 0 }}
                      className="bg-secondary/30 border border-border/50 rounded-lg p-3"
                    >
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <p className="text-xs text-muted-foreground leading-relaxed">
                          {prompt.question}
                        </p>
                        <button
                          onClick={() => handleDismissPrompt(promptKey)}
                          className="text-muted-foreground/50 hover:text-muted-foreground p-0.5 rounded transition-colors"
                          title="Dismiss"
                          aria-label="Dismiss prompt"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {prompt.options.map((option) => (
                          <button
                            key={option.value}
                            onClick={() =>
                              handlePromptAnswer(prompt, option.value)
                            }
                            disabled={isResponding}
                            className={cn(
                              "text-xs px-2.5 py-1 rounded-full border transition-colors",
                              isResponding
                                ? "opacity-50 cursor-not-allowed"
                                : "bg-background hover:bg-primary/10 hover:border-primary/30 hover:text-primary border-border",
                            )}
                          >
                            {option.label}
                          </button>
                        ))}
                      </div>
                    </motion.div>
                  );
                })}
            </div>
          )}

        {/* Feedback buttons for assistant messages */}
        {role === "assistant" && backendId && !isStreaming && content && (
          <div className="mt-1.5 flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon"
              className={cn(
                "h-7 w-7",
                feedback === "up"
                  ? "text-green-600 dark:text-green-400"
                  : "text-muted-foreground/50 opacity-0 group-hover:opacity-100",
              )}
              onClick={() => onFeedback?.("up")}
              aria-label="Thumbs up"
            >
              <ThumbsUp className="w-3.5 h-3.5" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className={cn(
                "h-7 w-7",
                feedback === "down"
                  ? "text-red-500 dark:text-red-400"
                  : "text-muted-foreground/50 opacity-0 group-hover:opacity-100",
              )}
              onClick={() => onFeedback?.("down")}
              aria-label="Thumbs down"
            >
              <ThumbsDown className="w-3.5 h-3.5" />
            </Button>
          </div>
        )}

        {/* Edit/Delete toolbar for user messages */}
        {role === "user" && backendId && !isStreaming && !isEditing && (
          <div className="mt-1 flex items-center gap-1 justify-end opacity-0 group-hover:opacity-100 transition-opacity">
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 text-muted-foreground/50 hover:text-foreground"
              onClick={() => {
                setEditContent(content);
                setIsEditing(true);
              }}
              aria-label="Edit message"
            >
              <Pencil className="w-3.5 h-3.5" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 text-muted-foreground/50 hover:text-destructive"
              onClick={onDelete}
              aria-label="Delete message"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </Button>
          </div>
        )}
      </div>
    </motion.div>
  );
}
