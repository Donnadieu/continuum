/**
 * Tests for LinkedInSourceCard component.
 */

import "@testing-library/jest-dom";
import { render, screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { LinkedInSourceCard } from "../LinkedInSourceCard";

describe("LinkedInSourceCard", () => {
  const defaultProps = {
    onImport: vi.fn(),
    isImporting: false,
    isConnected: false,
    error: undefined,
  };

  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("collapsed state", () => {
    it("should render LinkedIn logo and title", () => {
      render(<LinkedInSourceCard {...defaultProps} />);

      expect(screen.getByText("LinkedIn")).toBeInTheDocument();
    });

    it("should show default description when not connected", () => {
      render(<LinkedInSourceCard {...defaultProps} />);

      expect(
        screen.getByText("Import profile or connections")
      ).toBeInTheDocument();
    });

    it("should show imported message when connected", () => {
      render(<LinkedInSourceCard {...defaultProps} isConnected={true} />);

      expect(screen.getByText("Data imported")).toBeInTheDocument();
      expect(screen.getByText("Imported")).toBeInTheDocument();
    });

    it("should expand when clicked", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      // Initially, content should not be visible
      expect(
        screen.queryByText(/copy and paste your linkedin/i)
      ).not.toBeInTheDocument();

      // Click to expand
      await user.click(screen.getByText("LinkedIn"));

      // Now content should be visible
      expect(
        screen.getByText(/copy and paste your linkedin/i)
      ).toBeInTheDocument();
    });
  });

  describe("expanded state", () => {
    it("should render import type toggle buttons", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      expect(screen.getByRole("button", { name: "Profile" })).toBeInTheDocument();
      expect(
        screen.getByRole("button", { name: "Connections" })
      ).toBeInTheDocument();
    });

    it("should render textarea for content input", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      expect(
        screen.getByPlaceholderText(/paste your linkedin profile/i)
      ).toBeInTheDocument();
    });

    it("should render import button", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      expect(
        screen.getByRole("button", { name: /import profile/i })
      ).toBeInTheDocument();
    });

    it("should show profile instructions by default", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      expect(screen.getByText("How to export from LinkedIn:")).toBeInTheDocument();
      expect(screen.getByText(/go to your linkedin profile page/i)).toBeInTheDocument();
    });
  });

  describe("import type toggle", () => {
    it("should switch to connections mode when connections button clicked", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));
      await user.click(screen.getByRole("button", { name: "Connections" }));

      // Button text should change
      expect(
        screen.getByRole("button", { name: /import connections/i })
      ).toBeInTheDocument();

      // Instructions should change
      expect(
        screen.getByText(/go to settings.*data privacy/i)
      ).toBeInTheDocument();

      // Placeholder should change
      expect(
        screen.getByPlaceholderText(/paste your linkedin connections csv/i)
      ).toBeInTheDocument();
    });

    it("should switch back to profile mode when profile button clicked", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));
      await user.click(screen.getByRole("button", { name: "Connections" }));
      await user.click(screen.getByRole("button", { name: "Profile" }));

      expect(
        screen.getByRole("button", { name: /import profile/i })
      ).toBeInTheDocument();
    });

    it("should highlight active toggle button", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      const profileButton = screen.getByRole("button", { name: "Profile" });
      const connectionsButton = screen.getByRole("button", { name: "Connections" });

      // Profile should be active by default
      expect(profileButton).toHaveClass("bg-primary");
      expect(connectionsButton).not.toHaveClass("bg-primary");

      // Click connections
      await user.click(connectionsButton);

      // Connections should now be active
      expect(connectionsButton).toHaveClass("bg-primary");
      expect(profileButton).not.toHaveClass("bg-primary");
    });
  });

  describe("content input", () => {
    it("should update textarea value when typing", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      const textarea = screen.getByPlaceholderText(/paste your linkedin/i);
      await user.type(textarea, "Test content");

      expect(textarea).toHaveValue("Test content");
    });

    it("should clear textarea after successful import", async () => {
      const user = userEvent.setup();
      const onImport = vi.fn();
      render(<LinkedInSourceCard {...defaultProps} onImport={onImport} />);

      await user.click(screen.getByText("LinkedIn"));

      const textarea = screen.getByPlaceholderText(/paste your linkedin/i);
      await user.type(textarea, "Test content");

      await user.click(screen.getByRole("button", { name: /import profile/i }));

      // Content should be cleared after import
      expect(textarea).toHaveValue("");
    });
  });

  describe("import button behavior", () => {
    it("should call onImport with content and type when import clicked", async () => {
      const user = userEvent.setup();
      const onImport = vi.fn();
      render(<LinkedInSourceCard {...defaultProps} onImport={onImport} />);

      await user.click(screen.getByText("LinkedIn"));

      const textarea = screen.getByPlaceholderText(/paste your linkedin/i);
      await user.type(textarea, "Profile data here");

      await user.click(screen.getByRole("button", { name: /import profile/i }));

      expect(onImport).toHaveBeenCalledWith("Profile data here", "profile");
    });

    it("should call onImport with connections type when in connections mode", async () => {
      const user = userEvent.setup();
      const onImport = vi.fn();
      render(<LinkedInSourceCard {...defaultProps} onImport={onImport} />);

      await user.click(screen.getByText("LinkedIn"));
      await user.click(screen.getByRole("button", { name: "Connections" }));

      const textarea = screen.getByPlaceholderText(/paste your linkedin/i);
      await user.type(textarea, "CSV data here");

      await user.click(screen.getByRole("button", { name: /import connections/i }));

      expect(onImport).toHaveBeenCalledWith("CSV data here", "connections");
    });

    it("should disable import button when content is empty", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      const importButton = screen.getByRole("button", { name: /import profile/i });
      expect(importButton).toBeDisabled();
    });

    it("should disable import button when content is only whitespace", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      const textarea = screen.getByPlaceholderText(/paste your linkedin/i);
      await user.type(textarea, "   ");

      const importButton = screen.getByRole("button", { name: /import profile/i });
      expect(importButton).toBeDisabled();
    });

    it("should enable import button when content has text", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      const textarea = screen.getByPlaceholderText(/paste your linkedin/i);
      await user.type(textarea, "Valid content");

      const importButton = screen.getByRole("button", { name: /import profile/i });
      expect(importButton).not.toBeDisabled();
    });

    it("should not call onImport if content is empty", async () => {
      const user = userEvent.setup();
      const onImport = vi.fn();
      render(<LinkedInSourceCard {...defaultProps} onImport={onImport} />);

      await user.click(screen.getByText("LinkedIn"));

      // Try to click disabled button (nothing should happen)
      const importButton = screen.getByRole("button", { name: /import profile/i });
      await user.click(importButton);

      expect(onImport).not.toHaveBeenCalled();
    });
  });

  describe("importing state", () => {
    it("should show loading spinner when importing", async () => {
      const user = userEvent.setup();
      const { container } = render(
        <LinkedInSourceCard {...defaultProps} isImporting={true} />
      );

      await user.click(screen.getByText("LinkedIn"));

      // Should show "Importing..." text
      expect(screen.getByText(/importing/i)).toBeInTheDocument();

      // Should have a spinner
      const spinner = container.querySelector(".animate-spin");
      expect(spinner).toBeInTheDocument();
    });

    it("should disable import button when importing", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} isImporting={true} />);

      await user.click(screen.getByText("LinkedIn"));

      const importButton = screen.getByRole("button", { name: /importing/i });
      expect(importButton).toBeDisabled();
    });
  });

  describe("error display", () => {
    it("should display error message when error prop is set", async () => {
      const user = userEvent.setup();
      render(
        <LinkedInSourceCard {...defaultProps} error="Failed to parse data" />
      );

      await user.click(screen.getByText("LinkedIn"));

      expect(screen.getByText("Failed to parse data")).toBeInTheDocument();
    });

    it("should not display error when error prop is undefined", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      await user.click(screen.getByText("LinkedIn"));

      // No error message should be visible
      expect(screen.queryByText(/failed/i)).not.toBeInTheDocument();
    });

    it("should style error message with destructive color", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} error="Some error" />);

      await user.click(screen.getByText("LinkedIn"));

      const errorText = screen.getByText("Some error");
      expect(errorText).toHaveClass("text-destructive");
    });
  });

  describe("visual indicators", () => {
    it("should rotate chevron icon when expanded", async () => {
      const user = userEvent.setup();
      const { container } = render(<LinkedInSourceCard {...defaultProps} />);

      const chevron = container.querySelector(".transition-transform");
      expect(chevron).not.toHaveClass("rotate-180");

      await user.click(screen.getByText("LinkedIn"));

      expect(chevron).toHaveClass("rotate-180");
    });

    it("should collapse when header clicked again", async () => {
      const user = userEvent.setup();
      render(<LinkedInSourceCard {...defaultProps} />);

      // Expand
      await user.click(screen.getByText("LinkedIn"));
      expect(
        screen.getByText(/copy and paste your linkedin/i)
      ).toBeInTheDocument();

      // Collapse
      await user.click(screen.getByText("LinkedIn"));
      expect(
        screen.queryByText(/copy and paste your linkedin/i)
      ).not.toBeInTheDocument();
    });
  });
});
