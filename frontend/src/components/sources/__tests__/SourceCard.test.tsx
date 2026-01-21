/**
 * Tests for SourceCard component.
 */

import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { SourceCard } from "../SourceCard";
import type { SourceConfig } from "@/config/sources";
import type { DataSource } from "@/types";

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

describe("SourceCard", () => {
  const createSourceConfig = (
    overrides: Partial<SourceConfig> = {}
  ): SourceConfig => ({
    id: "gmail",
    name: "Gmail",
    description: "Import emails and contacts",
    category: "communication",
    provider: "google",
    iconColor: "red-500",
    available: true,
    sourceType: "google_gmail",
    ...overrides,
  });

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

  describe("available state", () => {
    it("should render source name", () => {
      const source = createSourceConfig();
      render(<SourceCard source={source} />);

      expect(screen.getByText("Gmail")).toBeInTheDocument();
    });

    it("should render source description", () => {
      const source = createSourceConfig();
      render(<SourceCard source={source} />);

      expect(screen.getByText("Import emails and contacts")).toBeInTheDocument();
    });

    it("should render source icon", () => {
      const source = createSourceConfig();
      render(<SourceCard source={source} />);

      expect(screen.getByTestId("source-icon")).toBeInTheDocument();
    });

    it("should render Connect button", () => {
      const source = createSourceConfig();
      render(<SourceCard source={source} />);

      expect(screen.getByRole("button", { name: /connect/i })).toBeInTheDocument();
    });

    it("should call onConnect when card is clicked", async () => {
      const user = userEvent.setup();
      const onConnect = vi.fn();
      const source = createSourceConfig();
      const { container } = render(<SourceCard source={source} onConnect={onConnect} />);

      // The card is the first div child with shadcn-card class
      const card = container.querySelector(".shadcn-card");
      await user.click(card!);

      expect(onConnect).toHaveBeenCalledWith(source);
    });

    it("should have cursor-pointer style", () => {
      const source = createSourceConfig();
      const { container } = render(<SourceCard source={source} />);

      const card = container.querySelector(".shadcn-card");
      expect(card).toHaveClass("cursor-pointer");
    });

    it("should have hover effect classes", () => {
      const source = createSourceConfig();
      const { container } = render(<SourceCard source={source} />);

      const card = container.querySelector(".shadcn-card");
      expect(card).toHaveClass("hover:border-primary/50");
      expect(card).toHaveClass("hover:shadow-md");
    });

    it("should not show status badges for available state", () => {
      const source = createSourceConfig();
      render(<SourceCard source={source} />);

      expect(screen.queryByText("Connected")).not.toBeInTheDocument();
      expect(screen.queryByText("Coming Soon")).not.toBeInTheDocument();
    });
  });

  describe("connected state", () => {
    it("should show Connected badge", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource();
      render(<SourceCard source={source} connectedSource={dataSource} />);

      expect(screen.getByText("Connected")).toBeInTheDocument();
    });

    it("should show Disconnect button", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource();
      render(<SourceCard source={source} connectedSource={dataSource} />);

      expect(screen.getByRole("button", { name: /disconnect/i })).toBeInTheDocument();
    });

    it("should not show Connect button", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource();
      render(<SourceCard source={source} connectedSource={dataSource} />);

      // Should have Disconnect, not Connect
      const buttons = screen.getAllByRole("button");
      const buttonTexts = buttons.map((b) => b.textContent);
      expect(buttonTexts).toContain("Disconnect");
      expect(buttonTexts).not.toContain("Connect");
    });

    it("should call onDisconnect when disconnect is clicked", async () => {
      const user = userEvent.setup();
      const onDisconnect = vi.fn();
      const source = createSourceConfig();
      const dataSource = createDataSource();
      render(
        <SourceCard
          source={source}
          connectedSource={dataSource}
          onDisconnect={onDisconnect}
        />
      );

      await user.click(screen.getByRole("button", { name: /disconnect/i }));

      expect(onDisconnect).toHaveBeenCalledWith(source, dataSource);
    });

    it("should not call onConnect when card is clicked in connected state", async () => {
      const user = userEvent.setup();
      const onConnect = vi.fn();
      const source = createSourceConfig();
      const dataSource = createDataSource();
      const { container } = render(
        <SourceCard
          source={source}
          connectedSource={dataSource}
          onConnect={onConnect}
        />
      );

      const card = container.querySelector(".shadcn-card");
      await user.click(card!);

      expect(onConnect).not.toHaveBeenCalled();
    });

    it("should have green border styling", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource();
      const { container } = render(<SourceCard source={source} connectedSource={dataSource} />);

      const card = container.querySelector(".shadcn-card");
      expect(card).toHaveClass("border-green-500/30");
    });

    it("should show last sync time when available", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ lastSyncAt: "2024-01-15T14:00:00Z" });
      render(<SourceCard source={source} connectedSource={dataSource} />);

      expect(screen.getByText("2 hours ago")).toBeInTheDocument();
    });
  });

  describe("coming_soon state", () => {
    it("should show Coming Soon badge and button", () => {
      const source = createSourceConfig({ available: false });
      render(<SourceCard source={source} />);

      // Both badge and button show "Coming Soon"
      const comingSoonElements = screen.getAllByText("Coming Soon");
      expect(comingSoonElements.length).toBe(2);
    });

    it("should have disabled Coming Soon button", () => {
      const source = createSourceConfig({ available: false });
      render(<SourceCard source={source} />);

      const button = screen.getByRole("button", { name: /coming soon/i });
      expect(button).toBeDisabled();
    });

    it("should have cursor-not-allowed style", () => {
      const source = createSourceConfig({ available: false });
      const { container } = render(<SourceCard source={source} />);

      const card = container.querySelector(".shadcn-card");
      expect(card).toHaveClass("cursor-not-allowed");
    });

    it("should have opacity class for muted appearance", () => {
      const source = createSourceConfig({ available: false });
      const { container } = render(<SourceCard source={source} />);

      const card = container.querySelector(".shadcn-card");
      expect(card).toHaveClass("opacity-60");
    });

    it("should not call onConnect when clicked", async () => {
      const user = userEvent.setup();
      const onConnect = vi.fn();
      const source = createSourceConfig({ available: false });
      const { container } = render(<SourceCard source={source} onConnect={onConnect} />);

      const card = container.querySelector(".shadcn-card");
      await user.click(card!);

      expect(onConnect).not.toHaveBeenCalled();
    });

    it("should have muted icon background", () => {
      const source = createSourceConfig({ available: false });
      render(<SourceCard source={source} />);

      const iconContainer = screen.getByTestId("source-icon").parentElement;
      expect(iconContainer).toHaveClass("bg-muted");
    });
  });

  describe("sync status badges", () => {
    it("should show Synced badge for completed status", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ syncStatus: "completed" });
      render(<SourceCard source={source} connectedSource={dataSource} />);

      expect(screen.getByText("Synced")).toBeInTheDocument();
    });

    it("should show Syncing badge with spinner for syncing status", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ syncStatus: "syncing" });
      const { container } = render(
        <SourceCard source={source} connectedSource={dataSource} />
      );

      expect(screen.getByText("Syncing")).toBeInTheDocument();
      const syncingBadge = screen.getByText("Syncing").closest("div");
      expect(syncingBadge?.querySelector(".animate-spin")).toBeInTheDocument();
    });

    it("should show Error badge for error status", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ syncStatus: "error" });
      render(<SourceCard source={source} connectedSource={dataSource} />);

      expect(screen.getByText("Error")).toBeInTheDocument();
    });

    it("should show Pending badge for pending status", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ syncStatus: "pending" });
      render(<SourceCard source={source} connectedSource={dataSource} />);

      expect(screen.getByText("Pending")).toBeInTheDocument();
    });

    it("should have green styling for Synced badge", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ syncStatus: "completed" });
      render(<SourceCard source={source} connectedSource={dataSource} />);

      const badge = screen.getByText("Synced").closest("div");
      expect(badge).toHaveClass("text-green-600");
    });

    it("should have blue styling for Syncing badge", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ syncStatus: "syncing" });
      render(<SourceCard source={source} connectedSource={dataSource} />);

      const badge = screen.getByText("Syncing").closest("div");
      expect(badge).toHaveClass("text-blue-600");
    });

    it("should have red styling for Error badge", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ syncStatus: "error" });
      render(<SourceCard source={source} connectedSource={dataSource} />);

      const badge = screen.getByText("Error").closest("div");
      expect(badge).toHaveClass("text-red-600");
    });

    it("should have yellow styling for Pending badge", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource({ syncStatus: "pending" });
      render(<SourceCard source={source} connectedSource={dataSource} />);

      const badge = screen.getByText("Pending").closest("div");
      expect(badge).toHaveClass("text-yellow-600");
    });
  });

  describe("state override", () => {
    it("should use stateOverride when provided", () => {
      const source = createSourceConfig();
      render(<SourceCard source={source} stateOverride="coming_soon" />);

      // Both badge and button show "Coming Soon"
      const comingSoonElements = screen.getAllByText("Coming Soon");
      expect(comingSoonElements.length).toBe(2);
    });

    it("should override connected state with stateOverride", () => {
      const source = createSourceConfig();
      const dataSource = createDataSource();
      render(
        <SourceCard
          source={source}
          connectedSource={dataSource}
          stateOverride="available"
        />
      );

      // Should show Connect button, not Connected badge
      expect(screen.getByRole("button", { name: /^connect$/i })).toBeInTheDocument();
      expect(screen.queryByText("Connected")).not.toBeInTheDocument();
    });

    it("should override available state with stateOverride", () => {
      const source = createSourceConfig({ available: true });
      render(<SourceCard source={source} stateOverride="connected" />);

      expect(screen.getByText("Connected")).toBeInTheDocument();
    });
  });

  describe("styling and className", () => {
    it("should apply custom className", () => {
      const source = createSourceConfig();
      const { container } = render(<SourceCard source={source} className="custom-class" />);

      const card = container.querySelector(".shadcn-card");
      expect(card).toHaveClass("custom-class");
    });

    it("should have transition class for animations", () => {
      const source = createSourceConfig();
      const { container } = render(<SourceCard source={source} />);

      const card = container.querySelector(".shadcn-card");
      expect(card).toHaveClass("transition-all");
    });

    it("should have flex-col and h-full for card layout", () => {
      const source = createSourceConfig();
      const { container } = render(<SourceCard source={source} />);

      const card = container.querySelector(".shadcn-card");
      expect(card).toHaveClass("flex-col");
      expect(card).toHaveClass("h-full");
    });
  });

  describe("disconnect click propagation", () => {
    it("should stop event propagation on disconnect click", async () => {
      const user = userEvent.setup();
      const onConnect = vi.fn();
      const onDisconnect = vi.fn();
      const source = createSourceConfig();
      const dataSource = createDataSource();

      render(
        <SourceCard
          source={source}
          connectedSource={dataSource}
          onConnect={onConnect}
          onDisconnect={onDisconnect}
        />
      );

      await user.click(screen.getByRole("button", { name: /disconnect/i }));

      // Only onDisconnect should be called
      expect(onDisconnect).toHaveBeenCalledTimes(1);
      // onConnect should not be called due to event propagation stop
      expect(onConnect).not.toHaveBeenCalled();
    });
  });

  describe("no handlers provided", () => {
    it("should not throw when onConnect is not provided", async () => {
      const user = userEvent.setup();
      const source = createSourceConfig();
      const { container } = render(<SourceCard source={source} />);

      const card = container.querySelector(".shadcn-card");
      await expect(user.click(card!)).resolves.not.toThrow();
    });

    it("should not throw when onDisconnect is not provided", async () => {
      const user = userEvent.setup();
      const source = createSourceConfig();
      const dataSource = createDataSource();
      render(<SourceCard source={source} connectedSource={dataSource} />);

      await expect(
        user.click(screen.getByRole("button", { name: /disconnect/i }))
      ).resolves.not.toThrow();
    });
  });
});
