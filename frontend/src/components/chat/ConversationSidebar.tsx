import { cn } from "@/lib/utils";
import type { Conversation } from "@/types";
import { formatDistanceToNow } from "date-fns";
import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";

interface ConversationSidebarProps {
  conversations: Conversation[];
  isLoading: boolean;
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onDeleteConversation: (id: string) => void;
}

function truncateTitle(title: string | null | undefined, maxLength = 40): string {
  const display = title?.trim() || "New Conversation";
  if (display.length <= maxLength) return display;
  return display.slice(0, maxLength) + "...";
}

export function ConversationSidebar({
  conversations,
  isLoading,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onDeleteConversation,
}: ConversationSidebarProps) {
  return (
    <div className="h-full flex flex-col bg-background">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-border">
        <h2 className="font-semibold text-sm">Conversations</h2>
        <Button
          variant="ghost"
          size="icon"
          className="h-8 w-8"
          onClick={onNewChat}
          aria-label="New chat"
        >
          <Plus className="w-4 h-4" />
        </Button>
      </div>

      {/* Conversation List */}
      <ScrollArea className="flex-1">
        <div className="p-2 space-y-1">
          {isLoading ? (
            Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="p-3 space-y-2">
                <Skeleton className="h-4 w-3/4" />
                <Skeleton className="h-3 w-1/3" />
              </div>
            ))
          ) : conversations.length === 0 ? (
            <div className="px-4 py-8 text-center">
              <p className="text-sm text-muted-foreground">
                No conversations yet
              </p>
            </div>
          ) : (
            conversations.map((conversation) => {
              const isActive = conversation.id === activeConversationId;
              return (
                <button
                  key={conversation.id}
                  onClick={() => onSelectConversation(conversation.id)}
                  className={cn(
                    "group w-full text-left rounded-lg px-3 py-2.5 transition-colors",
                    "hover:bg-secondary/50",
                    isActive && "bg-primary/10 border-l-2 border-primary",
                    !isActive && "border-l-2 border-transparent"
                  )}
                  aria-label={`Open conversation: ${truncateTitle(conversation.title)}`}
                  aria-current={isActive ? "true" : undefined}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <p
                        className={cn(
                          "text-sm truncate",
                          isActive
                            ? "font-medium text-foreground"
                            : "text-foreground/80"
                        )}
                      >
                        {truncateTitle(conversation.title)}
                      </p>
                      <p className="text-xs text-muted-foreground mt-0.5">
                        {conversation.updatedAt &&
                        !Number.isNaN(new Date(conversation.updatedAt).getTime())
                          ? formatDistanceToNow(new Date(conversation.updatedAt), {
                              addSuffix: true,
                            })
                          : "just now"}
                      </p>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground hover:text-destructive"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteConversation(conversation.id);
                      }}
                      aria-label={`Delete conversation: ${truncateTitle(conversation.title)}`}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </ScrollArea>
    </div>
  );
}
