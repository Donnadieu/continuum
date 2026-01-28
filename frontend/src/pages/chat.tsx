import { ChatInput, ChatMessage, EvidenceCard } from "@/components/chat";
import { SidebarLayout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { chatApi, promptsApi, streamChatResponse } from "@/lib/api";
import type { EvidenceItem, SuggestedPrompt } from "@/types";
import { AnimatePresence } from "framer-motion";
import { RotateCcw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

// localStorage key for conversation persistence
const CONVERSATION_ID_KEY = "continuum_conversation_id";

interface ChatMessageData {
  id: string; // Stable key for React rendering
  role: "user" | "assistant";
  content: string;
  evidence?: EvidenceItem[];
  suggestedPrompts?: SuggestedPrompt[];
}

// Generate unique message IDs
let messageIdCounter = 0;
const generateMessageId = () => `msg-${Date.now()}-${++messageIdCounter}`;

// Initial greeting message shown when starting a new conversation
const INITIAL_GREETING: ChatMessageData = {
  id: "initial-greeting",
  role: "assistant",
  content:
    "Hello! I'm Continuum, your personal knowledge assistant. I have access to your connected notes, emails, and calendar. How can I help you today?",
};

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessageData[]>([INITIAL_GREETING]);
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceItem | null>(
    null,
  );
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isRestoring, setIsRestoring] = useState(true);
  const abortControllerRef = useRef<AbortController | null>(null);

  // Restore conversation from localStorage on mount
  useEffect(() => {
    const restoreConversation = async () => {
      const savedConversationId = localStorage.getItem(CONVERSATION_ID_KEY);
      if (!savedConversationId) {
        setIsRestoring(false);
        return;
      }

      try {
        const conversation = await chatApi.getConversation(savedConversationId);
        if (conversation && conversation.messages && conversation.messages.length > 0) {
          // Convert backend messages to frontend format
          const restoredMessages: ChatMessageData[] = conversation.messages.map((msg) => ({
            id: msg.id,
            role: msg.role as "user" | "assistant",
            content: msg.content,
          }));
          setMessages(restoredMessages);
          setConversationId(savedConversationId);
        }
      } catch (err) {
        // Conversation not found or expired - clear and start fresh
        console.warn("Could not restore conversation:", err);
        localStorage.removeItem(CONVERSATION_ID_KEY);
      } finally {
        setIsRestoring(false);
      }
    };

    restoreConversation();
  }, []);

  const handleSendMessage = useCallback(
    async (message: string) => {
      // Clear any previous error
      setError(null);

      // Generate stable IDs for this message pair
      const userMsgId = generateMessageId();
      const assistantMsgId = generateMessageId();

      // Add user message immediately
      setMessages((prev) => [
        ...prev,
        { id: userMsgId, role: "user", content: message },
      ]);

      // Start streaming state
      setIsStreaming(true);

      // Abort any existing request before starting a new one (prevents race conditions)
      abortControllerRef.current?.abort();
      abortControllerRef.current = new AbortController();

      try {
        let fullResponse = "";

        // Add placeholder for assistant message
        setMessages((prev) => [
          ...prev,
          { id: assistantMsgId, role: "assistant", content: "" },
        ]);

        // Stream the response
        for await (const chunk of streamChatResponse(
          { message, conversationId: conversationId || undefined },
          abortControllerRef.current.signal,
        )) {
          if (chunk.token) {
            fullResponse += chunk.token;
            // Update the assistant message by ID (not assuming it's the last one)
            setMessages((prev) => {
              return prev.map((msg) =>
                msg.id === assistantMsgId
                  ? { ...msg, content: fullResponse }
                  : msg,
              );
            });
          }

          // Handle final chunk
          if (chunk.done) {
            // Update conversation ID for continuity (even on error, so user can retry)
            if (chunk.conversation_id) {
              setConversationId(chunk.conversation_id);
              // Persist to localStorage for conversation restoration
              localStorage.setItem(CONVERSATION_ID_KEY, chunk.conversation_id);
            }

            // Check if this is an error response
            if (chunk.error) {
              // The token contains the error message, message is already updated
              // Don't process suggested prompts for error responses
              break;
            }

            // Process evidence from final chunk
            if (chunk.evidence && chunk.evidence.length > 0) {
              // Convert snake_case from API to camelCase for frontend
              const evidenceItems: EvidenceItem[] = chunk.evidence.map((e) => ({
                id: e.id,
                claim: e.claim,
                sourceType: e.source_type,
                sourceDate: e.source_date,
                sourceSnippet: e.source_snippet,
                confidence: e.confidence,
                extractionMethod: e.extraction_method,
              }));

              // Update the assistant message with evidence by ID
              setMessages((prev) => {
                return prev.map((msg) =>
                  msg.id === assistantMsgId
                    ? { ...msg, evidence: evidenceItems }
                    : msg,
                );
              });
            }

            // Process suggested_prompts for progressive capture
            if (chunk.suggested_prompts && chunk.suggested_prompts.length > 0) {
              // Convert snake_case from API to camelCase for frontend
              const prompts: SuggestedPrompt[] = chunk.suggested_prompts.map(
                (p) => ({
                  promptType: p.prompt_type,
                  question: p.question,
                  entityId: p.entity_id || null,
                  entityName: p.entity_name || null,
                  options: p.options.map((opt) => ({
                    value: opt.value,
                    label: opt.label,
                  })),
                }),
              );

              // Update the assistant message with suggested prompts by ID
              setMessages((prev) => {
                return prev.map((msg) =>
                  msg.id === assistantMsgId
                    ? { ...msg, suggestedPrompts: prompts }
                    : msg,
                );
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

        // Remove the empty assistant message on error (use ID to avoid race conditions)
        setMessages((prev) =>
          prev.filter((msg) => msg.id !== assistantMsgId || msg.content),
        );

        console.error("Chat error:", err);
      } finally {
        setIsStreaming(false);
        abortControllerRef.current = null;
      }
    },
    [conversationId],
  );

  // Clear conversation and start fresh
  const handleClearChat = useCallback(() => {
    // Abort any ongoing request
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;

    // Clear localStorage
    localStorage.removeItem(CONVERSATION_ID_KEY);

    // Reset state
    setConversationId(null);
    setMessages([INITIAL_GREETING]);
    setSelectedEvidence(null);
    setError(null);
    setIsStreaming(false);
  }, []);

  // Handle responding to suggested prompts
  // Inline prompts are not persisted, so we create the prompt first, then respond to apply the answer to Neo4j
  const handlePromptRespond = useCallback(
    async (prompt: SuggestedPrompt, answer: string) => {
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
    },
    [],
  );

  // Show loading while restoring conversation
  if (isRestoring) {
    return (
      <SidebarLayout>
        <div className="flex-1 flex items-center justify-center">
          <div className="flex items-center gap-2 text-muted-foreground">
            <span className="w-2 h-2 bg-primary rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
            <span className="w-2 h-2 bg-primary rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
            <span className="w-2 h-2 bg-primary rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
          </div>
        </div>
      </SidebarLayout>
    );
  }

  // Check if there's an actual conversation (more than just the greeting)
  const hasConversation = messages.length > 1 || conversationId !== null;

  return (
    <SidebarLayout>
      <div className="relative flex-1 h-full flex overflow-hidden">
        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col h-full bg-background transition-all duration-300">
          {/* Chat Header with New Chat button */}
          {hasConversation && (
            <div className="flex justify-end px-4 py-2 border-b border-border/50">
              <Button
                variant="ghost"
                size="sm"
                onClick={handleClearChat}
                className="text-muted-foreground hover:text-foreground"
              >
                <RotateCcw className="h-4 w-4 mr-2" />
                New Chat
              </Button>
            </div>
          )}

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
                    isStreaming={
                      isStreaming &&
                      i === messages.length - 1 &&
                      msg.role === "assistant" &&
                      !msg.content
                    }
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
          <ChatInput onSend={handleSendMessage} disabled={isStreaming} />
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
