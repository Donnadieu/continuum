import { useState, useRef, useCallback } from "react";
import { SidebarLayout } from "@/components/layout";
import { ChatMessage, EvidenceCard, ChatInput } from "@/components/chat";
import { AnimatePresence } from "framer-motion";
import { streamChatResponse } from "@/lib/api";
import type { EvidenceItem } from "@/types";

interface ChatMessageData {
  role: "user" | "assistant";
  content: string;
  evidence?: EvidenceItem[];
}

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessageData[]>([
    {
      role: "assistant",
      content: "Hello! I'm Continuum, your personal knowledge assistant. I have access to your connected notes, emails, and calendar. How can I help you today?"
    }
  ]);
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceItem | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const handleSendMessage = useCallback(async (message: string) => {
    // Clear any previous error
    setError(null);

    // Add user message immediately
    setMessages(prev => [...prev, { role: "user", content: message }]);

    // Start streaming state
    setIsStreaming(true);

    // Create abort controller for cancellation
    abortControllerRef.current = new AbortController();

    try {
      let fullResponse = "";

      // Add placeholder for assistant message
      setMessages(prev => [...prev, { role: "assistant", content: "" }]);

      // Stream the response
      for await (const chunk of streamChatResponse(
        { message, conversationId: conversationId || undefined },
        abortControllerRef.current.signal
      )) {
        if (chunk.token) {
          fullResponse += chunk.token;
          // Update the last message (assistant) with accumulated content
          setMessages(prev => {
            const updated = [...prev];
            const lastIndex = updated.length - 1;
            if (lastIndex >= 0 && updated[lastIndex].role === "assistant") {
              updated[lastIndex] = { ...updated[lastIndex], content: fullResponse };
            }
            return updated;
          });
        }

        // chunk.done indicates final chunk with entities, confidence, and suggested_prompts
        // These will be used in US-009 for inline prompts
      }

      // Final message is already updated with full content

    } catch (err) {
      // Handle abort (user cancelled)
      if (err instanceof Error && err.name === "AbortError") {
        return;
      }

      // Handle other errors
      const errorMessage = err instanceof Error ? err.message : "Failed to send message";
      setError(errorMessage);

      // Remove the empty assistant message on error
      setMessages(prev => {
        const updated = [...prev];
        if (updated.length > 0 && updated[updated.length - 1].role === "assistant" && !updated[updated.length - 1].content) {
          updated.pop();
        }
        return updated;
      });

      console.error("Chat error:", err);
    } finally {
      setIsStreaming(false);
      abortControllerRef.current = null;
    }
  }, [conversationId]);

  return (
    <SidebarLayout>
      <div className="relative flex-1 h-full flex overflow-hidden">
        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col h-full bg-background transition-all duration-300">
          {/* Messages Container */}
          <div className="flex-1 overflow-y-auto">
            <div className="max-w-3xl mx-auto w-full p-4 md:p-6 space-y-8">
              <AnimatePresence initial={false}>
                {messages.map((msg, i) => (
                  <ChatMessage
                    key={i}
                    role={msg.role}
                    content={msg.content}
                    evidence={msg.evidence}
                    onEvidenceClick={setSelectedEvidence}
                    isStreaming={isStreaming && i === messages.length - 1 && msg.role === "assistant" && !msg.content}
                  />
                ))}
              </AnimatePresence>

              {/* Error message */}
              {error && (
                <div className="p-4 rounded-lg bg-destructive/10 text-destructive text-sm">
                  {error}
                </div>
              )}
            </div>
          </div>

          {/* Chat Input */}
          <ChatInput
            onSend={handleSendMessage}
            disabled={isStreaming}
          />
        </div>

        {/* Evidence Panel */}
        {selectedEvidence && (
          <EvidenceCard
            evidence={selectedEvidence}
            onClose={() => setSelectedEvidence(null)}
          />
        )}
      </div>
    </SidebarLayout>
  );
}
