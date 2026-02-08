/**
 * Tests for ChatInput component.
 */

import "@testing-library/jest-dom";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

// Mock speech recognition hook (used by ChatInput for voice input)
vi.mock("@/hooks/useSpeechRecognition", () => ({
  useSpeechRecognition: () => ({
    isListening: false,
    isSupported: false,
    transcript: "",
    startListening: vi.fn(),
    stopListening: vi.fn(),
    resetTranscript: vi.fn(),
    error: null,
  }),
}));

// Mock API module (used by ChatInput for attachment upload)
vi.mock("@/lib/api", () => ({
  chatApi: { uploadAttachment: vi.fn() },
}));

// Mock tooltip components (require TooltipProvider ancestor in real app)
vi.mock("@/components/ui/tooltip", () => ({
  Tooltip: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  TooltipTrigger: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => <span {...props}>{children}</span>,
  TooltipContent: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
}));

import { ChatInput } from "./ChatInput";

describe("ChatInput", () => {
  describe("rendering", () => {
    it("should render textarea with default placeholder", () => {
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      expect(
        screen.getByPlaceholderText(/ask about your projects/i)
      ).toBeInTheDocument();
    });

    it("should render with custom placeholder", () => {
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} placeholder="Custom placeholder" />);

      expect(screen.getByPlaceholderText("Custom placeholder")).toBeInTheDocument();
    });

    it("should render send button", () => {
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      // There are 3 buttons: attachment, mic, and send (submit)
      const buttons = screen.getAllByRole("button");
      expect(buttons.length).toBe(3);
      // Send button is type="submit"
      const sendButton = buttons.find((btn) => btn.getAttribute("type") === "submit");
      expect(sendButton).toBeInTheDocument();
    });

    it("should render disclaimer text", () => {
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      expect(screen.getByText(/can make mistakes/i)).toBeInTheDocument();
    });
  });

  describe("input behavior", () => {
    it("should update input value when typing", async () => {
      const user = userEvent.setup();
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Hello world");

      expect(textarea).toHaveValue("Hello world");
    });

    it("should clear input after sending", async () => {
      const user = userEvent.setup();
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Test message");

      // Submit the form
      const form = textarea.closest("form");
      fireEvent.submit(form!);

      expect(textarea).toHaveValue("");
    });
  });

  describe("send functionality", () => {
    it("should call onSend with trimmed message on form submit", async () => {
      const user = userEvent.setup();
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "  Hello world  ");

      const form = textarea.closest("form");
      fireEvent.submit(form!);

      expect(onSend).toHaveBeenCalledWith("Hello world", undefined);
    });

    it("should call onSend when Enter is pressed (without Shift)", async () => {
      const user = userEvent.setup();
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Test message");
      await user.keyboard("{Enter}");

      expect(onSend).toHaveBeenCalledWith("Test message", undefined);
    });

    it("should NOT call onSend when Shift+Enter is pressed", async () => {
      const user = userEvent.setup();
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Test message");
      await user.keyboard("{Shift>}{Enter}{/Shift}");

      expect(onSend).not.toHaveBeenCalled();
    });

    it("should NOT call onSend with empty message", async () => {
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const textarea = screen.getByRole("textbox");
      const form = textarea.closest("form");
      fireEvent.submit(form!);

      expect(onSend).not.toHaveBeenCalled();
    });

    it("should NOT call onSend with whitespace-only message", async () => {
      const user = userEvent.setup();
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "   ");

      const form = textarea.closest("form");
      fireEvent.submit(form!);

      expect(onSend).not.toHaveBeenCalled();
    });
  });

  describe("disabled state", () => {
    it("should disable textarea when disabled prop is true", () => {
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} disabled={true} />);

      expect(screen.getByRole("textbox")).toBeDisabled();
    });

    it("should disable send button when disabled prop is true", () => {
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} disabled={true} />);

      const buttons = screen.getAllByRole("button");
      const sendButton = buttons[buttons.length - 1]; // Last button is send
      expect(sendButton).toBeDisabled();
    });

    it("should NOT call onSend when disabled", async () => {
      const user = userEvent.setup();
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} disabled={true} />);

      const textarea = screen.getByRole("textbox");
      // Can't type in disabled textarea, but test the submit anyway
      const form = textarea.closest("form");
      fireEvent.submit(form!);

      expect(onSend).not.toHaveBeenCalled();
    });
  });

  describe("send button state", () => {
    it("should disable send button when input is empty", () => {
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const buttons = screen.getAllByRole("button");
      const sendButton = buttons[buttons.length - 1];
      expect(sendButton).toBeDisabled();
    });

    it("should enable send button when input has content", async () => {
      const user = userEvent.setup();
      const onSend = vi.fn();
      render(<ChatInput onSend={onSend} />);

      const textarea = screen.getByRole("textbox");
      await user.type(textarea, "Hello");

      const buttons = screen.getAllByRole("button");
      const sendButton = buttons[buttons.length - 1];
      expect(sendButton).not.toBeDisabled();
    });
  });
});
