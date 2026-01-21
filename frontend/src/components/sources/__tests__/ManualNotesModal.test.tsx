/**
 * Tests for ManualNotesModal component.
 */

import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ManualNotesModal } from "../ManualNotesModal";

// Mock useManualNotes hook
const mockAddNotes = vi.fn();
const mockUseManualNotes = vi.fn((): {
  addNotes: typeof mockAddNotes;
  isAdding: boolean;
  error: Error | null;
} => ({
  addNotes: mockAddNotes,
  isAdding: false,
  error: null,
}));

vi.mock("@/hooks/use-onboarding", () => ({
  useManualNotes: () => mockUseManualNotes(),
}));

describe("ManualNotesModal", () => {
  const defaultProps = {
    open: true,
    onOpenChange: vi.fn(),
    onSuccess: vi.fn(),
  };

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseManualNotes.mockReturnValue({
      addNotes: mockAddNotes,
      isAdding: false,
      error: null,
    });
  });

  describe("modal visibility", () => {
    it("should render when open is true", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(screen.getByText("Add Manual Notes")).toBeInTheDocument();
    });

    it("should not render content when open is false", () => {
      render(<ManualNotesModal {...defaultProps} open={false} />);

      expect(screen.queryByText("Add Manual Notes")).not.toBeInTheDocument();
    });

    it("should show description about adding notes", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(
        screen.getByText(/add personal context, preferences, or background information/i)
      ).toBeInTheDocument();
    });

    it("should show icon in title", () => {
      const { container } = render(<ManualNotesModal {...defaultProps} />);

      const titleContainer = screen.getByText("Add Manual Notes").closest("div");
      const icon = titleContainer?.querySelector("svg");
      expect(icon).toBeInTheDocument();
    });
  });

  describe("suggestions display", () => {
    it("should show what kind of notes can be added", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(
        screen.getByText("What kind of notes can you add?")
      ).toBeInTheDocument();
    });

    it("should list personal background as a suggestion", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(
        screen.getByText(/personal background and life story/i)
      ).toBeInTheDocument();
    });

    it("should list preferences as a suggestion", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(
        screen.getByText(/preferences and values/i)
      ).toBeInTheDocument();
    });

    it("should list goals as a suggestion", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(
        screen.getByText(/goals, aspirations/i)
      ).toBeInTheDocument();
    });

    it("should list hobbies as a suggestion", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(
        screen.getByText(/hobbies, interests/i)
      ).toBeInTheDocument();
    });

    it("should list relationships as a suggestion", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(
        screen.getByText(/important relationships/i)
      ).toBeInTheDocument();
    });

    it("should list any context as a suggestion", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(
        screen.getByText(/any context you want continuum to remember/i)
      ).toBeInTheDocument();
    });
  });

  describe("content input", () => {
    it("should render textarea for notes", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(screen.getByLabelText(/your notes/i)).toBeInTheDocument();
    });

    it("should update content when typing", async () => {
      const user = userEvent.setup();
      render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      await user.type(textarea, "My personal notes");

      expect(textarea).toHaveValue("My personal notes");
    });

    it("should show placeholder text with example", () => {
      render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      expect(textarea).toHaveAttribute(
        "placeholder",
        expect.stringContaining("Share anything")
      );
    });

    it("should have reasonable rows for multiline input", () => {
      render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      expect(textarea).toHaveAttribute("rows", "10");
    });
  });

  describe("add notes button", () => {
    it("should be disabled when content is empty", () => {
      render(<ManualNotesModal {...defaultProps} />);

      const addButton = screen.getByRole("button", { name: /add notes/i });
      expect(addButton).toBeDisabled();
    });

    it("should be disabled when content is only whitespace", async () => {
      const user = userEvent.setup();
      render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      await user.type(textarea, "   ");

      const addButton = screen.getByRole("button", { name: /add notes/i });
      expect(addButton).toBeDisabled();
    });

    it("should be enabled when content has text", async () => {
      const user = userEvent.setup();
      render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      await user.type(textarea, "My notes content");

      const addButton = screen.getByRole("button", { name: /add notes/i });
      expect(addButton).not.toBeDisabled();
    });

    it("should call addNotes with trimmed content when clicked", async () => {
      const user = userEvent.setup();
      render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      await user.type(textarea, "  My notes  ");
      await user.click(screen.getByRole("button", { name: /add notes/i }));

      expect(mockAddNotes).toHaveBeenCalledWith("My notes", expect.any(Object));
    });
  });

  describe("adding state", () => {
    it("should show loading spinner when adding", () => {
      mockUseManualNotes.mockReturnValue({
        addNotes: mockAddNotes,
        isAdding: true,
        error: null,
      });

      render(<ManualNotesModal {...defaultProps} />);

      // Check for "Adding Notes..." text which contains the spinner
      expect(screen.getByText(/adding notes\.\.\./i)).toBeInTheDocument();
    });

    it("should show Adding Notes... text when adding", () => {
      mockUseManualNotes.mockReturnValue({
        addNotes: mockAddNotes,
        isAdding: true,
        error: null,
      });

      render(<ManualNotesModal {...defaultProps} />);

      expect(screen.getByText(/adding notes\.\.\./i)).toBeInTheDocument();
    });

    it("should disable add button when adding", () => {
      mockUseManualNotes.mockReturnValue({
        addNotes: mockAddNotes,
        isAdding: true,
        error: null,
      });

      render(<ManualNotesModal {...defaultProps} />);

      const addButton = screen.getByRole("button", { name: /adding/i });
      expect(addButton).toBeDisabled();
    });

    it("should disable cancel button when adding", () => {
      mockUseManualNotes.mockReturnValue({
        addNotes: mockAddNotes,
        isAdding: true,
        error: null,
      });

      render(<ManualNotesModal {...defaultProps} />);

      const cancelButton = screen.getByRole("button", { name: /cancel/i });
      expect(cancelButton).toBeDisabled();
    });

    it("should disable textarea when adding", () => {
      mockUseManualNotes.mockReturnValue({
        addNotes: mockAddNotes,
        isAdding: true,
        error: null,
      });

      render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      expect(textarea).toBeDisabled();
    });
  });

  describe("error handling", () => {
    it("should display error message when adding fails", () => {
      mockUseManualNotes.mockReturnValue({
        addNotes: mockAddNotes,
        isAdding: false,
        error: new Error("Storage error") as Error | null,
      });

      render(<ManualNotesModal {...defaultProps} />);

      expect(screen.getByText(/failed to add notes/i)).toBeInTheDocument();
      expect(screen.getByText(/storage error/i)).toBeInTheDocument();
    });

    it("should display generic error message when error has no message", () => {
      mockUseManualNotes.mockReturnValue({
        addNotes: mockAddNotes,
        isAdding: false,
        error: new Error() as Error | null,
      });

      render(<ManualNotesModal {...defaultProps} />);

      expect(screen.getByText(/unknown error occurred/i)).toBeInTheDocument();
    });
  });

  describe("success callback", () => {
    it("should call onSuccess after successful add", async () => {
      const user = userEvent.setup();
      const onSuccess = vi.fn();

      mockAddNotes.mockImplementation((_, options) => {
        options?.onSuccess?.();
      });

      render(<ManualNotesModal {...defaultProps} onSuccess={onSuccess} />);

      const textarea = screen.getByLabelText(/your notes/i);
      await user.type(textarea, "Notes content");
      await user.click(screen.getByRole("button", { name: /add notes/i }));

      expect(onSuccess).toHaveBeenCalled();
    });

    it("should close modal after successful add", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();

      mockAddNotes.mockImplementation((_, options) => {
        options?.onSuccess?.();
      });

      render(
        <ManualNotesModal {...defaultProps} onOpenChange={onOpenChange} />
      );

      const textarea = screen.getByLabelText(/your notes/i);
      await user.type(textarea, "Notes content");
      await user.click(screen.getByRole("button", { name: /add notes/i }));

      expect(onOpenChange).toHaveBeenCalledWith(false);
    });

    it("should reset content after successful add", async () => {
      const user = userEvent.setup();

      mockAddNotes.mockImplementation((_, options) => {
        options?.onSuccess?.();
      });

      const { rerender } = render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      await user.type(textarea, "Notes content");
      await user.click(screen.getByRole("button", { name: /add notes/i }));

      // Rerender to simulate modal reopening
      rerender(<ManualNotesModal {...defaultProps} />);

      const newTextarea = screen.getByLabelText(/your notes/i);
      expect(newTextarea).toHaveValue("");
    });
  });

  describe("cancel button", () => {
    it("should call onOpenChange with false when clicked", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();
      render(
        <ManualNotesModal {...defaultProps} onOpenChange={onOpenChange} />
      );

      await user.click(screen.getByRole("button", { name: /cancel/i }));

      expect(onOpenChange).toHaveBeenCalledWith(false);
    });

    it("should reset content when modal is closed", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();
      const { rerender } = render(
        <ManualNotesModal {...defaultProps} onOpenChange={onOpenChange} />
      );

      const textarea = screen.getByLabelText(/your notes/i);
      await user.type(textarea, "Some notes");
      await user.click(screen.getByRole("button", { name: /cancel/i }));

      // Simulate closing and reopening
      rerender(
        <ManualNotesModal {...defaultProps} open={false} onOpenChange={onOpenChange} />
      );
      rerender(
        <ManualNotesModal {...defaultProps} open={true} onOpenChange={onOpenChange} />
      );

      const newTextarea = screen.getByLabelText(/your notes/i);
      expect(newTextarea).toHaveValue("");
    });
  });

  describe("accessibility", () => {
    it("should have proper label for textarea", () => {
      render(<ManualNotesModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/your notes/i);
      expect(textarea).toHaveAttribute("id", "notes-content");
    });

    it("should have cancel and submit buttons", () => {
      render(<ManualNotesModal {...defaultProps} />);

      expect(screen.getByRole("button", { name: /cancel/i })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /add notes/i })).toBeInTheDocument();
    });
  });
});
