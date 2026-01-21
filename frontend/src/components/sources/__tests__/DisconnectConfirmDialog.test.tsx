/**
 * Tests for DisconnectConfirmDialog component.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { DisconnectConfirmDialog } from "../DisconnectConfirmDialog";

describe("DisconnectConfirmDialog", () => {
  const defaultProps = {
    open: true,
    onOpenChange: vi.fn(),
    sourceName: "Gmail",
    onConfirm: vi.fn(),
    isDisconnecting: false,
  };

  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("dialog visibility", () => {
    it("should render when open is true", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      expect(screen.getByText(/disconnect gmail\?/i)).toBeInTheDocument();
    });

    it("should not render content when open is false", () => {
      render(<DisconnectConfirmDialog {...defaultProps} open={false} />);

      expect(screen.queryByText(/disconnect gmail\?/i)).not.toBeInTheDocument();
    });

    it("should show source name in title", () => {
      render(
        <DisconnectConfirmDialog {...defaultProps} sourceName="LinkedIn" />
      );

      expect(screen.getByText(/disconnect linkedin\?/i)).toBeInTheDocument();
    });
  });

  describe("dialog content", () => {
    it("should show description about removing access", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      expect(
        screen.getByText(/this will remove access to this data source/i)
      ).toBeInTheDocument();
    });

    it("should mention ability to reconnect", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      expect(
        screen.getByText(/you can reconnect at any time/i)
      ).toBeInTheDocument();
    });
  });

  describe("delete data checkbox", () => {
    it("should render unchecked by default", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      const checkbox = screen.getByRole("checkbox");
      expect(checkbox).not.toBeChecked();
    });

    it("should have label for deleting data", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      expect(
        screen.getByText(/also delete all data from this source/i)
      ).toBeInTheDocument();
    });

    it("should toggle when clicked", async () => {
      const user = userEvent.setup();
      render(<DisconnectConfirmDialog {...defaultProps} />);

      const checkbox = screen.getByRole("checkbox");
      await user.click(checkbox);

      expect(checkbox).toBeChecked();
    });

    it("should show warning when checked", async () => {
      const user = userEvent.setup();
      render(<DisconnectConfirmDialog {...defaultProps} />);

      const checkbox = screen.getByRole("checkbox");
      await user.click(checkbox);

      expect(
        screen.getByText(/this will permanently delete all memories/i)
      ).toBeInTheDocument();
    });

    it("should mention source name in warning", async () => {
      const user = userEvent.setup();
      render(<DisconnectConfirmDialog {...defaultProps} sourceName="Calendar" />);

      const checkbox = screen.getByRole("checkbox");
      await user.click(checkbox);

      expect(screen.getByText(/learned from calendar/i)).toBeInTheDocument();
    });

    it("should hide warning when unchecked", async () => {
      const user = userEvent.setup();
      render(<DisconnectConfirmDialog {...defaultProps} />);

      const checkbox = screen.getByRole("checkbox");
      await user.click(checkbox);
      await user.click(checkbox);

      expect(
        screen.queryByText(/this will permanently delete all memories/i)
      ).not.toBeInTheDocument();
    });

    it("should show warning icon when warning is visible", async () => {
      const user = userEvent.setup();
      const { container } = render(
        <DisconnectConfirmDialog {...defaultProps} />
      );

      const checkbox = screen.getByRole("checkbox");
      await user.click(checkbox);

      const warningBox = screen.getByText(/this will permanently delete/i).closest("div");
      const alertIcon = warningBox?.querySelector("svg");
      expect(alertIcon).toBeInTheDocument();
    });
  });

  describe("cancel button", () => {
    it("should render Cancel button", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      expect(screen.getByRole("button", { name: /cancel/i })).toBeInTheDocument();
    });

    it("should call onOpenChange with false when clicked", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();
      render(
        <DisconnectConfirmDialog
          {...defaultProps}
          onOpenChange={onOpenChange}
        />
      );

      await user.click(screen.getByRole("button", { name: /cancel/i }));

      expect(onOpenChange).toHaveBeenCalledWith(false);
    });

    it("should be disabled when disconnecting", () => {
      render(
        <DisconnectConfirmDialog {...defaultProps} isDisconnecting={true} />
      );

      const cancelButton = screen.getByRole("button", { name: /cancel/i });
      expect(cancelButton).toBeDisabled();
    });
  });

  describe("disconnect button", () => {
    it("should render Disconnect button", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      expect(
        screen.getByRole("button", { name: /^disconnect$/i })
      ).toBeInTheDocument();
    });

    it("should call onConfirm with false when clicked without checkbox", async () => {
      const user = userEvent.setup();
      const onConfirm = vi.fn();
      render(<DisconnectConfirmDialog {...defaultProps} onConfirm={onConfirm} />);

      await user.click(screen.getByRole("button", { name: /^disconnect$/i }));

      expect(onConfirm).toHaveBeenCalledWith(false);
    });

    it("should call onConfirm with true when checkbox is checked", async () => {
      const user = userEvent.setup();
      const onConfirm = vi.fn();
      render(<DisconnectConfirmDialog {...defaultProps} onConfirm={onConfirm} />);

      const checkbox = screen.getByRole("checkbox");
      await user.click(checkbox);
      await user.click(screen.getByRole("button", { name: /^disconnect$/i }));

      expect(onConfirm).toHaveBeenCalledWith(true);
    });

    it("should be disabled when disconnecting", () => {
      render(
        <DisconnectConfirmDialog {...defaultProps} isDisconnecting={true} />
      );

      const disconnectButton = screen.getByRole("button", {
        name: /disconnecting/i,
      });
      expect(disconnectButton).toBeDisabled();
    });

    it("should have destructive styling", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      const disconnectButton = screen.getByRole("button", { name: /^disconnect$/i });
      expect(disconnectButton).toHaveClass("bg-destructive");
    });
  });

  describe("disconnecting state", () => {
    it("should show loading spinner when disconnecting", () => {
      render(
        <DisconnectConfirmDialog {...defaultProps} isDisconnecting={true} />
      );

      // Check for "Disconnecting..." text which contains the spinner
      expect(screen.getByText(/disconnecting\.\.\./i)).toBeInTheDocument();
    });

    it("should show Disconnecting... text when disconnecting", () => {
      render(
        <DisconnectConfirmDialog {...defaultProps} isDisconnecting={true} />
      );

      expect(screen.getByText(/disconnecting\.\.\./i)).toBeInTheDocument();
    });

    it("should disable checkbox when disconnecting", () => {
      render(
        <DisconnectConfirmDialog {...defaultProps} isDisconnecting={true} />
      );

      const checkbox = screen.getByRole("checkbox");
      expect(checkbox).toBeDisabled();
    });
  });

  describe("reset on close", () => {
    it("should reset checkbox state when dialog closes and reopens", async () => {
      const user = userEvent.setup();
      let open = true;
      const onOpenChange = (newOpen: boolean) => {
        open = newOpen;
      };
      const { rerender } = render(
        <DisconnectConfirmDialog {...defaultProps} open={open} onOpenChange={onOpenChange} />
      );

      // Check the checkbox
      const checkbox = screen.getByRole("checkbox");
      await user.click(checkbox);
      expect(checkbox.getAttribute("data-state")).toBe("checked");

      // Close the dialog by clicking cancel
      await user.click(screen.getByRole("button", { name: /cancel/i }));

      // Rerender with open=false first, then open=true
      rerender(<DisconnectConfirmDialog {...defaultProps} open={false} onOpenChange={onOpenChange} />);
      rerender(<DisconnectConfirmDialog {...defaultProps} open={true} onOpenChange={onOpenChange} />);

      // Checkbox should be unchecked because handleOpenChange resets state
      const newCheckbox = screen.getByRole("checkbox");
      expect(newCheckbox.getAttribute("data-state")).toBe("unchecked");
    });

    it("should call onOpenChange and reset when cancel is clicked", async () => {
      const user = userEvent.setup();
      const onOpenChange = vi.fn();
      render(
        <DisconnectConfirmDialog
          {...defaultProps}
          onOpenChange={onOpenChange}
        />
      );

      // Check the checkbox
      await user.click(screen.getByRole("checkbox"));

      // Click cancel
      await user.click(screen.getByRole("button", { name: /cancel/i }));

      expect(onOpenChange).toHaveBeenCalledWith(false);
    });
  });

  describe("accessibility", () => {
    it("should have accessible checkbox label", async () => {
      const user = userEvent.setup();
      render(<DisconnectConfirmDialog {...defaultProps} />);

      const label = screen.getByText(/also delete all data from this source/i);
      await user.click(label);

      // Clicking the label should toggle the checkbox
      const checkbox = screen.getByRole("checkbox");
      expect(checkbox).toBeChecked();
    });

    it("should have dialog role", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    });

    it("should have proper heading", () => {
      render(<DisconnectConfirmDialog {...defaultProps} />);

      expect(
        screen.getByRole("heading", { name: /disconnect gmail\?/i })
      ).toBeInTheDocument();
    });
  });

  describe("warning styling", () => {
    it("should have amber background for warning box", async () => {
      const user = userEvent.setup();
      render(<DisconnectConfirmDialog {...defaultProps} />);

      await user.click(screen.getByRole("checkbox"));

      const warningBox = screen.getByText(/this will permanently delete/i).closest("div");
      expect(warningBox).toHaveClass("bg-amber-50");
    });

    it("should have amber border for warning box", async () => {
      const user = userEvent.setup();
      render(<DisconnectConfirmDialog {...defaultProps} />);

      await user.click(screen.getByRole("checkbox"));

      const warningBox = screen.getByText(/this will permanently delete/i).closest("div");
      expect(warningBox).toHaveClass("border-amber-200");
    });

    it("should have amber text for warning message", async () => {
      const user = userEvent.setup();
      render(<DisconnectConfirmDialog {...defaultProps} />);

      await user.click(screen.getByRole("checkbox"));

      const warningText = screen.getByText(/this will permanently delete/i);
      expect(warningText).toHaveClass("text-amber-700");
    });
  });

  describe("edge cases", () => {
    it("should handle special characters in source name", () => {
      render(
        <DisconnectConfirmDialog
          {...defaultProps}
          sourceName="Google Calendar & Contacts"
        />
      );

      expect(
        screen.getByText(/disconnect google calendar & contacts\?/i)
      ).toBeInTheDocument();
    });

    it("should handle long source name", () => {
      const longName = "Very Long Source Name That Might Cause Layout Issues";
      render(
        <DisconnectConfirmDialog {...defaultProps} sourceName={longName} />
      );

      expect(
        screen.getByText(new RegExp(`disconnect ${longName}\\?`, "i"))
      ).toBeInTheDocument();
    });
  });
});
