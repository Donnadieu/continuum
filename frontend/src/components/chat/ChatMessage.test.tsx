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

      // Should show evidence source type in footer
      expect(screen.getByText(/note:/i)).toBeInTheDocument();
      expect(screen.getByText(/email:/i)).toBeInTheDocument();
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

      expect(screen.queryByText(/note:/i)).not.toBeInTheDocument();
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
});
