/**
 * Tests for SyncProgressIndicator component.
 */

import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SyncProgressIndicator } from "../SyncProgressIndicator";

describe("SyncProgressIndicator", () => {
  const defaultProps = {
    isSyncing: false,
    isComplete: false,
    hasErrors: false,
    totalSources: 3,
    sourcesCompleted: 0,
    sourcesError: 0,
  };

  describe("waiting state (no sources)", () => {
    it("should show waiting message when no sources connected", () => {
      render(<SyncProgressIndicator {...defaultProps} totalSources={0} />);

      expect(screen.getByText("Waiting for data sources...")).toBeInTheDocument();
      expect(
        screen.getByText("Connect a source to start syncing")
      ).toBeInTheDocument();
    });

    it("should show spinner when waiting for sources", () => {
      const { container } = render(
        <SyncProgressIndicator {...defaultProps} totalSources={0} />
      );

      const spinner = container.querySelector(".animate-spin");
      expect(spinner).toBeInTheDocument();
    });
  });

  describe("syncing state", () => {
    it("should show syncing message when isSyncing is true", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          isSyncing={true}
          sourcesCompleted={1}
        />
      );

      expect(screen.getByText("Syncing your data...")).toBeInTheDocument();
      expect(screen.getByText("1 of 3 sources complete")).toBeInTheDocument();
    });

    it("should show spinner when syncing", () => {
      const { container } = render(
        <SyncProgressIndicator {...defaultProps} isSyncing={true} />
      );

      const spinner = container.querySelector(".animate-spin");
      expect(spinner).toBeInTheDocument();
    });

    it("should update completed count during sync", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          isSyncing={true}
          sourcesCompleted={2}
        />
      );

      expect(screen.getByText("2 of 3 sources complete")).toBeInTheDocument();
    });

    it("should use singular 'source' for single source", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          isSyncing={true}
          totalSources={1}
          sourcesCompleted={0}
        />
      );

      expect(screen.getByText("0 of 1 source complete")).toBeInTheDocument();
    });
  });

  describe("complete state", () => {
    it("should show success message when complete without errors", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          isComplete={true}
          sourcesCompleted={3}
        />
      );

      expect(screen.getByText("Sync complete!")).toBeInTheDocument();
      expect(
        screen.getByText("3 sources synced successfully")
      ).toBeInTheDocument();
    });

    it("should show checkmark icon when complete", () => {
      const { container } = render(
        <SyncProgressIndicator
          {...defaultProps}
          isComplete={true}
          sourcesCompleted={3}
        />
      );

      // Should have green background for the icon container
      const iconContainer = container.querySelector(".bg-green-500\\/10");
      expect(iconContainer).toBeInTheDocument();
    });

    it("should use singular 'source' for single source success", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          isComplete={true}
          totalSources={1}
          sourcesCompleted={1}
        />
      );

      expect(screen.getByText("1 source synced successfully")).toBeInTheDocument();
    });
  });

  describe("error state", () => {
    it("should show error message when hasErrors is true", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          hasErrors={true}
          sourcesCompleted={2}
          sourcesError={1}
        />
      );

      expect(screen.getByText("Sync completed with issues")).toBeInTheDocument();
      expect(screen.getByText(/2 sources synced, 1 had errors/)).toBeInTheDocument();
    });

    it("should show warning icon when there are errors", () => {
      const { container } = render(
        <SyncProgressIndicator
          {...defaultProps}
          hasErrors={true}
          sourcesError={1}
        />
      );

      // Should have yellow/warning background for the icon container
      const iconContainer = container.querySelector(".bg-yellow-500\\/10");
      expect(iconContainer).toBeInTheDocument();
    });

    it("should use singular 'source' for single source with errors", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          hasErrors={true}
          totalSources={2}
          sourcesCompleted={1}
          sourcesError={1}
        />
      );

      expect(screen.getByText(/1 source synced, 1 had errors/)).toBeInTheDocument();
    });

    it("should handle multiple errors", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          hasErrors={true}
          totalSources={5}
          sourcesCompleted={2}
          sourcesError={3}
        />
      );

      expect(
        screen.getByText(/2 sources synced, 3 had errors/)
      ).toBeInTheDocument();
    });
  });

  describe("fallback state", () => {
    it("should show checking status when no clear state", () => {
      // This tests the fallback case when none of the conditions match
      // In practice this shouldn't happen but the component handles it
      render(
        <SyncProgressIndicator
          isSyncing={false}
          isComplete={false}
          hasErrors={false}
          totalSources={3}
          sourcesCompleted={1}
          sourcesError={0}
        />
      );

      expect(screen.getByText("Checking sync status...")).toBeInTheDocument();
    });
  });

  describe("className prop", () => {
    it("should apply custom className", () => {
      const { container } = render(
        <SyncProgressIndicator
          {...defaultProps}
          isSyncing={true}
          className="custom-class"
        />
      );

      const wrapper = container.querySelector(".custom-class");
      expect(wrapper).toBeInTheDocument();
    });
  });

  describe("visual styling", () => {
    it("should have primary spinner color when syncing", () => {
      const { container } = render(
        <SyncProgressIndicator {...defaultProps} isSyncing={true} />
      );

      const spinner = container.querySelector(".text-primary");
      expect(spinner).toBeInTheDocument();
    });

    it("should have green success color when complete", () => {
      const { container } = render(
        <SyncProgressIndicator {...defaultProps} isComplete={true} />
      );

      const successIcon = container.querySelector(".text-green-500");
      expect(successIcon).toBeInTheDocument();
    });

    it("should have yellow warning color when errors", () => {
      const { container } = render(
        <SyncProgressIndicator {...defaultProps} hasErrors={true} />
      );

      const warningIcon = container.querySelector(".text-yellow-500");
      expect(warningIcon).toBeInTheDocument();
    });
  });

  describe("edge cases", () => {
    it("should handle zero completed with errors gracefully", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          hasErrors={true}
          totalSources={3}
          sourcesCompleted={0}
          sourcesError={3}
        />
      );

      expect(
        screen.getByText(/0 sources synced, 3 had errors/)
      ).toBeInTheDocument();
    });

    it("should handle large numbers", () => {
      render(
        <SyncProgressIndicator
          {...defaultProps}
          isSyncing={true}
          totalSources={100}
          sourcesCompleted={50}
        />
      );

      expect(screen.getByText("50 of 100 sources complete")).toBeInTheDocument();
    });
  });
});
