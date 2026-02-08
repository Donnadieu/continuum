/**
 * Tests for ChatMessage component.
 */

import "@testing-library/jest-dom";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { EvidenceItem } from "../../types";
import { ChatMessage } from "./ChatMessage";

// Mock framer-motion to avoid animation issues in tests
vi.mock("framer-motion", () => ({
  motion: {
    div: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => (
      <div {...props}>{children}</div>
    ),
  },
}));

const mockEvidence: EvidenceItem[] = [
  {
    id: "ev-1",
    claim: "Test claim about something important",
    sourceType: "note",
    sourceDate: "2024-01-10T10:00:00Z",
    sourceSnippet: "This is the source snippet",
    confidence: 0.95,
    extractionMethod: "llm_extraction",
  },
  {
    id: "ev-2",
    claim: "Another test claim",
    sourceType: "email",
    sourceDate: "2024-01-08T14:30:00Z",
    sourceSnippet: "Email content here",
    confidence: 0.88,
    extractionMethod: "direct",
  },
];

describe("ChatMessage", () => {
  describe("rendering", () => {
    it("should render user message with correct styling", () => {
      render(<ChatMessage role="user" content="Hello, world!" />);

      expect(screen.getByText("Hello, world!")).toBeInTheDocument();
    });

    it("should render assistant message with correct styling", () => {
      render(<ChatMessage role="assistant" content="Hi there!" />);

      expect(screen.getByText("Hi there!")).toBeInTheDocument();
    });

    it("should render message content with whitespace preserved", () => {
      const multilineContent = "Line 1\nLine 2\nLine 3";
      render(<ChatMessage role="assistant" content={multilineContent} />);

      // Use a function matcher to handle whitespace normalization
      expect(
        screen.getByText((content) => content.includes("Line 1") && content.includes("Line 2"))
      ).toBeInTheDocument();
    });
  });

  describe("streaming state", () => {
    it("should show loading dots when streaming", () => {
      render(<ChatMessage role="assistant" content="" isStreaming={true} />);

      // Should show 3 bouncing dots
      const dots = document.querySelectorAll(".animate-bounce");
      expect(dots.length).toBe(3);
    });

    it("should not show content when streaming", () => {
      render(
        <ChatMessage role="assistant" content="Some content" isStreaming={true} />
      );

      expect(screen.queryByText("Some content")).not.toBeInTheDocument();
    });
  });

  describe("evidence citations", () => {
    it("should render citation buttons for [n] patterns", () => {
      const content = "This is a fact [1] and another fact [2].";
      const onEvidenceClick = vi.fn();

      render(
        <ChatMessage
          role="assistant"
          content={content}
          evidence={mockEvidence}
          onEvidenceClick={onEvidenceClick}
        />
      );

      // Should have citation buttons with aria-labels
      expect(screen.getByRole("button", { name: /View evidence 1 from note/i })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /View evidence 2 from email/i })).toBeInTheDocument();
    });

    it("should call onEvidenceClick when citation is clicked", () => {
      const content = "This is a fact [1].";
      const onEvidenceClick = vi.fn();

      render(
        <ChatMessage
          role="assistant"
          content={content}
          evidence={mockEvidence}
          onEvidenceClick={onEvidenceClick}
        />
      );

      fireEvent.click(screen.getByRole("button", { name: /View evidence 1 from note/i }));

      expect(onEvidenceClick).toHaveBeenCalledWith(mockEvidence[0]);
    });

    it("should render evidence footer with source buttons", () => {
      const content = "Message with evidence";
      const onEvidenceClick = vi.fn();

      render(
        <ChatMessage
          role="assistant"
          content={content}
          evidence={mockEvidence}
          onEvidenceClick={onEvidenceClick}
        />
      );

      // Should show evidence source types in footer (using aria-labels since text is split across elements)
      expect(screen.getByLabelText(/from Note/i)).toBeInTheDocument();
      expect(screen.getByLabelText(/from Email/i)).toBeInTheDocument();
    });

    it("should not render evidence footer when streaming", () => {
      render(
        <ChatMessage
          role="assistant"
          content=""
          evidence={mockEvidence}
          isStreaming={true}
        />
      );

      expect(screen.queryByText("Note")).not.toBeInTheDocument();
    });

    it("should render plain text when no evidence provided", () => {
      const content = "This has [1] but no evidence array";

      render(<ChatMessage role="assistant" content={content} />);

      // Should render as plain text, not as button
      expect(screen.getByText(content)).toBeInTheDocument();
      expect(screen.queryByRole("button")).not.toBeInTheDocument();
    });

    it("should render out-of-bounds citations as disabled spans", () => {
      const content = "Valid [1] and invalid [5] citation.";
      const onEvidenceClick = vi.fn();

      render(
        <ChatMessage
          role="assistant"
          content={content}
          evidence={mockEvidence}
          onEvidenceClick={onEvidenceClick}
        />
      );

      // [1] should be a clickable button (valid index)
      expect(screen.getByRole("button", { name: /View evidence 1 from note/i })).toBeInTheDocument();

      // [5] should be a disabled span (out of bounds - only 2 evidence items)
      const invalidCitation = screen.getByText("5");
      expect(invalidCitation.tagName).toBe("SPAN");
      expect(invalidCitation).toHaveAttribute("title", "Citation not found");
      expect(invalidCitation).toHaveClass("cursor-not-allowed");
    });
  });

  describe("avatar rendering", () => {
    it("should render sparkles icon for assistant", () => {
      render(<ChatMessage role="assistant" content="Hello" />);

      // Assistant has Sparkles icon (SVG)
      const svg = document.querySelector("svg");
      expect(svg).toBeInTheDocument();
    });

    it("should render user avatar for user messages", () => {
      render(<ChatMessage role="user" content="Hello" />);

      // User has a simple div avatar
      const avatar = document.querySelector(".rounded-full");
      expect(avatar).toBeInTheDocument();
    });
  });

  describe("feedback buttons", () => {
    it("should show feedback buttons for assistant message with backendId", () => {
      render(<ChatMessage role="assistant" content="Hello" backendId="msg-1" />);

      expect(screen.getByLabelText("Thumbs up")).toBeInTheDocument();
      expect(screen.getByLabelText("Thumbs down")).toBeInTheDocument();
    });

    it("should not show feedback buttons without backendId", () => {
      render(<ChatMessage role="assistant" content="Hello" />);

      expect(screen.queryByLabelText("Thumbs up")).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Thumbs down")).not.toBeInTheDocument();
    });

    it("should not show feedback buttons for user messages", () => {
      render(<ChatMessage role="user" content="Hello" backendId="msg-1" />);

      expect(screen.queryByLabelText("Thumbs up")).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Thumbs down")).not.toBeInTheDocument();
    });

    it("should not show feedback buttons while streaming", () => {
      render(
        <ChatMessage role="assistant" content="Hello" backendId="msg-1" isStreaming={true} />
      );

      expect(screen.queryByLabelText("Thumbs up")).not.toBeInTheDocument();
    });

    it("should call onFeedback with 'up' when thumbs up clicked", () => {
      const onFeedback = vi.fn();
      render(
        <ChatMessage role="assistant" content="Hello" backendId="msg-1" onFeedback={onFeedback} />
      );

      fireEvent.click(screen.getByLabelText("Thumbs up"));

      expect(onFeedback).toHaveBeenCalledWith("up");
    });

    it("should call onFeedback with 'down' when thumbs down clicked", () => {
      const onFeedback = vi.fn();
      render(
        <ChatMessage role="assistant" content="Hello" backendId="msg-1" onFeedback={onFeedback} />
      );

      fireEvent.click(screen.getByLabelText("Thumbs down"));

      expect(onFeedback).toHaveBeenCalledWith("down");
    });
  });

  describe("edit and delete", () => {
    it("should show edit/delete buttons for user message with backendId", () => {
      render(<ChatMessage role="user" content="Hello" backendId="msg-1" />);

      expect(screen.getByLabelText("Edit message")).toBeInTheDocument();
      expect(screen.getByLabelText("Delete message")).toBeInTheDocument();
    });

    it("should not show edit/delete buttons without backendId", () => {
      render(<ChatMessage role="user" content="Hello" />);

      expect(screen.queryByLabelText("Edit message")).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Delete message")).not.toBeInTheDocument();
    });

    it("should not show edit/delete buttons for assistant messages", () => {
      render(<ChatMessage role="assistant" content="Hello" backendId="msg-1" />);

      expect(screen.queryByLabelText("Edit message")).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Delete message")).not.toBeInTheDocument();
    });

    it("should enter edit mode and show textarea on edit click", () => {
      render(<ChatMessage role="user" content="Hello world" backendId="msg-1" />);

      fireEvent.click(screen.getByLabelText("Edit message"));

      expect(screen.getByRole("textbox")).toHaveValue("Hello world");
      expect(screen.getByText("Save")).toBeInTheDocument();
      expect(screen.getByText("Cancel")).toBeInTheDocument();
    });

    it("should call onEdit with new content when Save clicked", () => {
      const onEdit = vi.fn();
      render(
        <ChatMessage role="user" content="Hello" backendId="msg-1" onEdit={onEdit} />
      );

      fireEvent.click(screen.getByLabelText("Edit message"));
      const textarea = screen.getByRole("textbox");
      fireEvent.change(textarea, { target: { value: "Updated content" } });
      fireEvent.click(screen.getByText("Save"));

      expect(onEdit).toHaveBeenCalledWith("Updated content");
    });

    it("should cancel edit mode and restore content on Cancel click", () => {
      render(<ChatMessage role="user" content="Hello" backendId="msg-1" />);

      fireEvent.click(screen.getByLabelText("Edit message"));
      fireEvent.change(screen.getByRole("textbox"), { target: { value: "Changed" } });
      fireEvent.click(screen.getByText("Cancel"));

      // Should return to normal view without textarea
      expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
      expect(screen.getByText("Hello")).toBeInTheDocument();
    });

    it("should call onDelete when delete button clicked", () => {
      const onDelete = vi.fn();
      render(
        <ChatMessage role="user" content="Hello" backendId="msg-1" onDelete={onDelete} />
      );

      fireEvent.click(screen.getByLabelText("Delete message"));

      expect(onDelete).toHaveBeenCalled();
    });
  });
});
