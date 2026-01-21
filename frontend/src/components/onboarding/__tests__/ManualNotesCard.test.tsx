/**
 * Tests for ManualNotesCard component.
 */

import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ManualNotesCard } from "../ManualNotesCard";

describe("ManualNotesCard", () => {
  const defaultProps = {
    onAdd: vi.fn(),
    isAdding: false,
    isConnected: false,
    error: undefined,
  };

  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("collapsed state", () => {
    it("should render notes icon and title", () => {
      render(<ManualNotesCard {...defaultProps} />);

      expect(screen.getByText("Manual Notes")).toBeInTheDocument();
    });

    it("should show default description when not connected", () => {
      render(<ManualNotesCard {...defaultProps} />);

      expect(screen.getByText("Add personal context")).toBeInTheDocument();
    });

    it("should show added message when connected", () => {
      render(<ManualNotesCard {...defaultProps} isConnected={true} />);

      expect(screen.getByText("Notes added")).toBeInTheDocument();
      expect(screen.getByText("Added")).toBeInTheDocument();
    });

    it("should expand when clicked", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      // Initially, content should not be visible
      expect(
        screen.queryByText(/add any personal notes/i)
      ).not.toBeInTheDocument();

      // Click to expand
      await user.click(screen.getByText("Manual Notes"));

      // Now content should be visible
      expect(screen.getByText(/add any personal notes/i)).toBeInTheDocument();
    });
  });

  describe("expanded state", () => {
    it("should render suggestion section", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      expect(screen.getByText("Ideas for what to include:")).toBeInTheDocument();
      expect(
        screen.getByText(/important people in your life/i)
      ).toBeInTheDocument();
    });

    it("should render textarea for content input", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      expect(
        screen.getByPlaceholderText(/example: john smith is my colleague/i)
      ).toBeInTheDocument();
    });

    it("should render add button", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      expect(
        screen.getByRole("button", { name: /add notes/i })
      ).toBeInTheDocument();
    });

    it("should show all suggestion items", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      expect(
        screen.getByText(/important people in your life/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/companies you've worked with/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/key relationships between people/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/personal preferences or important dates/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/any context that would help continuum/i)
      ).toBeInTheDocument();
    });
  });

  describe("content input", () => {
    it("should update textarea value when typing", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      const textarea = screen.getByPlaceholderText(/example: john smith/i);
      await user.type(textarea, "My colleague Jane works at Acme Corp");

      expect(textarea).toHaveValue("My colleague Jane works at Acme Corp");
    });

    it("should clear textarea after successful add", async () => {
      const user = userEvent.setup();
      const onAdd = vi.fn();
      render(<ManualNotesCard {...defaultProps} onAdd={onAdd} />);

      await user.click(screen.getByText("Manual Notes"));

      const textarea = screen.getByPlaceholderText(/example: john smith/i);
      await user.type(textarea, "Test content");

      await user.click(screen.getByRole("button", { name: /add notes/i }));

      // Content should be cleared after add
      expect(textarea).toHaveValue("");
    });
  });

  describe("add button behavior", () => {
    it("should call onAdd with trimmed content when add clicked", async () => {
      const user = userEvent.setup();
      const onAdd = vi.fn();
      render(<ManualNotesCard {...defaultProps} onAdd={onAdd} />);

      await user.click(screen.getByText("Manual Notes"));

      const textarea = screen.getByPlaceholderText(/example: john smith/i);
      await user.type(textarea, "  Notes with whitespace  ");

      await user.click(screen.getByRole("button", { name: /add notes/i }));

      expect(onAdd).toHaveBeenCalledWith("Notes with whitespace");
    });

    it("should disable add button when content is empty", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      const addButton = screen.getByRole("button", { name: /add notes/i });
      expect(addButton).toBeDisabled();
    });

    it("should disable add button when content is only whitespace", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      const textarea = screen.getByPlaceholderText(/example: john smith/i);
      await user.type(textarea, "   ");

      const addButton = screen.getByRole("button", { name: /add notes/i });
      expect(addButton).toBeDisabled();
    });

    it("should enable add button when content has text", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      const textarea = screen.getByPlaceholderText(/example: john smith/i);
      await user.type(textarea, "Valid note content");

      const addButton = screen.getByRole("button", { name: /add notes/i });
      expect(addButton).not.toBeDisabled();
    });

    it("should not call onAdd if content is empty", async () => {
      const user = userEvent.setup();
      const onAdd = vi.fn();
      render(<ManualNotesCard {...defaultProps} onAdd={onAdd} />);

      await user.click(screen.getByText("Manual Notes"));

      // Try to click disabled button
      const addButton = screen.getByRole("button", { name: /add notes/i });
      await user.click(addButton);

      expect(onAdd).not.toHaveBeenCalled();
    });
  });

  describe("adding state", () => {
    it("should show loading spinner when adding", async () => {
      const user = userEvent.setup();
      const { container } = render(
        <ManualNotesCard {...defaultProps} isAdding={true} />
      );

      await user.click(screen.getByText("Manual Notes"));

      // Should show "Adding..." text
      expect(screen.getByText(/adding/i)).toBeInTheDocument();

      // Should have a spinner
      const spinner = container.querySelector(".animate-spin");
      expect(spinner).toBeInTheDocument();
    });

    it("should disable add button when adding", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} isAdding={true} />);

      await user.click(screen.getByText("Manual Notes"));

      const addButton = screen.getByRole("button", { name: /adding/i });
      expect(addButton).toBeDisabled();
    });
  });

  describe("error display", () => {
    it("should display error message when error prop is set", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} error="Failed to save notes" />);

      await user.click(screen.getByText("Manual Notes"));

      expect(screen.getByText("Failed to save notes")).toBeInTheDocument();
    });

    it("should not display error when error prop is undefined", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      await user.click(screen.getByText("Manual Notes"));

      // No error message should be visible
      expect(screen.queryByText(/failed/i)).not.toBeInTheDocument();
    });

    it("should style error message with destructive color", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} error="Some error" />);

      await user.click(screen.getByText("Manual Notes"));

      const errorText = screen.getByText("Some error");
      expect(errorText).toHaveClass("text-destructive");
    });
  });

  describe("visual indicators", () => {
    it("should rotate chevron icon when expanded", async () => {
      const user = userEvent.setup();
      const { container } = render(<ManualNotesCard {...defaultProps} />);

      const chevron = container.querySelector(".transition-transform");
      expect(chevron).not.toHaveClass("rotate-180");

      await user.click(screen.getByText("Manual Notes"));

      expect(chevron).toHaveClass("rotate-180");
    });

    it("should collapse when header clicked again", async () => {
      const user = userEvent.setup();
      render(<ManualNotesCard {...defaultProps} />);

      // Expand
      await user.click(screen.getByText("Manual Notes"));
      expect(screen.getByText(/add any personal notes/i)).toBeInTheDocument();

      // Collapse
      await user.click(screen.getByText("Manual Notes"));
      expect(
        screen.queryByText(/add any personal notes/i)
      ).not.toBeInTheDocument();
    });

    it("should have purple icon background", () => {
      const { container } = render(<ManualNotesCard {...defaultProps} />);

      const iconContainer = container.querySelector(".bg-purple-500");
      expect(iconContainer).toBeInTheDocument();
    });
  });
});
