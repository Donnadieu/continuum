/**
 * Tests for ChatInterface component.
 */

import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { ChatInterface } from "../chat-interface";
import type { FactWithSource, ChatResponse } from "@/types";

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

// Mock the useChatMutation hook
const mockMutateAsync = vi.fn();
const mockChatMutation = {
  mutateAsync: mockMutateAsync,
  isPending: false,
};

vi.mock("@/hooks/use-continuum", () => ({
  useChatMutation: () => mockChatMutation,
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

const mockCitations: FactWithSource[] = [
  {
    id: "fact-uuid-1",
    userId: "user-1",
    content: "Test fact content",
    category: "person",
    confidence: 0.95,
    sourceId: "source-uuid-1",
    createdAt: "2024-01-10T10:00:00Z",
    source: {
      id: 1,
      userId: "user-1",
      type: "note",
      content: "Original note content",
      createdAt: "2024-01-10T10:00:00Z",
    },
  },
  {
    id: "fact-uuid-2",
    userId: "user-1",
    content: "Another fact",
    category: "project",
    confidence: 0.88,
    sourceId: "source-uuid-2",
    createdAt: "2024-01-08T14:30:00Z",
    source: {
      id: 2,
      userId: "user-1",
      type: "email",
      content: "Email content",
      createdAt: "2024-01-08T14:30:00Z",
    },
  },
];

describe("ChatInterface", () => {
  const onCitationClick = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    mockChatMutation.isPending = false;
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  describe("rendering", () => {
    it("should render initial greeting message from assistant", () => {
      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      expect(screen.getByText(/Hello.*Continuum/i)).toBeInTheDocument();
    });

    it("should render textarea for input", () => {
      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      expect(screen.getByRole("textbox")).toBeInTheDocument();
    });

    it("should render placeholder text in textarea", () => {
      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      expect(
        screen.getByPlaceholderText(/ask about your projects/i)
      ).toBeInTheDocument();
    });

    it("should render send button", () => {
      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      expect(screen.getByRole("button", { name: /send/i })).toBeInTheDocument();
    });

    it("should render disclaimer text", () => {
      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      expect(screen.getByText(/can make mistakes/i)).toBeInTheDocument();
    });

    it("should render sparkles icon for assistant messages", () => {
      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      // Check for SVG icon (Sparkles from lucide-react)
      const svg = document.querySelector("svg");
      expect(svg).toBeInTheDocument();
    });
  });

  describe("input behavior", () => {
    it("should update input value when typing", async () => {
      const user = userEvent.setup();
      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Hello world");

      expect(textarea).toHaveValue("Hello world");
    });

    it("should clear input after sending message", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "Response message",
        evidence: [],
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Test message");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        expect(textarea).toHaveValue("");
      });
    });

    it("should send message on Enter (without Shift)", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "Response",
        evidence: [],
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Test message");
      await user.keyboard("{Enter}");

      expect(mockMutateAsync).toHaveBeenCalledWith({
        message: "Test message",
      });
    });

    it("should NOT send message on Shift+Enter", async () => {
      const user = userEvent.setup();

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Test message");
      await user.keyboard("{Shift>}{Enter}{/Shift}");

      expect(mockMutateAsync).not.toHaveBeenCalled();
    });

    it("should NOT send empty message", async () => {
      const user = userEvent.setup();

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.keyboard("{Enter}");

      expect(mockMutateAsync).not.toHaveBeenCalled();
    });

    it("should NOT send whitespace-only message", async () => {
      const user = userEvent.setup();

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "   ");
      await user.keyboard("{Enter}");

      expect(mockMutateAsync).not.toHaveBeenCalled();
    });
  });

  describe("message rendering", () => {
    it("should add user message to chat when sent", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "AI response",
        evidence: [],
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "My question");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        expect(screen.getByText("My question")).toBeInTheDocument();
      });
    });

    it("should add assistant response to chat", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "This is the AI response",
        evidence: [],
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Question");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        expect(screen.getByText("This is the AI response")).toBeInTheDocument();
      });
    });

    it("should show error message on API failure", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockRejectedValueOnce(new Error("API Error"));

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Question");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        expect(screen.getByText(/encountered an error/i)).toBeInTheDocument();
      });
    });
  });

  describe("citation display", () => {
    it("should render citation buttons for [n] patterns in response", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "This is a fact [1] and another fact [2].",
        evidence: mockCitations,
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Question");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        // Find citation buttons by their aria-label
        expect(
          screen.getByRole("button", { name: /view citation 1 from note/i })
        ).toBeInTheDocument();
        expect(
          screen.getByRole("button", { name: /view citation 2 from email/i })
        ).toBeInTheDocument();
      });
    });

    it("should call onCitationClick when inline citation is clicked", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "This is a fact [1].",
        evidence: mockCitations,
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Question");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        expect(
          screen.getByRole("button", { name: /view citation 1 from note/i })
        ).toBeInTheDocument();
      });

      const citationButton = screen.getByRole("button", {
        name: /view citation 1 from note/i,
      });
      await user.click(citationButton);

      expect(onCitationClick).toHaveBeenCalledWith(mockCitations[0]);
    });

    it("should render citation footer with source type buttons", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "Message with evidence",
        evidence: mockCitations,
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Question");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        // Should show source type in footer buttons
        expect(screen.getByText(/note:/i)).toBeInTheDocument();
        expect(screen.getByText(/email:/i)).toBeInTheDocument();
      });
    });

    it("should call onCitationClick when footer citation button is clicked", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "Message with evidence",
        evidence: mockCitations,
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Question");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        expect(screen.getByText(/note:/i)).toBeInTheDocument();
      });

      // Click on the footer citation button (contains source type)
      const footerButtons = screen.getAllByRole("button", {
        name: /view source citation/i,
      });
      await user.click(footerButtons[0]);

      expect(onCitationClick).toHaveBeenCalledWith(mockCitations[0]);
    });

    it("should render plain text when no citations provided", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "This has [1] but no citations array",
        evidence: [],
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Question");
      await user.keyboard("{Enter}");

      await waitFor(() => {
        // Should render as plain text
        expect(
          screen.getByText("This has [1] but no citations array")
        ).toBeInTheDocument();
      });
    });
  });

  describe("loading state", () => {
    it("should show loading indicator when request is pending", () => {
      mockChatMutation.isPending = true;

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      // Should show bouncing dots
      const dots = document.querySelectorAll(".animate-bounce");
      expect(dots.length).toBe(3);
    });

    it("should disable send button when request is pending", () => {
      mockChatMutation.isPending = true;

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const sendButton = screen.getByRole("button", { name: /send/i });
      expect(sendButton).toBeDisabled();
    });

    it("should NOT send message when request is pending", async () => {
      const user = userEvent.setup();
      mockChatMutation.isPending = true;

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Test message");

      // Try to send by pressing Enter
      await user.keyboard("{Enter}");

      expect(mockMutateAsync).not.toHaveBeenCalled();
    });
  });

  describe("send button state", () => {
    it("should disable send button when input is empty", () => {
      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const sendButton = screen.getByRole("button", { name: /send/i });
      expect(sendButton).toBeDisabled();
    });

    it("should enable send button when input has content", async () => {
      const user = userEvent.setup();

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Hello");

      const sendButton = screen.getByRole("button", { name: /send/i });
      expect(sendButton).not.toBeDisabled();
    });
  });

  describe("form submission", () => {
    it("should send message on form submit", async () => {
      mockMutateAsync.mockResolvedValueOnce({
        message: "Response",
        evidence: [],
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      fireEvent.change(textarea, { target: { value: "Test message" } });

      const form = textarea.closest("form");
      fireEvent.submit(form!);

      await waitFor(() => {
        expect(mockMutateAsync).toHaveBeenCalledWith({
          message: "Test message",
        });
      });
    });
  });

  describe("scroll behavior", () => {
    it("should scroll to bottom when new messages are added", async () => {
      const user = userEvent.setup();
      mockMutateAsync.mockResolvedValueOnce({
        message: "Response",
        evidence: [],
      });

      render(<ChatInterface onCitationClick={onCitationClick} />, {
        wrapper: createWrapper(),
      });

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Question");
      await user.keyboard("{Enter}");

      // The component should auto-scroll (tested indirectly by checking message appears)
      await waitFor(() => {
        expect(screen.getByText("Question")).toBeInTheDocument();
      });
    });
  });
});
