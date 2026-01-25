import { useState, useRef, useCallback } from "react";
import { SidebarLayout } from "@/components/layout";
import { ChatMessage, EvidenceCard, ChatInput } from "@/components/chat";
import { AnimatePresence } from "framer-motion";
import { streamChatResponse, promptsApi } from "@/lib/api";
import type { EvidenceItem, SuggestedPrompt } from "@/types";

interface ChatMessageData {
  id: string;  // Stable key for React rendering
  role: "user" | "assistant";
  content: string;
  evidence?: EvidenceItem[];
  suggestedPrompts?: SuggestedPrompt[];
}

// Generate unique message IDs
let messageIdCounter = 0;
const generateMessageId = () => `msg-${Date.now()}-${++messageIdCounter}`;

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessageData[]>([
    {
      id: "initial-greeting",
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

    // Generate stable IDs for this message pair
    const userMsgId = generateMessageId();
    const assistantMsgId = generateMessageId();

    // Add user message immediately
    setMessages(prev => [...prev, { id: userMsgId, role: "user", content: message }]);

    // Start streaming state
    setIsStreaming(true);

    // Create abort controller for cancellation
    abortControllerRef.current = new AbortController();

    try {
      let fullResponse = "";

      // Add placeholder for assistant message
      setMessages(prev => [...prev, { id: assistantMsgId, role: "assistant", content: "" }]);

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

        // Handle final chunk
        if (chunk.done) {
          // Update conversation ID for continuity
          if (chunk.conversation_id) {
            setConversationId(chunk.conversation_id);
          }

          // Process suggested_prompts for progressive capture
          if (chunk.suggested_prompts && chunk.suggested_prompts.length > 0) {
            // Convert snake_case from API to camelCase for frontend
            const prompts: SuggestedPrompt[] = chunk.suggested_prompts.map(p => ({
              promptType: p.prompt_type,
              question: p.question,
              entityId: p.entity_id || null,
              entityName: p.entity_name || null,
              options: p.options.map(opt => ({
                value: opt.value,
                label: opt.label,
              })),
            }));

            // Update the final message with suggested prompts
            setMessages(prev => {
              const updated = [...prev];
              const lastIndex = updated.length - 1;
              if (lastIndex >= 0 && updated[lastIndex].role === "assistant") {
                updated[lastIndex] = { ...updated[lastIndex], suggestedPrompts: prompts };
              }
              return updated;
            });
          }
        }
      }

      // Final message is already updated with full content

    } catch (err) {
      // Handle abort (user cancelled)
      if (err instanceof Error && err.name === "AbortError") {
        return;
      }

      setError(err instanceof Error ? err.message : "Failed to send message");

      // Remove the empty assistant message on error
      setMessages(prev => {
        const lastMsg = prev[prev.length - 1];
        if (lastMsg?.role === "assistant" && !lastMsg.content) {
          return prev.slice(0, -1);
        }
        return prev;
      });

      console.error("Chat error:", err);
    } finally {
      setIsStreaming(false);
      abortControllerRef.current = null;
    }
  }, [conversationId]);

  // Handle responding to suggested prompts
  // Inline prompts are not persisted, so we create the prompt first, then respond to apply the answer to Neo4j
  const handlePromptRespond = useCallback(async (prompt: SuggestedPrompt, answer: string) => {
    let createdPromptId: string | null = null;

    try {
      // Step 1: Create the prompt in the database
      const createdPrompt = await promptsApi.create({
        promptType: prompt.promptType,
        question: prompt.question,
        entityId: prompt.entityId,
        entityType: "person", // Inline prompts are always for person entities
        entityName: prompt.entityName,
        options: prompt.options,
        allowCustom: true,
        priority: 0,
      });
      createdPromptId = createdPrompt.id;

      // Step 2: Respond to the prompt (this applies the answer to Neo4j)
      await promptsApi.respond(createdPrompt.id, { answer });
    } catch (err) {
      // If respond failed but create succeeded, clean up the orphaned prompt
      if (createdPromptId) {
        try {
          await promptsApi.dismiss(createdPromptId);
        } catch (cleanupErr) {
          console.warn("Could not clean up orphaned prompt:", cleanupErr);
        }
      }
      console.warn("Could not persist prompt response:", err);
      throw err; // Re-throw so ChatMessage can handle the error state
    }
  }, []);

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
                    key={msg.id}
                    role={msg.role}
                    content={msg.content}
                    evidence={msg.evidence}
                    onEvidenceClick={setSelectedEvidence}
                    isStreaming={isStreaming && i === messages.length - 1 && msg.role === "assistant" && !msg.content}
                    suggestedPrompts={msg.suggestedPrompts}
                    onPromptRespond={handlePromptRespond}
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
