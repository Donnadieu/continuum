/**
 * Tests for ConnectedSourcesList component.
 */

import "@testing-library/jest-dom";
import { render, screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ConnectedSourcesList } from "../ConnectedSourcesList";
import type { DataSource } from "@/types";
import type { SourceConfig } from "@/config/sources";

// Mock date-fns to avoid timezone issues
vi.mock("date-fns", () => ({
  format: vi.fn(() => "Jan 15, 2024"),
  formatDistanceToNow: vi.fn(() => "2 hours ago"),
}));

// Mock SourceIcons
vi.mock("../SourceIcons", () => ({
  getSourceIcon: vi.fn(() => {
    const MockIcon = ({ className }: { className?: string }) => (
      <svg data-testid="source-icon" className={className} />
    );
    return MockIcon;
  }),
}));

// Mock sources config
vi.mock("@/config/sources", () => ({
  getSourceByType: vi.fn((sourceType: string) => {
    const sources: Record<string, SourceConfig> = {
      google_gmail: {
        id: "gmail",
        name: "Gmail",
        description: "Email service",
        category: "communication",
        provider: "google",
        iconColor: "red-500",
        available: true,
        sourceType: "google_gmail",
      },
      google_calendar: {
        id: "google_calendar",
        name: "Google Calendar",
        description: "Calendar service",
        category: "communication",
        provider: "google",
        iconColor: "blue-500",
        available: true,
        sourceType: "google_calendar",
      },
      linkedin_import: {
        id: "linkedin",
        name: "LinkedIn",
        description: "Professional network",
        category: "social_professional",
        provider: "linkedin",
        iconColor: "blue-700",
        available: true,
        sourceType: "linkedin_import",
      },
    };
    return sources[sourceType];
  }),
}));

describe("ConnectedSourcesList", () => {
  const createDataSource = (
    overrides: Partial<DataSource> = {}
  ): DataSource => ({
    id: "ds-1",
    sourceType: "google_gmail",
    syncStatus: "completed",
    createdAt: "2024-01-15T10:00:00Z",
    lastSyncAt: "2024-01-15T14:00:00Z",
    ...overrides,
  });

  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("loading state", () => {
    it("should show loading spinner when isLoading is true", () => {
      const { container } = render(
        <ConnectedSourcesList
          connectedSources={undefined}
          isLoading={true}
        />
      );

      expect(screen.getByText("Loading connected sources...")).toBeInTheDocument();
      const spinner = container.querySelector(".animate-spin");
      expect(spinner).toBeInTheDocument();
    });

    it("should show heading even when loading", () => {
      render(
        <ConnectedSourcesList
          connectedSources={undefined}
          isLoading={true}
        />
      );

      expect(screen.getByText("Connected Sources")).toBeInTheDocument();
    });
  });

  describe("empty state", () => {
    it("should show empty message when no sources connected", () => {
      render(
        <ConnectedSourcesList
          connectedSources={[]}
          isLoading={false}
        />
      );

      expect(
        screen.getByText(/no sources connected yet/i)
      ).toBeInTheDocument();
    });

    it("should show empty message when connectedSources is undefined", () => {
      render(
        <ConnectedSourcesList
          connectedSources={undefined}
          isLoading={false}
        />
      );

      expect(
        screen.getByText(/no sources connected yet/i)
      ).toBeInTheDocument();
    });

    it("should show call to action in empty state", () => {
      render(
        <ConnectedSourcesList
          connectedSources={[]}
          isLoading={false}
        />
      );

      expect(
        screen.getByText(/connect your first data source/i)
      ).toBeInTheDocument();
    });
  });

  describe("connected sources display", () => {
    it("should render source name", () => {
      const sources = [createDataSource()];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("Gmail")).toBeInTheDocument();
    });

    it("should render source icon", () => {
      const sources = [createDataSource()];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByTestId("source-icon")).toBeInTheDocument();
    });

    it("should show connection date", () => {
      const sources = [createDataSource()];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText(/connected jan 15, 2024/i)).toBeInTheDocument();
    });

    it("should show last sync time when available", () => {
      const sources = [createDataSource({ lastSyncAt: "2024-01-15T14:00:00Z" })];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText(/last synced 2 hours ago/i)).toBeInTheDocument();
    });

    it("should not show last sync time when null", () => {
      const sources = [createDataSource({ lastSyncAt: null })];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.queryByText(/last synced/i)).not.toBeInTheDocument();
    });

    it("should show connected count badge", () => {
      const sources = [
        createDataSource({ id: "ds-1", sourceType: "google_gmail" }),
        createDataSource({ id: "ds-2", sourceType: "google_calendar" }),
      ];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("2 connected")).toBeInTheDocument();
    });

    it("should render multiple sources", () => {
      const sources = [
        createDataSource({ id: "ds-1", sourceType: "google_gmail" }),
        createDataSource({ id: "ds-2", sourceType: "google_calendar" }),
      ];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("Gmail")).toBeInTheDocument();
      expect(screen.getByText("Google Calendar")).toBeInTheDocument();
    });

    it("should filter out sources without matching config", () => {
      const sources = [
        createDataSource({ id: "ds-1", sourceType: "google_gmail" }),
        createDataSource({ id: "ds-2", sourceType: "unknown_source" }),
      ];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("Gmail")).toBeInTheDocument();
      expect(screen.getByText("1 connected")).toBeInTheDocument();
    });
  });

  describe("sync status badges", () => {
    it("should show Synced badge for completed status", () => {
      const sources = [createDataSource({ syncStatus: "completed" })];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("Synced")).toBeInTheDocument();
    });

    it("should show Syncing badge with spinner for syncing status", () => {
      const sources = [createDataSource({ syncStatus: "syncing" })];
      const { container } = render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("Syncing")).toBeInTheDocument();
      // Check for spinner in badge area
      const badge = screen.getByText("Syncing").closest("div");
      expect(badge?.querySelector(".animate-spin")).toBeInTheDocument();
    });

    it("should show Error badge for error status", () => {
      const sources = [createDataSource({ syncStatus: "error" })];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("Error")).toBeInTheDocument();
    });

    it("should show Pending badge for pending status", () => {
      const sources = [createDataSource({ syncStatus: "pending" })];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("Pending")).toBeInTheDocument();
    });

    it("should show Pending badge for unknown status", () => {
      const sources = [createDataSource({ syncStatus: "unknown" as DataSource["syncStatus"] })];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      expect(screen.getByText("Pending")).toBeInTheDocument();
    });
  });

  describe("disconnect button", () => {
    it("should render disconnect button for each source", () => {
      const sources = [createDataSource()];
      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
          onDisconnect={vi.fn()}
        />
      );

      expect(
        screen.getByRole("button", { name: /disconnect/i })
      ).toBeInTheDocument();
    });

    it("should call onDisconnect with source config and data source when clicked", async () => {
      const user = userEvent.setup();
      const onDisconnect = vi.fn();
      const sources = [createDataSource()];

      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
          onDisconnect={onDisconnect}
        />
      );

      await user.click(screen.getByRole("button", { name: /disconnect/i }));

      expect(onDisconnect).toHaveBeenCalledTimes(1);
      expect(onDisconnect).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "Gmail",
          sourceType: "google_gmail",
        }),
        expect.objectContaining({
          id: "ds-1",
          sourceType: "google_gmail",
        })
      );
    });

    it("should not throw if onDisconnect is not provided", async () => {
      const user = userEvent.setup();
      const sources = [createDataSource()];

      render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      // Should not throw when clicking without handler
      await expect(
        user.click(screen.getByRole("button", { name: /disconnect/i }))
      ).resolves.not.toThrow();
    });
  });

  describe("styling", () => {
    it("should apply custom className", () => {
      const { container } = render(
        <ConnectedSourcesList
          connectedSources={[]}
          isLoading={false}
          className="custom-class"
        />
      );

      const wrapper = container.firstChild;
      expect(wrapper).toHaveClass("custom-class");
    });

    it("should render Synced badge in green styling", () => {
      const sources = [createDataSource({ syncStatus: "completed" })];
      const { container } = render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      // Badge uses outline variant with green colors
      const badge = screen.getByText("Synced");
      expect(badge).toBeInTheDocument();
      // Check parent has green styling
      expect(container.innerHTML).toContain("green");
    });

    it("should render Syncing badge in blue styling", () => {
      const sources = [createDataSource({ syncStatus: "syncing" })];
      const { container } = render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      const badge = screen.getByText("Syncing");
      expect(badge).toBeInTheDocument();
      // Check parent has blue styling
      expect(container.innerHTML).toContain("blue");
    });

    it("should render Error badge in red styling", () => {
      const sources = [createDataSource({ syncStatus: "error" })];
      const { container } = render(
        <ConnectedSourcesList
          connectedSources={sources}
          isLoading={false}
        />
      );

      const badge = screen.getByText("Error");
      expect(badge).toBeInTheDocument();
      // Check parent has red styling
      expect(container.innerHTML).toContain("red");
    });
  });
});
