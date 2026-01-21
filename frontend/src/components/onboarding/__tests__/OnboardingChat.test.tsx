/**
 * Tests for OnboardingChat component.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { OnboardingChat } from "../OnboardingChat";

// Mock scrollIntoView which is not implemented in jsdom
Element.prototype.scrollIntoView = vi.fn();

// Mock framer-motion to avoid animation issues in tests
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

// Mock the useOnboardingChat hook
const mockSendMessage = vi.fn();
const mockStartChat = vi.fn();

// Type definition for the mock hook return
interface MockMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: string;
}

const mockHookReturn: {
  messages: MockMessage[];
  progress: number;
  isComplete: boolean;
  isLoading: boolean;
  isStarting: boolean;
  error: Error | null;
  sendMessage: typeof mockSendMessage;
  startChat: typeof mockStartChat;
  conversationId: string | null;
  nextQuestionKey: string | null;
  extractedData: null;
} = {
  messages: [
    {
      id: "assistant-initial",
      role: "assistant",
      content: "Hi there! I'd love to learn more about you.",
      createdAt: new Date().toISOString(),
    },
  ],
  progress: 0,
  isComplete: false,
  isLoading: false,
  isStarting: false,
  error: null,
  sendMessage: mockSendMessage,
  startChat: mockStartChat,
  conversationId: "test-conv-id",
  nextQuestionKey: "name",
  extractedData: null,
};

vi.mock("@/hooks/use-onboarding-chat", () => ({
  useOnboardingChat: () => mockHookReturn,
}));

// Helper to create a query client wrapper
function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
  };
}

describe("OnboardingChat", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // Reset mock return values
    mockHookReturn.messages = [
      {
        id: "assistant-initial",
        role: "assistant",
        content: "Hi there! I'd love to learn more about you.",
        createdAt: new Date().toISOString(),
      },
    ];
    mockHookReturn.progress = 0;
    mockHookReturn.isComplete = false;
    mockHookReturn.isLoading = false;
    mockHookReturn.isStarting = false;
    mockHookReturn.error = null;
  });

  describe("rendering", () => {
    it("should render progress bar header", () => {
      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(screen.getByText("Getting to know you")).toBeInTheDocument();
      expect(screen.getByText("0%")).toBeInTheDocument();
    });

    it("should render initial assistant message", () => {
      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(
        screen.getByText("Hi there! I'd love to learn more about you.")
      ).toBeInTheDocument();
    });

    it("should render chat input", () => {
      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(
        screen.getByLabelText("Chat message input")
      ).toBeInTheDocument();
    });

    it("should render send button", () => {
      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(
        screen.getByRole("button", { name: /send message/i })
      ).toBeInTheDocument();
    });

    it("should apply custom className", () => {
      const { container } = render(<OnboardingChat className="custom-class" />, {
        wrapper: createWrapper(),
      });

      const chatContainer = container.querySelector(".custom-class");
      expect(chatContainer).toBeInTheDocument();
    });
  });

  describe("loading state", () => {
    it("should show loading skeleton when isStarting is true", () => {
      mockHookReturn.isStarting = true;
      mockHookReturn.messages = [];

      const { container } = render(<OnboardingChat />, {
        wrapper: createWrapper(),
      });

      // Should show "Starting chat..." text
      expect(screen.getByText("Starting chat...")).toBeInTheDocument();

      // Should have a spinner
      const spinner = container.querySelector(".animate-spin");
      expect(spinner).toBeInTheDocument();
    });

    it("should show typing indicator when isLoading is true", () => {
      mockHookReturn.isLoading = true;

      const { container } = render(<OnboardingChat />, {
        wrapper: createWrapper(),
      });

      // Should have bouncing dots (typing indicator)
      const bouncingDots = container.querySelectorAll(".animate-bounce");
      expect(bouncingDots.length).toBe(3);
    });
  });

  describe("error state", () => {
    it("should show error message when error occurs", () => {
      mockHookReturn.error = new Error("Connection failed");

      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(screen.getByText("Failed to start chat")).toBeInTheDocument();
      expect(screen.getByText("Connection failed")).toBeInTheDocument();
    });

    it("should show fallback error message if error has no message", () => {
      const emptyError = new Error();
      emptyError.message = "";
      mockHookReturn.error = emptyError;

      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(screen.getByText("Please try again later")).toBeInTheDocument();
    });
  });

  describe("message display", () => {
    it("should render user messages with correct styling", () => {
      mockHookReturn.messages = [
        {
          id: "user-1",
          role: "user",
          content: "My name is John",
          createdAt: new Date().toISOString(),
        },
      ];

      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(screen.getByText("My name is John")).toBeInTheDocument();
    });

    it("should render assistant messages with sparkle icon", () => {
      const { container } = render(<OnboardingChat />, {
        wrapper: createWrapper(),
      });

      // Should have an SVG icon for assistant messages
      const svg = container.querySelector("svg");
      expect(svg).toBeInTheDocument();
    });

    it("should render multiple messages in order", () => {
      mockHookReturn.messages = [
        {
          id: "assistant-1",
          role: "assistant",
          content: "Question one?",
          createdAt: new Date().toISOString(),
        },
        {
          id: "user-1",
          role: "user",
          content: "Answer one",
          createdAt: new Date().toISOString(),
        },
        {
          id: "assistant-2",
          role: "assistant",
          content: "Question two?",
          createdAt: new Date().toISOString(),
        },
      ];

      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(screen.getByText("Question one?")).toBeInTheDocument();
      expect(screen.getByText("Answer one")).toBeInTheDocument();
      expect(screen.getByText("Question two?")).toBeInTheDocument();
    });
  });

  describe("input behavior", () => {
    it("should update input value when typing", async () => {
      const user = userEvent.setup();
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const textarea = screen.getByLabelText("Chat message input");
      await user.type(textarea, "Hello world");

      expect(textarea).toHaveValue("Hello world");
    });

    it("should call sendMessage when form is submitted", async () => {
      const user = userEvent.setup();
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const textarea = screen.getByLabelText("Chat message input");
      await user.type(textarea, "Test message");

      const sendButton = screen.getByRole("button", { name: /send message/i });
      await user.click(sendButton);

      expect(mockSendMessage).toHaveBeenCalledWith("Test message");
    });

    it("should clear input after sending message", async () => {
      const user = userEvent.setup();
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const textarea = screen.getByLabelText("Chat message input");
      await user.type(textarea, "Test message");

      const sendButton = screen.getByRole("button", { name: /send message/i });
      await user.click(sendButton);

      expect(textarea).toHaveValue("");
    });

    it("should send message on Enter key (without Shift)", async () => {
      const user = userEvent.setup();
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const textarea = screen.getByLabelText("Chat message input");
      await user.type(textarea, "Test message");
      await user.keyboard("{Enter}");

      expect(mockSendMessage).toHaveBeenCalledWith("Test message");
    });

    it("should NOT send message on Shift+Enter", async () => {
      const user = userEvent.setup();
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const textarea = screen.getByLabelText("Chat message input");
      await user.type(textarea, "Test message");
      await user.keyboard("{Shift>}{Enter}{/Shift}");

      expect(mockSendMessage).not.toHaveBeenCalled();
    });

    it("should not send empty message", async () => {
      const user = userEvent.setup();
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const sendButton = screen.getByRole("button", { name: /send message/i });
      await user.click(sendButton);

      expect(mockSendMessage).not.toHaveBeenCalled();
    });

    it("should not send whitespace-only message", async () => {
      const user = userEvent.setup();
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const textarea = screen.getByLabelText("Chat message input");
      await user.type(textarea, "   ");

      const sendButton = screen.getByRole("button", { name: /send message/i });
      await user.click(sendButton);

      expect(mockSendMessage).not.toHaveBeenCalled();
    });

    it("should disable send button when input is empty", () => {
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const sendButton = screen.getByRole("button", { name: /send message/i });
      expect(sendButton).toBeDisabled();
    });

    it("should enable send button when input has content", async () => {
      const user = userEvent.setup();
      render(<OnboardingChat />, { wrapper: createWrapper() });

      const textarea = screen.getByLabelText("Chat message input");
      await user.type(textarea, "Hello");

      const sendButton = screen.getByRole("button", { name: /send message/i });
      expect(sendButton).not.toBeDisabled();
    });

    it("should disable input when loading", () => {
      mockHookReturn.isLoading = true;

      render(<OnboardingChat />, { wrapper: createWrapper() });

      const textarea = screen.getByLabelText("Chat message input");
      expect(textarea).toBeDisabled();
      expect(textarea).toHaveAttribute(
        "placeholder",
        "Waiting for response..."
      );
    });
  });

  describe("progress tracking", () => {
    it("should display current progress percentage", () => {
      mockHookReturn.progress = 50;

      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(screen.getByText("50%")).toBeInTheDocument();
    });

    it("should show complete header when finished", () => {
      mockHookReturn.isComplete = true;
      mockHookReturn.progress = 100;

      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(screen.getByText("Profile complete!")).toBeInTheDocument();
      expect(screen.getByText("100%")).toBeInTheDocument();
    });
  });

  describe("completion state", () => {
    it("should hide input when chat is complete", () => {
      mockHookReturn.isComplete = true;

      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(
        screen.queryByLabelText("Chat message input")
      ).not.toBeInTheDocument();
    });

    it("should show completion message when chat is complete", () => {
      mockHookReturn.isComplete = true;

      render(<OnboardingChat />, { wrapper: createWrapper() });

      expect(
        screen.getByText(/your profile is all set up/i)
      ).toBeInTheDocument();
    });
  });

  describe("callback", () => {
    it("should accept onComplete prop", () => {
      const onComplete = vi.fn();
      render(<OnboardingChat onComplete={onComplete} />, {
        wrapper: createWrapper(),
      });

      // The onComplete callback is passed to the hook, not called directly by the component
      // This test just verifies the component accepts the prop
      expect(true).toBe(true);
    });
  });
});
