import { ChatInput, ChatMessage, EvidenceCard } from "@/components/chat";
import { ConversationSidebar } from "@/components/chat/ConversationSidebar";
import { MobileConversationSheet } from "@/components/chat/MobileConversationSheet";
import { SidebarLayout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { chatApi, promptsApi, streamChatResponse } from "@/lib/api";
import { useConversations, useDeleteConversation } from "@/hooks/use-continuum";
import type { Conversation, EvidenceItem, SuggestedPrompt } from "@/types";
import { AnimatePresence } from "framer-motion";
import { PanelLeftClose, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

// localStorage key for conversation persistence
const CONVERSATION_ID_KEY = "continuum_conversation_id";

interface ChatMessageData {
  id: string; // Stable key for React rendering
  backendId?: string; // ID from the database (for feedback/edit/delete)
  role: "user" | "assistant";
  content: string;
  feedback?: "up" | "down" | null;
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
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceItem | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isRestoring, setIsRestoring] = useState(true);
  const [mobileSheetOpen, setMobileSheetOpen] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  // Conversation sidebar data
  const { data: conversations = [], isLoading: conversationsLoading, refetch: refetchConversations } = useConversations();
  const deleteConversationMutation = useDeleteConversation();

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
          const restoredMessages: ChatMessageData[] = conversation.messages.map((msg) => ({
            id: msg.id,
            backendId: msg.id,
            role: msg.role as "user" | "assistant",
            content: msg.content,
            feedback: msg.feedback,
            evidence: msg.evidence,
          }));
          setMessages(restoredMessages);
          setConversationId(savedConversationId);
        }
      } catch (err) {
        console.warn("Could not restore conversation:", err);
        localStorage.removeItem(CONVERSATION_ID_KEY);
      } finally {
        setIsRestoring(false);
      }
    };

    restoreConversation();
  }, []);

  // Select an existing conversation from the sidebar
  const handleSelectConversation = useCallback(async (id: string) => {
    // Abort any ongoing stream
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;
    setIsStreaming(false);
    setError(null);
    setSelectedEvidence(null);

    try {
      const conversation = await chatApi.getConversation(id);
      if (conversation && conversation.messages) {
        const loadedMessages: ChatMessageData[] = conversation.messages.map((msg) => ({
          id: msg.id,
          backendId: msg.id,
          role: msg.role as "user" | "assistant",
          content: msg.content,
          feedback: msg.feedback,
          evidence: msg.evidence,
        }));
        setMessages(loadedMessages.length > 0 ? loadedMessages : [INITIAL_GREETING]);
        setConversationId(id);
        localStorage.setItem(CONVERSATION_ID_KEY, id);
      }
    } catch (err) {
      console.error("Failed to load conversation:", err);
    }
  }, []);

  // Delete a conversation from the sidebar
  const handleDeleteConversation = useCallback(async (id: string) => {
    try {
      await deleteConversationMutation.mutateAsync(id);
      // If we deleted the active conversation, reset to new chat
      if (id === conversationId) {
        localStorage.removeItem(CONVERSATION_ID_KEY);
        setConversationId(null);
        setMessages([INITIAL_GREETING]);
        setSelectedEvidence(null);
        setError(null);
      }
    } catch (err) {
      console.error("Failed to delete conversation:", err);
    }
  }, [conversationId, deleteConversationMutation]);

  const handleSendMessage = useCallback(
    async (message: string, attachmentIds?: string[]) => {
      setError(null);

      const userMsgId = generateMessageId();
      const assistantMsgId = generateMessageId();

      setMessages((prev) => [
        ...prev,
        { id: userMsgId, role: "user", content: message },
      ]);

      setIsStreaming(true);
      abortControllerRef.current?.abort();
      abortControllerRef.current = new AbortController();

      try {
        let fullResponse = "";

        setMessages((prev) => [
          ...prev,
          { id: assistantMsgId, role: "assistant", content: "" },
        ]);

        for await (const chunk of streamChatResponse(
          {
            message,
            conversationId: conversationId || undefined,
            attachmentIds,
          },
          abortControllerRef.current.signal,
        )) {
          if (chunk.token) {
            fullResponse += chunk.token;
            setMessages((prev) =>
              prev.map((msg) =>
                msg.id === assistantMsgId
                  ? { ...msg, content: fullResponse }
                  : msg,
              ),
            );
          }

          if (chunk.done) {
            if (chunk.conversation_id) {
              setConversationId(chunk.conversation_id);
              localStorage.setItem(CONVERSATION_ID_KEY, chunk.conversation_id);
            }

            if (chunk.error) break;

            // Store backend message IDs for feedback/edit/delete
            if (chunk.user_message_id || chunk.assistant_message_id) {
              setMessages((prev) =>
                prev.map((msg) => {
                  if (msg.id === userMsgId && chunk.user_message_id) {
                    return { ...msg, backendId: chunk.user_message_id };
                  }
                  if (msg.id === assistantMsgId && chunk.assistant_message_id) {
                    return { ...msg, backendId: chunk.assistant_message_id };
                  }
                  return msg;
                }),
              );
            }

            if (chunk.evidence && chunk.evidence.length > 0) {
              const evidenceItems: EvidenceItem[] = chunk.evidence.map((e) => ({
                id: e.id,
                claim: e.claim,
                sourceType: e.source_type,
                sourceDate: e.source_date,
                sourceSnippet: e.source_snippet,
                confidence: e.confidence,
                extractionMethod: e.extraction_method,
              }));

              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === assistantMsgId
                    ? { ...msg, evidence: evidenceItems }
                    : msg,
                ),
              );
            }

            if (chunk.suggested_prompts && chunk.suggested_prompts.length > 0) {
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

              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === assistantMsgId
                    ? { ...msg, suggestedPrompts: prompts }
                    : msg,
                ),
              );
            }

            // Refresh sidebar after new message
            refetchConversations();
          }
        }
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") return;

        setError(err instanceof Error ? err.message : "Failed to send message");
        setMessages((prev) =>
          prev.filter((msg) => msg.id !== assistantMsgId || msg.content),
        );
        console.error("Chat error:", err);
      } finally {
        setIsStreaming(false);
        abortControllerRef.current = null;
      }
    },
    [conversationId, refetchConversations],
  );

  // Clear conversation and start fresh
  const handleClearChat = useCallback(() => {
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;

    localStorage.removeItem(CONVERSATION_ID_KEY);
    setConversationId(null);
    setMessages([INITIAL_GREETING]);
    setSelectedEvidence(null);
    setError(null);
    setIsStreaming(false);
    refetchConversations();
  }, [refetchConversations]);

  // Handle responding to suggested prompts
  const handlePromptRespond = useCallback(
    async (prompt: SuggestedPrompt, answer: string) => {
      let createdPromptId: string | null = null;

      try {
        const createdPrompt = await promptsApi.create({
          promptType: prompt.promptType,
          question: prompt.question,
          entityId: prompt.entityId,
          entityType: "person",
          entityName: prompt.entityName,
          options: prompt.options,
          allowCustom: true,
          priority: 0,
        });
        createdPromptId = createdPrompt.id;
        await promptsApi.respond(createdPrompt.id, { answer });
      } catch (err) {
        if (createdPromptId) {
          try {
            await promptsApi.dismiss(createdPromptId);
          } catch (cleanupErr) {
            console.warn("Could not clean up orphaned prompt:", cleanupErr);
          }
        }
        console.warn("Could not persist prompt response:", err);
        throw err;
      }
    },
    [],
  );

  // Handle feedback on assistant messages
  const handleFeedback = useCallback(
    async (messageId: string, backendId: string, rating: "up" | "down") => {
      try {
        // Read current feedback from state via functional updater to avoid stale closure
        let currentFeedback: "up" | "down" | null | undefined;
        setMessages((prev) => {
          currentFeedback = prev.find((m) => m.id === messageId)?.feedback;
          return prev; // no-op, just reading
        });

        if (currentFeedback === rating) {
          // Toggle off - remove feedback
          await chatApi.removeFeedback(backendId);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === messageId ? { ...m, feedback: null } : m,
            ),
          );
        } else {
          // Set new feedback
          await chatApi.submitFeedback(backendId, { rating });
          setMessages((prev) =>
            prev.map((m) =>
              m.id === messageId ? { ...m, feedback: rating } : m,
            ),
          );
        }
      } catch (err) {
        console.error("Failed to submit feedback:", err);
      }
    },
    [],
  );

  // Handle editing a user message
  const handleEditMessage = useCallback(
    async (messageId: string, backendId: string, newContent: string) => {
      try {
        await chatApi.editMessage(backendId, newContent);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === messageId ? { ...m, content: newContent } : m,
          ),
        );
      } catch (err) {
        console.error("Failed to edit message:", err);
      }
    },
    [],
  );

  // Handle deleting a user message (and its paired assistant response)
  const handleDeleteMessage = useCallback(
    async (messageId: string, backendId: string) => {
      try {
        await chatApi.deleteMessage(backendId);
        // Use functional updater to find index from current state (avoids stale closure)
        setMessages((prev) => {
          const idx = prev.findIndex((m) => m.id === messageId);
          if (idx < 0) return prev;
          const next = [...prev];
          // Remove the user message
          next.splice(idx, 1);
          // If the next message was an assistant response, remove it too
          if (next[idx] && next[idx].role === "assistant") {
            next.splice(idx, 1);
          }
          return next.length > 0 ? next : [INITIAL_GREETING];
        });
      } catch (err) {
        console.error("Failed to delete message:", err);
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

  const hasConversation = messages.length > 1 || conversationId !== null;

  return (
    <SidebarLayout>
      <div className="relative flex-1 h-full flex overflow-hidden">
        {/* Desktop Conversation Sidebar */}
        <div className="hidden md:block w-72 border-r border-border shrink-0">
          <ConversationSidebar
            conversations={conversations}
            isLoading={conversationsLoading}
            activeConversationId={conversationId}
            onSelectConversation={handleSelectConversation}
            onNewChat={handleClearChat}
            onDeleteConversation={handleDeleteConversation}
          />
        </div>

        {/* Mobile Conversation Sheet */}
        <MobileConversationSheet
          open={mobileSheetOpen}
          onOpenChange={setMobileSheetOpen}
          conversations={conversations}
          isLoading={conversationsLoading}
          activeConversationId={conversationId}
          onSelectConversation={handleSelectConversation}
          onNewChat={handleClearChat}
          onDeleteConversation={handleDeleteConversation}
        />

        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col h-full bg-background transition-all duration-300">
          {/* Chat Header */}
          <div className="flex items-center justify-between px-4 py-2 border-b border-border/50">
            {/* Mobile sidebar toggle */}
            <Button
              variant="ghost"
              size="icon"
              className="md:hidden text-muted-foreground hover:text-foreground"
              onClick={() => setMobileSheetOpen(true)}
              aria-label="Open conversations"
            >
              <PanelLeftClose className="h-4 w-4" />
            </Button>

            {hasConversation && (
              <Button
                variant="ghost"
                size="sm"
                onClick={handleClearChat}
                className="text-muted-foreground hover:text-foreground ml-auto"
              >
                <RotateCcw className="h-4 w-4 mr-2" />
                New Chat
              </Button>
            )}
          </div>

          {/* Messages Container */}
          <div className="flex-1 overflow-y-auto">
            <div className="max-w-3xl mx-auto w-full p-4 md:p-6 space-y-8">
              <AnimatePresence initial={false}>
                {messages.map((msg, i) => (
                  <ChatMessage
                    key={msg.id}
                    role={msg.role}
                    content={msg.content}
                    backendId={msg.backendId}
                    feedback={msg.feedback}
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
                    onFeedback={
                      msg.backendId
                        ? (rating) => handleFeedback(msg.id, msg.backendId!, rating)
                        : undefined
                    }
                    onEdit={
                      msg.backendId && msg.role === "user"
                        ? (newContent) => handleEditMessage(msg.id, msg.backendId!, newContent)
                        : undefined
                    }
                    onDelete={
                      msg.backendId && msg.role === "user"
                        ? () => handleDeleteMessage(msg.id, msg.backendId!)
                        : undefined
                    }
                  />
                ))}
              </AnimatePresence>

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
