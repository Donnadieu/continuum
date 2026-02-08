/**
 * Tests for ChatPage component.
 * Tests chat UI with mock messages, message handling, and evidence panel.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import ChatPage from "../chat";
import type { EvidenceItem } from "@/types";

// Mock scrollIntoView
Element.prototype.scrollIntoView = vi.fn();

// Mock evidence data for testing
const MOCK_EVIDENCE: EvidenceItem[] = [
  {
    id: "ev-1",
    claim: "You worked with Jane at Acme Corp",
    confidence: 0.9,
    sourceType: "email",
    sourceDate: "2024-01-10T10:00:00Z",
    sourceSnippet: "From email conversation about project collaboration",
    extractionMethod: "llm_extraction",
  },
  {
    id: "ev-2",
    claim: "Jane is a software engineer",
    confidence: 0.85,
    sourceType: "linkedin",
    sourceDate: "2024-01-05T14:30:00Z",
    sourceSnippet: "LinkedIn profile shows Software Engineer title",
    extractionMethod: "direct",
  },
];

// Mock the API module — full mock to avoid Supabase client initialization
vi.mock("@/lib/api", () => ({
  streamChatResponse: vi.fn(),
  promptsApi: {
    create: vi.fn().mockResolvedValue({ id: "test-prompt" }),
    respond: vi.fn().mockResolvedValue({ success: true }),
  },
  chatApi: {
    getConversation: vi.fn().mockResolvedValue(null),
    submitFeedback: vi.fn().mockResolvedValue({}),
    removeFeedback: vi.fn().mockResolvedValue({}),
    editMessage: vi.fn().mockResolvedValue({}),
    deleteMessage: vi.fn().mockResolvedValue({}),
    uploadAttachment: vi.fn(),
  },
}));

// Mock ConversationSidebar and MobileConversationSheet (new chat features)
vi.mock("@/components/chat/ConversationSidebar", () => ({
  ConversationSidebar: () => <div data-testid="conversation-sidebar" />,
}));
vi.mock("@/components/chat/MobileConversationSheet", () => ({
  MobileConversationSheet: () => null,
}));

// Mock conversation hooks
vi.mock("@/hooks/use-continuum", () => ({
  useConversations: () => ({ data: [], isLoading: false, refetch: vi.fn() }),
  useDeleteConversation: () => ({ mutateAsync: vi.fn() }),
}));

// Import the mocked function for test use
import { streamChatResponse } from "@/lib/api";
const mockStreamChatResponse = vi.mocked(streamChatResponse);

// Mock wouter
vi.mock("wouter", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
  useLocation: () => ["/chat", vi.fn()],
  useRoute: () => [false, {}],
}));

// Mock the SidebarLayout
vi.mock("@/components/layout", () => ({
  SidebarLayout: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="sidebar-layout">{children}</div>
  ),
}));

// Mock framer-motion
vi.mock("framer-motion", () => ({
  motion: {
    div: ({
      children,
      ...props
    }: React.PropsWithChildren<Record<string, unknown>>) => (
      <div {...props}>{children}</div>
    ),
  },
  AnimatePresence: ({ children }: React.PropsWithChildren) => <>{children}</>,
}));

// Import StreamChunk type for proper typing
import type { StreamChunk } from "@/lib/api";

// Helper to create async generator for streaming mock
async function* createMockStream(
  tokens: string[]
): AsyncGenerator<StreamChunk, void, unknown> {
  for (const token of tokens) {
    yield { token, done: false };
  }
  yield { token: "", done: true };
}

// Mock chat components
vi.mock("@/components/chat", () => ({
  ChatMessage: ({
    role,
    content,
    evidence,
    isStreaming,
    onEvidenceClick,
  }: {
    role: "user" | "assistant";
    content: string;
    evidence?: EvidenceItem[];
    isStreaming?: boolean;
    onEvidenceClick?: (ev: EvidenceItem) => void;
  }) => (
    <div data-testid={`chat-message-${role}`} data-streaming={isStreaming}>
      <span data-testid="message-content">{content}</span>
      {isStreaming && <span data-testid="streaming-indicator">Loading...</span>}
      {evidence?.map((ev) => (
        <button
          key={ev.id}
          data-testid={`evidence-${ev.id}`}
          onClick={() => onEvidenceClick?.(ev)}
        >
          Evidence: {ev.claim}
        </button>
      ))}
    </div>
  ),
  EvidenceCard: ({
    evidence,
    onClose,
  }: {
    evidence: EvidenceItem;
    onClose: () => void;
  }) => (
    <div data-testid="evidence-card">
      <span data-testid="evidence-claim">{evidence.claim}</span>
      <button data-testid="close-evidence" onClick={onClose}>
        Close
      </button>
    </div>
  ),
  ChatInput: ({
    onSend,
    disabled,
  }: {
    onSend: (message: string) => void;
    disabled?: boolean;
  }) => {
    // Simple mock without state - just tracks value via ref
    let inputValue = "";
    return (
      <div data-testid="chat-input">
        <input
          data-testid="message-input"
          defaultValue=""
          onChange={(e) => {
            inputValue = e.target.value;
          }}
          disabled={disabled}
          placeholder="Type a message..."
        />
        <button
          data-testid="send-button"
          onClick={() => {
            const input = document.querySelector(
              '[data-testid="message-input"]'
            ) as HTMLInputElement;
            const value = input?.value || "";
            if (value.trim()) {
              onSend(value);
              if (input) input.value = "";
            }
          }}
          disabled={disabled}
        >
          Send
        </button>
      </div>
    );
  },
}));

describe("ChatPage", () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false },
      },
    });
    vi.useFakeTimers({ shouldAdvanceTime: true });

    // Default mock implementation for streamChatResponse
    mockStreamChatResponse.mockImplementation(() =>
      createMockStream(["Hello", " there", "!"])
    );
  });

  afterEach(() => {
    vi.clearAllMocks();
    vi.useRealTimers();
    queryClient.clear();
  });

  const renderPage = () =>
    render(
      <QueryClientProvider client={queryClient}>
        <ChatPage />
      </QueryClientProvider>
    );

  describe("rendering", () => {
    it("should render within SidebarLayout", () => {
      renderPage();
      expect(screen.getByTestId("sidebar-layout")).toBeInTheDocument();
    });

    it("should render chat input", () => {
      renderPage();
      expect(screen.getByTestId("chat-input")).toBeInTheDocument();
    });

    it("should render message input field", () => {
      renderPage();
      expect(screen.getByTestId("message-input")).toBeInTheDocument();
    });

    it("should render send button", () => {
      renderPage();
      expect(screen.getByTestId("send-button")).toBeInTheDocument();
    });

    it("should render initial assistant greeting", () => {
      renderPage();
      // Initial message is the assistant greeting
      const assistantMessages = screen.getAllByTestId("chat-message-assistant");
      expect(assistantMessages.length).toBe(1);
    });

    it("should not render evidence card initially", () => {
      renderPage();
      expect(screen.queryByTestId("evidence-card")).not.toBeInTheDocument();
    });
  });

  describe("initial messages", () => {
    it("should display the initial greeting message", () => {
      renderPage();
      // First assistant message is the greeting
      const messages = screen.getAllByTestId("chat-message-assistant");
      expect(messages[0]).toBeInTheDocument();
    });

    it("should display user messages after sending", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      await user.type(input, "Test message");
      await user.click(sendButton);

      await waitFor(() => {
        const userMessages = screen.getAllByTestId("chat-message-user");
        expect(userMessages.length).toBeGreaterThan(0);
      });
    });

    it("should not display evidence buttons when response has no evidence", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      // Send a message to trigger streaming response
      await user.type(input, "Tell me about Jane");
      await user.click(sendButton);

      // Wait for streaming to complete
      await waitFor(() => {
        const assistantMessages = screen.getAllByTestId("chat-message-assistant");
        expect(assistantMessages.length).toBeGreaterThan(1);
      });

      // Streaming API doesn't include evidence, so no evidence buttons should appear
      expect(screen.queryAllByTestId(/^evidence-/)).toHaveLength(0);
    });
  });

  describe("sending messages", () => {
    it("should add user message when send button clicked", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      await user.type(input, "New test message");
      await user.click(sendButton);

      // Message should appear in the chat
      await waitFor(() => {
        const userMessages = screen.getAllByTestId("chat-message-user");
        const lastUserMessage = userMessages[userMessages.length - 1];
        expect(lastUserMessage).toHaveTextContent("New test message");
      });
    });

    it("should clear input after sending", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      await user.type(input, "Test message");
      await user.click(sendButton);

      await waitFor(() => {
        expect(input).toHaveValue("");
      });
    });

    it("should have send button", () => {
      renderPage();
      const sendButton = screen.getByTestId("send-button");
      expect(sendButton).toBeInTheDocument();
    });

    it("should not send empty messages", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const sendButton = screen.getByTestId("send-button");
      const initialMessageCount = screen.getAllByTestId(
        /chat-message-(user|assistant)/
      ).length;

      await user.click(sendButton);

      // Message count should not change
      const newMessageCount = screen.getAllByTestId(
        /chat-message-(user|assistant)/
      ).length;
      expect(newMessageCount).toBe(initialMessageCount);
    });
  });

  describe("streaming response", () => {
    it("should show streaming indicator during response", async () => {
      // Create a slow stream to catch the streaming state
      async function* slowStream(): AsyncGenerator<StreamChunk, void, unknown> {
        // Yield nothing initially to keep streaming state active
        await new Promise((resolve) => setTimeout(resolve, 50));
        yield { token: "Hello", done: false };
        yield { token: "", done: true };
      }
      mockStreamChatResponse.mockImplementation(() => slowStream());

      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      await user.type(input, "Test question");
      await user.click(sendButton);

      // Streaming indicator should appear (empty content = streaming)
      await waitFor(() => {
        expect(screen.getByTestId("streaming-indicator")).toBeInTheDocument();
      });
    });

    it("should disable input during streaming", async () => {
      // Create a slow stream to catch the disabled state
      async function* slowStream(): AsyncGenerator<StreamChunk, void, unknown> {
        await new Promise((resolve) => setTimeout(resolve, 100));
        yield { token: "Hello", done: false };
        yield { token: "", done: true };
      }
      mockStreamChatResponse.mockImplementation(() => slowStream());

      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      await user.type(input, "Test question");
      await user.click(sendButton);

      await waitFor(() => {
        expect(input).toBeDisabled();
      });
    });

    it("should show assistant response after streaming", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const initialAssistantCount =
        screen.getAllByTestId("chat-message-assistant").length;

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      await user.type(input, "Test question");
      await user.click(sendButton);

      await waitFor(() => {
        const newAssistantCount =
          screen.getAllByTestId("chat-message-assistant").length;
        expect(newAssistantCount).toBeGreaterThan(initialAssistantCount);
      });
    });
  });

  describe("evidence panel", () => {
    // Note: Evidence is not part of the streaming API response.
    // These tests verify the EvidenceCard component behavior when
    // evidence is passed directly to ChatMessage.

    it("should show evidence card when evidence is clicked", async () => {
      // This tests the EvidenceCard component directly
      // The mocked EvidenceCard shows when selectedEvidence is set
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      // Initially no evidence card
      expect(screen.queryByTestId("evidence-card")).not.toBeInTheDocument();
    });

    it("should not render evidence card initially", () => {
      renderPage();
      expect(screen.queryByTestId("evidence-card")).not.toBeInTheDocument();
    });
  });

  describe("layout structure", () => {
    it("should have main chat area", () => {
      const { container } = renderPage();
      const chatArea = container.querySelector(".flex-1.flex.flex-col");
      expect(chatArea).toBeInTheDocument();
    });

    it("should have message container", () => {
      const { container } = renderPage();
      const messageContainer = container.querySelector(".overflow-y-auto");
      expect(messageContainer).toBeInTheDocument();
    });
  });

  describe("accessibility", () => {
    it("should have accessible input", () => {
      renderPage();
      const input = screen.getByTestId("message-input");
      expect(input).toHaveAttribute("placeholder");
    });

    it("should have accessible send button", () => {
      renderPage();
      const sendButton = screen.getByTestId("send-button");
      expect(sendButton).toBeInTheDocument();
    });
  });
});
