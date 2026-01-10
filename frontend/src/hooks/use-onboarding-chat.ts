/**
 * Hook for managing onboarding chat state and actions.
 */

import { useState, useCallback, useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { onboardingApi } from "@/lib/api";
import type {
  OnboardingChatStartResponse,
  OnboardingChatResponse,
  OnboardingChatMessage,
  ExtractedProfileData,
} from "@/types";

interface UseOnboardingChatOptions {
  /** Called when onboarding chat is completed */
  onComplete?: () => void;
  /** Auto-start chat on mount */
  autoStart?: boolean;
}

interface UseOnboardingChatReturn {
  /** Chat messages history */
  messages: OnboardingChatMessage[];
  /** Progress percentage (0-100) */
  progress: number;
  /** Whether the chat is complete */
  isComplete: boolean;
  /** Whether we're waiting for a response */
  isLoading: boolean;
  /** Whether the initial chat is loading */
  isStarting: boolean;
  /** Current error, if any */
  error: Error | null;
  /** Send a message in the chat */
  sendMessage: (message: string) => void;
  /** Start or restart the chat */
  startChat: () => void;
  /** The conversation ID */
  conversationId: string | null;
  /** Key for the next question being asked */
  nextQuestionKey: string | null;
  /** Extracted profile data from the conversation */
  extractedData: ExtractedProfileData | null;
}

/**
 * Hook for managing the onboarding chat conversation.
 * Handles message state, progress tracking, and API communication.
 */
export function useOnboardingChat(
  options: UseOnboardingChatOptions = {}
): UseOnboardingChatReturn {
  const { onComplete, autoStart = true } = options;
  const queryClient = useQueryClient();

  // Local state for messages
  const [messages, setMessages] = useState<OnboardingChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [progress, setProgress] = useState(0);
  const [isComplete, setIsComplete] = useState(false);
  const [nextQuestionKey, setNextQuestionKey] = useState<string | null>(null);
  const [extractedData, setExtractedData] = useState<ExtractedProfileData | null>(null);

  // Query to start/resume the chat
  const {
    refetch: startChatQuery,
    isLoading: isStarting,
    error: startError,
  } = useQuery<OnboardingChatStartResponse>({
    queryKey: ["onboarding", "chat", "start"],
    queryFn: onboardingApi.startChat,
    enabled: false, // We'll trigger manually or via autoStart
    staleTime: 0, // Always fetch fresh
  });

  // Mutation to send messages
  const sendMessageMutation = useMutation({
    mutationFn: onboardingApi.sendChatMessage,
    onSuccess: (response: OnboardingChatResponse) => {
      // Add assistant message to history
      const assistantMessage: OnboardingChatMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: response.message,
        createdAt: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMessage]);
      setProgress(response.progress);
      setIsComplete(response.isComplete);
      setNextQuestionKey(response.nextQuestionKey);
      setExtractedData(response.extractedData ?? null);

      // Trigger onComplete callback if chat finished
      if (response.isComplete) {
        onComplete?.();
        // Invalidate onboarding status query
        queryClient.invalidateQueries({ queryKey: ["onboarding", "status"] });
      }
    },
  });

  // Start the chat (called on mount if autoStart is true)
  const startChat = useCallback(async () => {
    try {
      const result = await startChatQuery();
      if (result.data) {
        setConversationId(result.data.conversationId);
        setProgress(result.data.progress);
        setIsComplete(result.data.isComplete);
        setNextQuestionKey(result.data.nextQuestionKey);

        // Add the initial assistant message if we're not resuming with existing messages
        if (!result.data.isComplete) {
          const initialMessage: OnboardingChatMessage = {
            id: "assistant-initial",
            role: "assistant",
            content: result.data.message,
            createdAt: new Date().toISOString(),
          };
          setMessages([initialMessage]);
        } else {
          // If already complete, show the completion message
          const completionMessage: OnboardingChatMessage = {
            id: "assistant-complete",
            role: "assistant",
            content: result.data.message,
            createdAt: new Date().toISOString(),
          };
          setMessages([completionMessage]);
        }
      }
    } catch (error) {
      console.error("Failed to start onboarding chat:", error);
    }
  }, [startChatQuery]);

  // Auto-start on mount
  useEffect(() => {
    if (autoStart) {
      startChat();
    }
  }, [autoStart, startChat]);

  // Send a message
  const sendMessage = useCallback(
    (message: string) => {
      if (!conversationId || isComplete || sendMessageMutation.isPending) {
        return;
      }

      // Add user message to history immediately (optimistic update)
      const userMessage: OnboardingChatMessage = {
        id: `user-${Date.now()}`,
        role: "user",
        content: message,
        createdAt: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMessage]);

      // Send to API
      sendMessageMutation.mutate({
        message,
        conversationId,
      });
    },
    [conversationId, isComplete, sendMessageMutation]
  );

  return {
    messages,
    progress,
    isComplete,
    isLoading: sendMessageMutation.isPending,
    isStarting,
    error: startError ?? sendMessageMutation.error ?? null,
    sendMessage,
    startChat,
    conversationId,
    nextQuestionKey,
    extractedData,
  };
}
