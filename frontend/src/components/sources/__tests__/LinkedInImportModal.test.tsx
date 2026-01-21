/**
 * Tests for LinkedInImportModal component.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { LinkedInImportModal } from "../LinkedInImportModal";

// Mock useLinkedInImport hook
const mockImportLinkedIn = vi.fn();
const mockUseLinkedInImport = vi.fn((): {
  importLinkedIn: typeof mockImportLinkedIn;
  isImporting: boolean;
  error: Error | null;
} => ({
  importLinkedIn: mockImportLinkedIn,
  isImporting: false,
  error: null,
}));

vi.mock("@/hooks/use-onboarding", () => ({
  useLinkedInImport: () => mockUseLinkedInImport(),
}));

describe("LinkedInImportModal", () => {
  const defaultProps = {
    open: true,
    onOpenChange: vi.fn(),
    onSuccess: vi.fn(),
  };

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseLinkedInImport.mockReturnValue({
      importLinkedIn: mockImportLinkedIn,
      isImporting: false,
      error: null,
    });
  });

  describe("modal visibility", () => {
    it("should render when open is true", () => {
      render(<LinkedInImportModal {...defaultProps} />);

      expect(screen.getByText("Import LinkedIn Data")).toBeInTheDocument();
    });

    it("should not render content when open is false", () => {
      render(<LinkedInImportModal {...defaultProps} open={false} />);

      expect(screen.queryByText("Import LinkedIn Data")).not.toBeInTheDocument();
    });

    it("should show description about importing data", () => {
      render(<LinkedInImportModal {...defaultProps} />);

      expect(
        screen.getByText(/paste your linkedin data export/i)
      ).toBeInTheDocument();
    });
  });

  describe("tab navigation", () => {
    it("should show Profile tab by default", () => {
      render(<LinkedInImportModal {...defaultProps} />);

      const profileTab = screen.getByRole("tab", { name: /profile/i });
      expect(profileTab).toHaveAttribute("data-state", "active");
    });

    it("should switch to Connections tab when clicked", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      await user.click(screen.getByRole("tab", { name: /connections/i }));

      const connectionsTab = screen.getByRole("tab", { name: /connections/i });
      expect(connectionsTab).toHaveAttribute("data-state", "active");
    });

    it("should show Profile instructions when Profile tab is active", () => {
      render(<LinkedInImportModal {...defaultProps} />);

      expect(
        screen.getByText(/how to export your linkedin profile/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/go to your linkedin profile page/i)
      ).toBeInTheDocument();
    });

    it("should show Connections instructions when Connections tab is active", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      await user.click(screen.getByRole("tab", { name: /connections/i }));

      expect(
        screen.getByText(/how to export your linkedin connections/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/request your connections data/i)
      ).toBeInTheDocument();
    });
  });

  describe("content input", () => {
    it("should render textarea for profile content", () => {
      render(<LinkedInImportModal {...defaultProps} />);

      expect(screen.getByLabelText(/profile content/i)).toBeInTheDocument();
    });

    it("should render textarea for connections content when tab switched", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      await user.click(screen.getByRole("tab", { name: /connections/i }));

      expect(screen.getByLabelText(/connections data/i)).toBeInTheDocument();
    });

    it("should update content when typing in profile textarea", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "My LinkedIn Profile");

      expect(textarea).toHaveValue("My LinkedIn Profile");
    });

    it("should update content when typing in connections textarea", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      await user.click(screen.getByRole("tab", { name: /connections/i }));
      const textarea = screen.getByLabelText(/connections data/i);
      await user.type(textarea, "First Name,Last Name");

      expect(textarea).toHaveValue("First Name,Last Name");
    });

    it("should show placeholder text for profile input", () => {
      render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      expect(textarea).toHaveAttribute(
        "placeholder",
        expect.stringContaining("Paste your LinkedIn profile text")
      );
    });

    it("should show placeholder text for connections input", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      await user.click(screen.getByRole("tab", { name: /connections/i }));
      const textarea = screen.getByLabelText(/connections data/i);
      expect(textarea).toHaveAttribute(
        "placeholder",
        expect.stringContaining("Paste your LinkedIn connections CSV")
      );
    });
  });

  describe("import button", () => {
    it("should be disabled when content is empty", () => {
      render(<LinkedInImportModal {...defaultProps} />);

      const importButton = screen.getByRole("button", { name: /import profile/i });
      expect(importButton).toBeDisabled();
    });

    it("should be disabled when content is only whitespace", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "   ");

      const importButton = screen.getByRole("button", { name: /import profile/i });
      expect(importButton).toBeDisabled();
    });

    it("should be enabled when content has text", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "Profile content");

      const importButton = screen.getByRole("button", { name: /import profile/i });
      expect(importButton).not.toBeDisabled();
    });

    it("should show Import Profile when profile tab is active", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "content");

      expect(
        screen.getByRole("button", { name: /import profile/i })
      ).toBeInTheDocument();
    });

    it("should show Import Connections when connections tab is active", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      await user.click(screen.getByRole("tab", { name: /connections/i }));
      const textarea = screen.getByLabelText(/connections data/i);
      await user.type(textarea, "content");

      expect(
        screen.getByRole("button", { name: /import connections/i })
      ).toBeInTheDocument();
    });

    it("should call importLinkedIn with content and type when clicked", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "My Profile Data");
      await user.click(screen.getByRole("button", { name: /import profile/i }));

      expect(mockImportLinkedIn).toHaveBeenCalledWith(
        { content: "My Profile Data", importType: "profile" },
        expect.any(Object)
      );
    });

    it("should call importLinkedIn with connections type when on connections tab", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      await user.click(screen.getByRole("tab", { name: /connections/i }));
      const textarea = screen.getByLabelText(/connections data/i);
      await user.type(textarea, "CSV Data");
      await user.click(
        screen.getByRole("button", { name: /import connections/i })
      );

      expect(mockImportLinkedIn).toHaveBeenCalledWith(
        { content: "CSV Data", importType: "connections" },
        expect.any(Object)
      );
    });

    it("should trim content before calling importLinkedIn", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "  trimmed content  ");
      await user.click(screen.getByRole("button", { name: /import profile/i }));

      expect(mockImportLinkedIn).toHaveBeenCalledWith(
        { content: "trimmed content", importType: "profile" },
        expect.any(Object)
      );
    });
  });

  describe("importing state", () => {
    it("should show loading spinner when importing", () => {
      mockUseLinkedInImport.mockReturnValue({
        importLinkedIn: mockImportLinkedIn,
        isImporting: true,
        error: null,
      });

      render(<LinkedInImportModal {...defaultProps} />);

      // Check for "Importing..." text which contains the spinner
      expect(screen.getByText(/importing\.\.\./i)).toBeInTheDocument();
    });

    it("should show Importing... text when importing", () => {
      mockUseLinkedInImport.mockReturnValue({
        importLinkedIn: mockImportLinkedIn,
        isImporting: true,
        error: null,
      });

      render(<LinkedInImportModal {...defaultProps} />);

      expect(screen.getByText(/importing\.\.\./i)).toBeInTheDocument();
    });

    it("should disable import button when importing", () => {
      mockUseLinkedInImport.mockReturnValue({
        importLinkedIn: mockImportLinkedIn,
        isImporting: true,
        error: null,
      });

      render(<LinkedInImportModal {...defaultProps} />);

      const importButton = screen.getByRole("button", { name: /importing/i });
      expect(importButton).toBeDisabled();
    });

    it("should disable cancel button when importing", () => {
      mockUseLinkedInImport.mockReturnValue({
        importLinkedIn: mockImportLinkedIn,
        isImporting: true,
        error: null,
      });

      render(<LinkedInImportModal {...defaultProps} />);

      const cancelButton = screen.getByRole("button", { name: /cancel/i });
      expect(cancelButton).toBeDisabled();
    });

    it("should disable textarea when importing", () => {
      mockUseLinkedInImport.mockReturnValue({
        importLinkedIn: mockImportLinkedIn,
        isImporting: true,
        error: null,
      });

      render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      expect(textarea).toBeDisabled();
    });
  });

  describe("error handling", () => {
    it("should display error message when import fails", () => {
      mockUseLinkedInImport.mockReturnValue({
        importLinkedIn: mockImportLinkedIn,
        isImporting: false,
        error: new Error("Failed to parse CSV") as Error | null,
      });

      render(<LinkedInImportModal {...defaultProps} />);

      expect(screen.getByText(/failed to import/i)).toBeInTheDocument();
      expect(screen.getByText(/failed to parse csv/i)).toBeInTheDocument();
    });

    it("should display generic error message when error has no message", () => {
      mockUseLinkedInImport.mockReturnValue({
        importLinkedIn: mockImportLinkedIn,
        isImporting: false,
        error: new Error() as Error | null,
      });

      render(<LinkedInImportModal {...defaultProps} />);

      expect(screen.getByText(/unknown error occurred/i)).toBeInTheDocument();
    });
  });

  describe("success callback", () => {
    it("should call onSuccess after successful import", async () => {
      const user = userEvent.setup();
      const onSuccess = vi.fn();

      // Make importLinkedIn call onSuccess
      mockImportLinkedIn.mockImplementation((_, options) => {
        options?.onSuccess?.();
      });

      render(
        <LinkedInImportModal {...defaultProps} onSuccess={onSuccess} />
      );

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "Profile content");
      await user.click(screen.getByRole("button", { name: /import profile/i }));

      expect(onSuccess).toHaveBeenCalled();
    });

    it("should close modal after successful import", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();

      mockImportLinkedIn.mockImplementation((_, options) => {
        options?.onSuccess?.();
      });

      render(
        <LinkedInImportModal
          {...defaultProps}
          onOpenChange={onOpenChange}
        />
      );

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "Profile content");
      await user.click(screen.getByRole("button", { name: /import profile/i }));

      expect(onOpenChange).toHaveBeenCalledWith(false);
    });

    it("should reset content after successful import", async () => {
      const user = userEvent.setup();

      mockImportLinkedIn.mockImplementation((_, options) => {
        options?.onSuccess?.();
      });

      const { rerender } = render(<LinkedInImportModal {...defaultProps} />);

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "Profile content");
      await user.click(screen.getByRole("button", { name: /import profile/i }));

      // Rerender to simulate modal reopening
      rerender(<LinkedInImportModal {...defaultProps} />);

      const newTextarea = screen.getByLabelText(/profile content/i);
      expect(newTextarea).toHaveValue("");
    });
  });

  describe("cancel button", () => {
    it("should call onOpenChange with false when clicked", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();
      render(
        <LinkedInImportModal {...defaultProps} onOpenChange={onOpenChange} />
      );

      await user.click(screen.getByRole("button", { name: /cancel/i }));

      expect(onOpenChange).toHaveBeenCalledWith(false);
    });

    it("should reset content when modal is closed", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();
      const { rerender } = render(
        <LinkedInImportModal
          {...defaultProps}
          onOpenChange={onOpenChange}
        />
      );

      const textarea = screen.getByLabelText(/profile content/i);
      await user.type(textarea, "Some content");
      await user.click(screen.getByRole("button", { name: /cancel/i }));

      // Simulate closing and reopening
      rerender(
        <LinkedInImportModal
          {...defaultProps}
          open={false}
          onOpenChange={onOpenChange}
        />
      );
      rerender(
        <LinkedInImportModal
          {...defaultProps}
          open={true}
          onOpenChange={onOpenChange}
        />
      );

      const newTextarea = screen.getByLabelText(/profile content/i);
      expect(newTextarea).toHaveValue("");
    });
  });

  describe("instructions", () => {
    it("should show numbered steps for profile export", () => {
      render(<LinkedInImportModal {...defaultProps} />);

      expect(screen.getByText(/go to your linkedin profile page/i)).toBeInTheDocument();
      expect(screen.getByText(/click "more"/i)).toBeInTheDocument();
      expect(screen.getByText(/copy the text content/i)).toBeInTheDocument();
    });

    it("should show numbered steps for connections export", async () => {
      const user = userEvent.setup();
      render(<LinkedInImportModal {...defaultProps} />);

      await user.click(screen.getByRole("tab", { name: /connections/i }));

      expect(screen.getByText(/go to linkedin settings/i)).toBeInTheDocument();
      expect(screen.getByText(/select "get a copy of your data"/i)).toBeInTheDocument();
      expect(screen.getByText(/open the csv/i)).toBeInTheDocument();
    });

    it("should show download icon in instructions", () => {
      const { container } = render(<LinkedInImportModal {...defaultProps} />);

      // Check for Download icon in profile instructions
      const instructionsBox = screen.getByText(/how to export your linkedin profile/i).closest("div");
      const downloadIcon = instructionsBox?.querySelector("svg");
      expect(downloadIcon).toBeInTheDocument();
    });
  });
});
