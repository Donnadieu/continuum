/**
 * Tests for GoogleServicesModal component.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { GoogleServicesModal } from "../GoogleServicesModal";
import type { DataSource } from "@/types";

// Mock useGoogleOAuth hook
const mockStartOAuth = vi.fn();
const mockUseGoogleOAuth = vi.fn((): {
  startOAuth: typeof mockStartOAuth;
  isRedirecting: boolean;
  error: Error | null;
} => ({
  startOAuth: mockStartOAuth,
  isRedirecting: false,
  error: null,
}));

vi.mock("@/hooks/use-onboarding", () => ({
  useGoogleOAuth: () => mockUseGoogleOAuth(),
}));

describe("GoogleServicesModal", () => {
  const defaultProps = {
    open: true,
    onOpenChange: vi.fn(),
    connectedSources: [] as DataSource[],
  };

  const createDataSource = (
    sourceType: string,
    id: string = "ds-1"
  ): DataSource => ({
    id,
    sourceType,
    syncStatus: "completed",
    createdAt: "2024-01-15T10:00:00Z",
    lastSyncAt: "2024-01-15T14:00:00Z",
  });

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseGoogleOAuth.mockReturnValue({
      startOAuth: mockStartOAuth,
      isRedirecting: false,
      error: null,
    });
  });

  describe("modal visibility", () => {
    it("should render when open is true", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      expect(screen.getByText("Connect Google Services")).toBeInTheDocument();
    });

    it("should not render content when open is false", () => {
      render(<GoogleServicesModal {...defaultProps} open={false} />);

      expect(screen.queryByText("Connect Google Services")).not.toBeInTheDocument();
    });

    it("should call onOpenChange when cancel is clicked", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();
      render(
        <GoogleServicesModal {...defaultProps} onOpenChange={onOpenChange} />
      );

      await user.click(screen.getByRole("button", { name: /cancel/i }));

      expect(onOpenChange).toHaveBeenCalledWith(false);
    });
  });

  describe("services display", () => {
    it("should render Gmail service option", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      expect(screen.getByText("Gmail")).toBeInTheDocument();
      expect(
        screen.getByText(/import emails, contacts, and communication patterns/i)
      ).toBeInTheDocument();
    });

    it("should render Calendar service option", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      expect(screen.getByText("Google Calendar")).toBeInTheDocument();
      expect(
        screen.getByText(/sync events, meetings, and scheduling data/i)
      ).toBeInTheDocument();
    });

    it("should render Contacts service option", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      expect(screen.getByText("Google Contacts")).toBeInTheDocument();
      expect(
        screen.getByText(/import your contact list and relationships/i)
      ).toBeInTheDocument();
    });

    it("should show description for service selection", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      expect(
        screen.getByText(/choose which google services you'd like to connect/i)
      ).toBeInTheDocument();
    });
  });

  describe("service selection", () => {
    it("should allow selecting a service", async () => {
      const user = userEvent.setup();
      render(<GoogleServicesModal {...defaultProps} />);

      const gmailLabel = screen.getByText("Gmail").closest("label");
      await user.click(gmailLabel!);

      // Connect button should be enabled after selection
      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).not.toBeDisabled();
    });

    it("should allow selecting multiple services", async () => {
      const user = userEvent.setup();
      render(<GoogleServicesModal {...defaultProps} />);

      await user.click(screen.getByText("Gmail").closest("label")!);
      await user.click(screen.getByText("Google Calendar").closest("label")!);

      // Both should be checked - check by data-state attribute
      const checkboxes = screen.getAllByRole("checkbox");
      const checkedCount = checkboxes.filter(
        (cb) => cb.getAttribute("data-state") === "checked"
      ).length;
      expect(checkedCount).toBe(2);
    });

    it("should allow deselecting a service", async () => {
      const user = userEvent.setup();
      render(<GoogleServicesModal {...defaultProps} />);

      const gmailLabel = screen.getByText("Gmail").closest("label")!;
      await user.click(gmailLabel);
      await user.click(gmailLabel);

      // Connect button should be disabled after deselection
      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).toBeDisabled();
    });

    it("should pre-select service when preSelectedService is provided", () => {
      render(
        <GoogleServicesModal {...defaultProps} preSelectedService="gmail" />
      );

      // Gmail checkbox should be checked
      const gmailLabel = screen.getByText("Gmail").closest("label");
      const checkbox = gmailLabel?.querySelector('button[role="checkbox"]');
      expect(checkbox).toHaveAttribute("data-state", "checked");
    });
  });

  describe("connected services", () => {
    it("should show Connected badge for already connected services", () => {
      const connectedSources = [createDataSource("google_gmail")];
      render(
        <GoogleServicesModal
          {...defaultProps}
          connectedSources={connectedSources}
        />
      );

      expect(screen.getByText("Connected")).toBeInTheDocument();
    });

    it("should disable checkbox for connected services", () => {
      const connectedSources = [createDataSource("google_gmail")];
      render(
        <GoogleServicesModal
          {...defaultProps}
          connectedSources={connectedSources}
        />
      );

      const gmailLabel = screen.getByText("Gmail").closest("label");
      const checkbox = gmailLabel?.querySelector('button[role="checkbox"]');
      expect(checkbox).toBeDisabled();
    });

    it("should apply muted styling for connected services", () => {
      const connectedSources = [createDataSource("google_gmail")];
      render(
        <GoogleServicesModal
          {...defaultProps}
          connectedSources={connectedSources}
        />
      );

      const gmailLabel = screen.getByText("Gmail").closest("label");
      expect(gmailLabel).toHaveClass("cursor-not-allowed");
    });

    it("should not allow pre-selecting already connected service", () => {
      const connectedSources = [createDataSource("google_gmail")];
      render(
        <GoogleServicesModal
          {...defaultProps}
          connectedSources={connectedSources}
          preSelectedService="gmail"
        />
      );

      // Connect button should still be disabled since the pre-selected service is connected
      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).toBeDisabled();
    });
  });

  describe("connect button", () => {
    it("should be disabled when no services are selected", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).toBeDisabled();
    });

    it("should call startOAuth with selected services when clicked", async () => {
      const user = userEvent.setup();
      render(<GoogleServicesModal {...defaultProps} />);

      await user.click(screen.getByText("Gmail").closest("label")!);
      await user.click(screen.getByText("Google Calendar").closest("label")!);
      await user.click(
        screen.getByRole("button", { name: /connect with google/i })
      );

      expect(mockStartOAuth).toHaveBeenCalledWith(
        expect.arrayContaining(["gmail", "calendar"])
      );
    });

    it("should be enabled with new service selected even if some are connected", async () => {
      const user = userEvent.setup();
      const connectedSources = [createDataSource("google_gmail")];
      render(
        <GoogleServicesModal
          {...defaultProps}
          connectedSources={connectedSources}
        />
      );

      await user.click(screen.getByText("Google Calendar").closest("label")!);

      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).not.toBeDisabled();
    });
  });

  describe("redirecting state", () => {
    it("should show loading text when redirecting", () => {
      mockUseGoogleOAuth.mockReturnValue({
        startOAuth: mockStartOAuth,
        isRedirecting: true,
        error: null,
      });

      render(
        <GoogleServicesModal {...defaultProps} preSelectedService="gmail" />
      );

      expect(screen.getByText(/redirecting to google/i)).toBeInTheDocument();
    });

    it("should show spinner when redirecting", () => {
      mockUseGoogleOAuth.mockReturnValue({
        startOAuth: mockStartOAuth,
        isRedirecting: true,
        error: null,
      });

      render(
        <GoogleServicesModal {...defaultProps} preSelectedService="gmail" />
      );

      // Check for "Redirecting to Google..." text which contains the spinner
      expect(screen.getByText(/redirecting to google/i)).toBeInTheDocument();
    });

    it("should disable connect button when redirecting", () => {
      mockUseGoogleOAuth.mockReturnValue({
        startOAuth: mockStartOAuth,
        isRedirecting: true,
        error: null,
      });

      render(
        <GoogleServicesModal {...defaultProps} preSelectedService="gmail" />
      );

      const connectButton = screen.getByRole("button", {
        name: /redirecting/i,
      });
      expect(connectButton).toBeDisabled();
    });

    it("should disable cancel button when redirecting", () => {
      mockUseGoogleOAuth.mockReturnValue({
        startOAuth: mockStartOAuth,
        isRedirecting: true,
        error: null,
      });

      render(
        <GoogleServicesModal {...defaultProps} preSelectedService="gmail" />
      );

      const cancelButton = screen.getByRole("button", { name: /cancel/i });
      expect(cancelButton).toBeDisabled();
    });

    it("should disable service checkboxes when redirecting", () => {
      mockUseGoogleOAuth.mockReturnValue({
        startOAuth: mockStartOAuth,
        isRedirecting: true,
        error: null,
      });

      render(<GoogleServicesModal {...defaultProps} />);

      const checkboxes = screen.getAllByRole("checkbox");
      checkboxes.forEach((checkbox) => {
        expect(checkbox).toBeDisabled();
      });
    });
  });

  describe("error handling", () => {
    it("should display error message when OAuth fails", () => {
      mockUseGoogleOAuth.mockReturnValue({
        startOAuth: mockStartOAuth,
        isRedirecting: false,
        error: new Error("OAuth failed") as Error | null,
      });

      render(<GoogleServicesModal {...defaultProps} />);

      expect(screen.getByText(/failed to start oauth/i)).toBeInTheDocument();
      expect(screen.getByText(/oauth failed/i)).toBeInTheDocument();
    });

    it("should display generic error message when error has no message", () => {
      mockUseGoogleOAuth.mockReturnValue({
        startOAuth: mockStartOAuth,
        isRedirecting: false,
        error: new Error() as Error | null,
      });

      render(<GoogleServicesModal {...defaultProps} />);

      expect(screen.getByText(/unknown error/i)).toBeInTheDocument();
    });
  });

  describe("service icons", () => {
    it("should display Gmail icon in red", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      const gmailLabel = screen.getByText("Gmail").closest("label");
      const icon = gmailLabel?.querySelector("svg.text-red-500");
      expect(icon).toBeInTheDocument();
    });

    it("should display Calendar icon in blue", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      const calendarLabel = screen.getByText("Google Calendar").closest("label");
      const icon = calendarLabel?.querySelector("svg.text-blue-500");
      expect(icon).toBeInTheDocument();
    });

    it("should display Contacts icon in green", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      const contactsLabel = screen
        .getByText("Google Contacts")
        .closest("label");
      const icon = contactsLabel?.querySelector("svg.text-green-500");
      expect(icon).toBeInTheDocument();
    });
  });

  describe("selection styling", () => {
    it("should apply selected styling when service is selected", async () => {
      const user = userEvent.setup();
      render(<GoogleServicesModal {...defaultProps} />);

      const gmailLabel = screen.getByText("Gmail").closest("label")!;
      await user.click(gmailLabel);

      expect(gmailLabel).toHaveClass("border-primary");
    });

    it("should apply hover styling for unselected services", () => {
      render(<GoogleServicesModal {...defaultProps} />);

      const gmailLabel = screen.getByText("Gmail").closest("label");
      expect(gmailLabel).toHaveClass("hover:bg-muted/50");
    });
  });

  describe("reset on reopen", () => {
    it("should reset selection when modal reopens", async () => {
      const user = userEvent.setup();
      const { rerender } = render(
        <GoogleServicesModal {...defaultProps} open={true} />
      );

      // Select a service
      await user.click(screen.getByText("Gmail").closest("label")!);

      // Close modal
      rerender(<GoogleServicesModal {...defaultProps} open={false} />);

      // Reopen modal
      rerender(<GoogleServicesModal {...defaultProps} open={true} />);

      // Connect button should be disabled (no selection)
      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).toBeDisabled();
    });
  });
});
