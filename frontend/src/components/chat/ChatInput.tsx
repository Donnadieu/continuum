import { useState } from "react";
import { ArrowRight, Paperclip, Mic } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

interface ChatInputProps {
  onSend: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

export function ChatInput({
  onSend,
  disabled = false,
  placeholder = "Ask about your projects, people, or notes..."
}: ChatInputProps) {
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
    <div className="p-4 md:p-6 border-t border-border/50 bg-background/50 backdrop-blur-sm">
      <form
        onSubmit={handleSubmit}
        className="relative flex items-end gap-2 p-2 rounded-xl border border-input bg-card shadow-sm focus-within:ring-1 focus-within:ring-ring focus-within:border-ring transition-all"
      >
        {/* Optional: Attachment Button */}
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="mb-1 shrink-0 text-muted-foreground hover:text-foreground"
          disabled={disabled}
          aria-label="Attach file"
        >
          <Paperclip className="w-4 h-4" />
        </Button>

        {/* Text Input */}
        <Textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          className="min-h-[50px] max-h-[200px] w-full resize-none bg-transparent border-0 focus-visible:ring-0 p-3 text-sm"
        />

        {/* Voice Input Button (placeholder) */}
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="mb-1 shrink-0 text-muted-foreground hover:text-foreground"
          disabled={disabled}
          aria-label="Voice input"
        >
          <Mic className="w-4 h-4" />
        </Button>

        {/* Send Button */}
        <Button
          type="submit"
          size="icon"
          disabled={!input.trim() || disabled}
          className="mb-1 shrink-0"
          aria-label="Send message"
        >
          <ArrowRight className="w-4 h-4" />
        </Button>
      </form>
      <p className="text-[10px] text-muted-foreground text-center mt-2">
        Continuum AI can make mistakes. Verify important information.
      </p>
    </div>
  );
}
