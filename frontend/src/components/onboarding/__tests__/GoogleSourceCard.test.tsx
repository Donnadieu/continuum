/**
 * Tests for GoogleSourceCard component.
 */

import "@testing-library/jest-dom";
import { render, screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { GoogleSourceCard } from "../GoogleSourceCard";

describe("GoogleSourceCard", () => {
  const defaultProps = {
    selectedServices: [],
    onServicesChange: vi.fn(),
    onConnect: vi.fn(),
    isConnecting: false,
    connectedServices: [],
  };

  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("collapsed state", () => {
    it("should render Google logo and title", () => {
      render(<GoogleSourceCard {...defaultProps} />);

      expect(screen.getByText("Google")).toBeInTheDocument();
    });

    it("should show default description when not connected", () => {
      render(<GoogleSourceCard {...defaultProps} />);

      expect(screen.getByText("Gmail, Calendar, Contacts")).toBeInTheDocument();
    });

    it("should show connected count when some services connected", () => {
      render(
        <GoogleSourceCard {...defaultProps} connectedServices={["gmail"]} />
      );

      expect(screen.getByText("1 service(s) connected")).toBeInTheDocument();
      expect(screen.getByText("Connected")).toBeInTheDocument();
    });

    it("should show all connected message when all services connected", () => {
      render(
        <GoogleSourceCard
          {...defaultProps}
          connectedServices={["gmail", "calendar", "contacts"]}
        />
      );

      expect(screen.getByText("All services connected")).toBeInTheDocument();
    });

    it("should expand when clicked", async () => {
      const user = userEvent.setup();
      render(<GoogleSourceCard {...defaultProps} />);

      // Initially, service checkboxes should not be visible
      expect(
        screen.queryByText("Select which Google services to connect:")
      ).not.toBeInTheDocument();

      // Click to expand
      await user.click(screen.getByText("Google"));

      // Now service checkboxes should be visible
      expect(
        screen.getByText("Select which Google services to connect:")
      ).toBeInTheDocument();
    });
  });

  describe("expanded state", () => {
    it("should render all Google services", async () => {
      const user = userEvent.setup();
      render(<GoogleSourceCard {...defaultProps} />);

      await user.click(screen.getByText("Google"));

      expect(screen.getByText("Gmail")).toBeInTheDocument();
      expect(screen.getByText("Email messages and contacts")).toBeInTheDocument();
      expect(screen.getByText("Calendar")).toBeInTheDocument();
      expect(screen.getByText("Events and meetings")).toBeInTheDocument();
      expect(screen.getByText("Contacts")).toBeInTheDocument();
      expect(screen.getByText("Contact information")).toBeInTheDocument();
    });

    it("should render connect button when not all connected", async () => {
      const user = userEvent.setup();
      render(<GoogleSourceCard {...defaultProps} />);

      await user.click(screen.getByText("Google"));

      expect(
        screen.getByRole("button", { name: /connect with google/i })
      ).toBeInTheDocument();
    });

    it("should hide connect button when all services connected", async () => {
      const user = userEvent.setup();
      render(
        <GoogleSourceCard
          {...defaultProps}
          connectedServices={["gmail", "calendar", "contacts"]}
        />
      );

      await user.click(screen.getByText("Google"));

      expect(
        screen.queryByRole("button", { name: /connect with google/i })
      ).not.toBeInTheDocument();
    });

    it("should collapse when header clicked again", async () => {
      const user = userEvent.setup();
      render(<GoogleSourceCard {...defaultProps} />);

      // Expand
      await user.click(screen.getByText("Google"));
      expect(
        screen.getByText("Select which Google services to connect:")
      ).toBeInTheDocument();

      // Collapse
      await user.click(screen.getByText("Google"));
      expect(
        screen.queryByText("Select which Google services to connect:")
      ).not.toBeInTheDocument();
    });
  });

  describe("service selection", () => {
    it("should call onServicesChange when service is selected", async () => {
      const user = userEvent.setup();
      const onServicesChange = vi.fn();
      render(
        <GoogleSourceCard
          {...defaultProps}
          onServicesChange={onServicesChange}
        />
      );

      await user.click(screen.getByText("Google"));

      // Click on Gmail label to toggle
      const gmailLabel = screen.getByText("Gmail").closest("label");
      await user.click(gmailLabel!);

      expect(onServicesChange).toHaveBeenCalledWith(["gmail"]);
    });

    it("should call onServicesChange with removed service when deselected", async () => {
      const user = userEvent.setup();
      const onServicesChange = vi.fn();
      render(
        <GoogleSourceCard
          {...defaultProps}
          selectedServices={["gmail", "calendar"]}
          onServicesChange={onServicesChange}
        />
      );

      await user.click(screen.getByText("Google"));

      // Click on Gmail label to deselect
      const gmailLabel = screen.getByText("Gmail").closest("label");
      await user.click(gmailLabel!);

      expect(onServicesChange).toHaveBeenCalledWith(["calendar"]);
    });

    it("should not allow toggling connected services", async () => {
      const user = userEvent.setup();
      const onServicesChange = vi.fn();
      render(
        <GoogleSourceCard
          {...defaultProps}
          connectedServices={["gmail"]}
          onServicesChange={onServicesChange}
        />
      );

      await user.click(screen.getByText("Google"));

      // Click on connected Gmail label
      const gmailLabel = screen.getByText("Gmail").closest("label");
      await user.click(gmailLabel!);

      // Should not call onServicesChange for connected service
      expect(onServicesChange).not.toHaveBeenCalled();
    });

    it("should show connected indicator for connected services", async () => {
      const user = userEvent.setup();
      render(
        <GoogleSourceCard {...defaultProps} connectedServices={["gmail"]} />
      );

      await user.click(screen.getByText("Google"));

      // Gmail should show "Connected" text
      const gmailLabel = screen.getByText("Gmail").closest("label");
      expect(gmailLabel).toContainHTML("Connected");
    });

    it("should highlight selected but not connected services", async () => {
      const user = userEvent.setup();
      const { container } = render(
        <GoogleSourceCard {...defaultProps} selectedServices={["calendar"]} />
      );

      await user.click(screen.getByText("Google"));

      // Calendar label should have selected styling
      const calendarLabel = screen.getByText("Calendar").closest("label");
      expect(calendarLabel).toHaveClass("bg-primary/10");
    });
  });

  describe("connect button behavior", () => {
    it("should call onConnect when connect button clicked", async () => {
      const user = userEvent.setup();
      const onConnect = vi.fn();
      render(
        <GoogleSourceCard
          {...defaultProps}
          selectedServices={["gmail"]}
          onConnect={onConnect}
        />
      );

      await user.click(screen.getByText("Google"));
      await user.click(
        screen.getByRole("button", { name: /connect with google/i })
      );

      expect(onConnect).toHaveBeenCalled();
    });

    it("should disable connect button when no new services selected", async () => {
      const user = userEvent.setup();
      render(<GoogleSourceCard {...defaultProps} selectedServices={[]} />);

      await user.click(screen.getByText("Google"));

      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).toBeDisabled();
    });

    it("should disable connect button when all selected are already connected", async () => {
      const user = userEvent.setup();
      render(
        <GoogleSourceCard
          {...defaultProps}
          selectedServices={["gmail"]}
          connectedServices={["gmail"]}
        />
      );

      await user.click(screen.getByText("Google"));

      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).toBeDisabled();
    });

    it("should enable connect button when new services are selected", async () => {
      const user = userEvent.setup();
      render(
        <GoogleSourceCard
          {...defaultProps}
          selectedServices={["calendar"]}
          connectedServices={["gmail"]}
        />
      );

      await user.click(screen.getByText("Google"));

      const connectButton = screen.getByRole("button", {
        name: /connect with google/i,
      });
      expect(connectButton).not.toBeDisabled();
    });
  });

  describe("connecting state", () => {
    it("should show loading spinner when connecting", async () => {
      const user = userEvent.setup();
      const { container } = render(
        <GoogleSourceCard
          {...defaultProps}
          selectedServices={["gmail"]}
          isConnecting={true}
        />
      );

      await user.click(screen.getByText("Google"));

      // Should show "Redirecting to Google..." text
      expect(screen.getByText(/redirecting to google/i)).toBeInTheDocument();

      // Should have a spinner (animate-spin class)
      const spinner = container.querySelector(".animate-spin");
      expect(spinner).toBeInTheDocument();
    });

    it("should disable connect button when connecting", async () => {
      const user = userEvent.setup();
      render(
        <GoogleSourceCard
          {...defaultProps}
          selectedServices={["gmail"]}
          isConnecting={true}
        />
      );

      await user.click(screen.getByText("Google"));

      const connectButton = screen.getByRole("button", {
        name: /redirecting to google/i,
      });
      expect(connectButton).toBeDisabled();
    });
  });

  describe("visual indicators", () => {
    it("should rotate chevron icon when expanded", async () => {
      const user = userEvent.setup();
      const { container } = render(<GoogleSourceCard {...defaultProps} />);

      // Initially, chevron should not be rotated
      const chevron = container.querySelector(".transition-transform");
      expect(chevron).not.toHaveClass("rotate-180");

      // Expand
      await user.click(screen.getByText("Google"));

      // Chevron should be rotated
      expect(chevron).toHaveClass("rotate-180");
    });

    it("should show checkmark for selected services", async () => {
      const user = userEvent.setup();
      const { container } = render(
        <GoogleSourceCard {...defaultProps} selectedServices={["gmail"]} />
      );

      await user.click(screen.getByText("Google"));

      // There should be a check icon in the Gmail checkbox area
      const gmailLabel = screen.getByText("Gmail").closest("label");
      const checkIcon = gmailLabel?.querySelector("svg");
      expect(checkIcon).toBeInTheDocument();
    });
  });
});
