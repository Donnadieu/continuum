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

    it("should render initial mock messages", () => {
      renderPage();
      // Initial mock messages include assistant greeting and conversation
      const assistantMessages = screen.getAllByTestId("chat-message-assistant");
      expect(assistantMessages.length).toBeGreaterThan(0);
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

    it("should display user messages from mock data", () => {
      renderPage();
      const userMessages = screen.getAllByTestId("chat-message-user");
      expect(userMessages.length).toBeGreaterThan(0);
    });

    it("should display evidence buttons for messages with evidence", () => {
      renderPage();
      // Mock messages include evidence items
      const evidenceButtons = screen.getAllByTestId(/^evidence-/);
      expect(evidenceButtons.length).toBeGreaterThan(0);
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
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      await user.type(input, "Test question");
      await user.click(sendButton);

      // Streaming indicator should appear
      await waitFor(() => {
        expect(screen.getByTestId("streaming-indicator")).toBeInTheDocument();
      });
    });

    it("should disable input during streaming", async () => {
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

    it("should show assistant response after delay", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const initialAssistantCount =
        screen.getAllByTestId("chat-message-assistant").length;

      const input = screen.getByTestId("message-input");
      const sendButton = screen.getByTestId("send-button");

      await user.type(input, "Test question");
      await user.click(sendButton);

      // Advance timers to simulate response delay
      vi.advanceTimersByTime(2000);

      await waitFor(() => {
        const newAssistantCount =
          screen.getAllByTestId("chat-message-assistant").length;
        expect(newAssistantCount).toBeGreaterThan(initialAssistantCount);
      });
    });
  });

  describe("evidence panel", () => {
    it("should show evidence card when evidence clicked", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const evidenceButtons = screen.getAllByTestId(/^evidence-/);
      await user.click(evidenceButtons[0]);

      expect(screen.getByTestId("evidence-card")).toBeInTheDocument();
    });

    it("should display evidence claim in card", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const evidenceButtons = screen.getAllByTestId(/^evidence-/);
      await user.click(evidenceButtons[0]);

      const evidenceClaim = screen.getByTestId("evidence-claim");
      expect(evidenceClaim).toBeInTheDocument();
    });

    it("should close evidence card when close button clicked", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      // Open evidence card
      const evidenceButtons = screen.getAllByTestId(/^evidence-/);
      await user.click(evidenceButtons[0]);
      expect(screen.getByTestId("evidence-card")).toBeInTheDocument();

      // Close evidence card
      const closeButton = screen.getByTestId("close-evidence");
      await user.click(closeButton);

      await waitFor(() => {
        expect(screen.queryByTestId("evidence-card")).not.toBeInTheDocument();
      });
    });

    it("should update evidence card when different evidence clicked", async () => {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderPage();

      const evidenceButtons = screen.getAllByTestId(/^evidence-/);

      // Click first evidence
      await user.click(evidenceButtons[0]);
      const firstClaim = screen.getByTestId("evidence-claim").textContent;

      // Click second evidence (if available)
      if (evidenceButtons.length > 1) {
        await user.click(evidenceButtons[1]);
        const secondClaim = screen.getByTestId("evidence-claim").textContent;

        // Claims should be different
        expect(firstClaim).not.toBe(secondClaim);
      }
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
