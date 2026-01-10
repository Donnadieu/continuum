/**
 * OnboardingChat component for the personalization step of onboarding.
 * Displays a chat interface for collecting user profile information.
 */

import { useRef, useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Send, Sparkles, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Progress } from "@/components/ui/progress";
import { useOnboardingChat } from "@/hooks/use-onboarding-chat";
import type { OnboardingChatMessage } from "@/types";

interface OnboardingChatProps {
  /** Called when the onboarding chat is completed */
  onComplete?: () => void;
  /** Optional className for styling */
  className?: string;
}

/**
 * Chat message component
 */
function ChatMessageBubble({
  message,
  isTyping = false,
}: {
  message: OnboardingChatMessage;
  isTyping?: boolean;
}) {
  const isUser = message.role === "user";

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.2 }}
      className={cn(
        "flex gap-3 group",
        isUser ? "flex-row-reverse" : "flex-row"
      )}
    >
      {/* Avatar */}
      <div
        className={cn(
          "w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border",
          isUser
            ? "bg-secondary border-secondary-foreground/10"
            : "bg-primary/10 border-primary/20 text-primary"
        )}
      >
        {isUser ? (
          <div className="w-4 h-4 bg-foreground/20 rounded-full" />
        ) : (
          <Sparkles
            className={cn("w-4 h-4", isTyping && "animate-pulse")}
          />
        )}
      </div>

      {/* Message Content */}
      <div
        className={cn(
          "flex-1 max-w-[80%]",
          isUser ? "text-right" : "text-left"
        )}
      >
        <div
          className={cn(
            "inline-block rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm",
            isUser
              ? "bg-primary text-primary-foreground"
              : "bg-card border border-border"
          )}
        >
          {isTyping ? (
            <TypingIndicator />
          ) : (
            <p className="whitespace-pre-wrap">{message.content}</p>
          )}
        </div>
      </div>
    </motion.div>
  );
}

/**
 * Typing indicator - three bouncing dots
 */
function TypingIndicator() {
  return (
    <div className="flex items-center gap-1 px-2 py-1">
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
  );
}

/**
 * Chat input component
 */
function ChatInput({
  onSend,
  disabled = false,
  placeholder = "Type your response...",
}: {
  onSend: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
}) {
  const [input, setInput] = useState("");

  const handleSubmit = (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!input.trim() || disabled) return;

    onSend(input.trim());
    setInput("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex gap-2 items-end">
      <Textarea
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder={placeholder}
        disabled={disabled}
        className="min-h-[50px] max-h-[120px] resize-none flex-1"
        aria-label="Chat message input"
      />
      <Button
        type="submit"
        size="icon"
        disabled={!input.trim() || disabled}
        className="shrink-0 h-[50px] w-[50px]"
        aria-label="Send message"
      >
        <Send className="w-4 h-4" />
      </Button>
    </form>
  );
}

/**
 * Main OnboardingChat component
 */
export function OnboardingChat({ onComplete, className }: OnboardingChatProps) {
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const {
    messages,
    progress,
    isComplete,
    isLoading,
    isStarting,
    error,
    sendMessage,
  } = useOnboardingChat({
    onComplete,
  });

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  // Show loading skeleton while starting
  if (isStarting) {
    return (
      <div className={cn("flex flex-col h-full", className)}>
        <div className="p-4 border-b border-border">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium">Getting to know you</span>
            <span className="text-xs text-muted-foreground">0%</span>
          </div>
          <Progress value={0} className="h-2" />
        </div>
        <div className="flex-1 p-4 flex items-center justify-center">
          <div className="flex flex-col items-center gap-3 text-muted-foreground">
            <Loader2 className="w-8 h-8 animate-spin" />
            <p className="text-sm">Starting chat...</p>
          </div>
        </div>
      </div>
    );
  }

  // Show error state
  if (error) {
    return (
      <div className={cn("flex flex-col h-full", className)}>
        <div className="flex-1 p-4 flex items-center justify-center">
          <div className="text-center text-destructive">
            <p className="font-medium">Failed to start chat</p>
            <p className="text-sm text-muted-foreground mt-1">
              {error.message || "Please try again later"}
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={cn("flex flex-col h-full", className)}>
      {/* Progress bar header */}
      <div className="p-4 border-b border-border">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium">
            {isComplete ? "Profile complete!" : "Getting to know you"}
          </span>
          <span className="text-xs text-muted-foreground">{progress}%</span>
        </div>
        <Progress value={progress} className="h-2" />
      </div>

      {/* Messages container */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <AnimatePresence mode="popLayout">
          {messages.map((message) => (
            <ChatMessageBubble key={message.id} message={message} />
          ))}

          {/* Show typing indicator while loading */}
          {isLoading && (
            <ChatMessageBubble
              key="typing"
              message={{
                id: "typing",
                role: "assistant",
                content: "",
                createdAt: new Date().toISOString(),
              }}
              isTyping={true}
            />
          )}
        </AnimatePresence>

        {/* Scroll anchor */}
        <div ref={messagesEndRef} />
      </div>

      {/* Input area */}
      {!isComplete && (
        <div className="p-4 border-t border-border bg-background/50">
          <ChatInput
            onSend={sendMessage}
            disabled={isLoading}
            placeholder={isLoading ? "Waiting for response..." : "Type your response..."}
          />
        </div>
      )}

      {/* Completion message */}
      {isComplete && (
        <div className="p-4 border-t border-border bg-green-50 dark:bg-green-900/10">
          <p className="text-sm text-green-600 dark:text-green-400 text-center">
            Your profile is all set up! Continue to finish onboarding.
          </p>
        </div>
      )}
    </div>
  );
}
