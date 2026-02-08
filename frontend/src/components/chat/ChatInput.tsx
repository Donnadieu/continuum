import { useEffect, useRef, useState } from "react";
import { ArrowRight, Loader2, MicOff, Mic, Paperclip } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useSpeechRecognition } from "@/hooks/useSpeechRecognition";
import { chatApi } from "@/lib/api";
import type { AttachmentData } from "./AttachmentPreview";
import { AttachmentPreview } from "./AttachmentPreview";

interface ChatInputProps {
  onSend: (message: string, attachmentIds?: string[]) => void;
  disabled?: boolean;
  placeholder?: string;
}

export function ChatInput({
  onSend,
  disabled = false,
  placeholder = "Ask about your projects, people, or notes..."
}: ChatInputProps) {
  const [input, setInput] = useState("");
  const [attachments, setAttachments] = useState<AttachmentData[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const {
    isListening,
    isSupported: voiceSupported,
    transcript,
    startListening,
    stopListening,
    resetTranscript,
  } = useSpeechRecognition();

  // Append transcript to input when voice recognition produces results
  useEffect(() => {
    if (transcript) {
      setInput((prev) => (prev ? prev + " " : "") + transcript);
      resetTranscript();
    }
  }, [transcript, resetTranscript]);

  const canSend = (input.trim() || attachments.length > 0) && !disabled && !isUploading;

  const handleSubmit = (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!canSend) return;

    const attachmentIds = attachments.length > 0
      ? attachments.map((a) => a.id)
      : undefined;

    onSend(input.trim(), attachmentIds);
    setInput("");
    setAttachments([]);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Reset input so the same file can be selected again
    e.target.value = "";

    setIsUploading(true);
    try {
      const result = await chatApi.uploadAttachment(file);
      setAttachments((prev) => [
        ...prev,
        {
          id: result.id,
          filename: result.filename,
          mimeType: result.mimeType,
          sizeBytes: result.sizeBytes,
          url: "",
        },
      ]);
    } catch (err) {
      console.error("Upload failed:", err);
    } finally {
      setIsUploading(false);
    }
  };

  const handleRemoveAttachment = (id: string) => {
    setAttachments((prev) => prev.filter((a) => a.id !== id));
  };

  const handleVoiceToggle = () => {
    if (isListening) {
      stopListening();
    } else {
      startListening();
    }
  };

  return (
    <div className="p-4 md:p-6 border-t border-border/50 bg-background/50 backdrop-blur-sm">
      {/* Attachment preview strip */}
      {attachments.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-2">
          {attachments.map((att) => (
            <AttachmentPreview
              key={att.id}
              attachment={att}
              variant="input"
              onRemove={() => handleRemoveAttachment(att.id)}
            />
          ))}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="relative flex items-end gap-2 p-2 rounded-xl border border-input bg-card shadow-sm focus-within:ring-1 focus-within:ring-ring focus-within:border-ring transition-all"
      >
        {/* Attachment Button */}
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="mb-1 shrink-0 text-muted-foreground hover:text-foreground"
          disabled={disabled || isUploading}
          onClick={() => fileInputRef.current?.click()}
          aria-label="Attach file"
        >
          {isUploading ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Paperclip className="w-4 h-4" />
          )}
        </Button>
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          accept="image/jpeg,image/png,image/gif,image/webp,application/pdf,text/plain,text/csv,text/markdown"
          onChange={handleFileChange}
        />

        {/* Text Input */}
        <Textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          className="min-h-[50px] max-h-[200px] w-full resize-none bg-transparent border-0 focus-visible:ring-0 p-3 text-sm"
        />

        {/* Voice Input Button */}
        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className={`mb-1 shrink-0 ${
                isListening
                  ? "text-red-500 animate-pulse"
                  : "text-muted-foreground hover:text-foreground"
              }`}
              disabled={disabled || !voiceSupported}
              onClick={handleVoiceToggle}
              aria-label={isListening ? "Stop listening" : "Voice input"}
            >
              {isListening ? (
                <MicOff className="w-4 h-4" />
              ) : (
                <Mic className="w-4 h-4" />
              )}
            </Button>
          </TooltipTrigger>
          <TooltipContent>
            {!voiceSupported
              ? "Voice not supported in this browser"
              : isListening
                ? "Stop listening"
                : "Start voice input"}
          </TooltipContent>
        </Tooltip>

        {/* Send Button */}
        <Button
          type="submit"
          size="icon"
          disabled={!canSend}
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
