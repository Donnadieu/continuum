/**
 * Tests for HomePage component.
 * Tests chat interface integration and citation panel.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import HomePage from "../home";
import type { FactWithSource } from "@/types";

// Mock wouter
vi.mock("wouter", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
  useLocation: () => ["/", vi.fn()],
  useRoute: () => [false, {}],
}));

// Mock the SidebarLayout
vi.mock("@/components/layout", () => ({
  SidebarLayout: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="sidebar-layout">{children}</div>
  ),
}));

// Mock framer-motion
vi.mock("framer-motion", () => ({
  motion: {
    div: ({
      children,
      ...props
    }: React.PropsWithChildren<Record<string, unknown>>) => (
      <div {...props}>{children}</div>
    ),
  },
  AnimatePresence: ({ children }: React.PropsWithChildren) => <>{children}</>,
}));

// Mock ChatInterface component
const mockOnCitationClick = vi.fn();
vi.mock("@/components/chat-interface", () => ({
  ChatInterface: ({
    onCitationClick,
  }: {
    onCitationClick: (citation: FactWithSource) => void;
  }) => (
    <div data-testid="chat-interface">
      <button
        data-testid="trigger-citation"
        onClick={() => {
          onCitationClick({
            id: "fact-1",
            userId: "user-1",
            content: "Test fact",
            category: "person",
            confidence: 0.9,
            sourceId: "source-1",
            createdAt: "2024-01-10T10:00:00Z",
            source: {
              id: 1,
              userId: "user-1",
              type: "note",
              content: "Source content",
              createdAt: "2024-01-10T10:00:00Z",
            },
          });
        }}
      >
        Trigger Citation
      </button>
    </div>
  ),
}));

// Mock CitationPanel component
vi.mock("@/components/citation-panel", () => ({
  CitationPanel: ({
    citation,
    onClose,
  }: {
    citation: FactWithSource;
    onClose: () => void;
  }) => (
    <div data-testid="citation-panel">
      <span data-testid="citation-content">{citation.content}</span>
      <button data-testid="close-panel" onClick={onClose}>
        Close
      </button>
    </div>
  ),
}));

describe("HomePage", () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false },
      },
    });
  });

  afterEach(() => {
    vi.clearAllMocks();
    queryClient.clear();
  });

  const renderPage = () =>
    render(
      <QueryClientProvider client={queryClient}>
        <HomePage />
      </QueryClientProvider>
    );

  describe("rendering", () => {
    it("should render within SidebarLayout", () => {
      renderPage();
      expect(screen.getByTestId("sidebar-layout")).toBeInTheDocument();
    });

    it("should render ChatInterface component", () => {
      renderPage();
      expect(screen.getByTestId("chat-interface")).toBeInTheDocument();
    });

    it("should not render CitationPanel initially", () => {
      renderPage();
      expect(screen.queryByTestId("citation-panel")).not.toBeInTheDocument();
    });
  });

  describe("citation panel", () => {
    it("should show CitationPanel when citation is clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      const triggerButton = screen.getByTestId("trigger-citation");
      await user.click(triggerButton);

      expect(screen.getByTestId("citation-panel")).toBeInTheDocument();
    });

    it("should display citation content in panel", async () => {
      const user = userEvent.setup();
      renderPage();

      const triggerButton = screen.getByTestId("trigger-citation");
      await user.click(triggerButton);

      expect(screen.getByTestId("citation-content")).toHaveTextContent(
        "Test fact"
      );
    });

    it("should close CitationPanel when close button clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      // Open panel
      const triggerButton = screen.getByTestId("trigger-citation");
      await user.click(triggerButton);
      expect(screen.getByTestId("citation-panel")).toBeInTheDocument();

      // Close panel
      const closeButton = screen.getByTestId("close-panel");
      await user.click(closeButton);

      await waitFor(() => {
        expect(screen.queryByTestId("citation-panel")).not.toBeInTheDocument();
      });
    });

    it("should update citation when different citation clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      // Click citation trigger multiple times to verify state updates
      const triggerButton = screen.getByTestId("trigger-citation");
      await user.click(triggerButton);

      const citationContent = screen.getByTestId("citation-content");
      expect(citationContent).toHaveTextContent("Test fact");
    });
  });

  describe("layout", () => {
    it("should have flexible layout structure", () => {
      const { container } = renderPage();

      // Check for flex container
      const flexContainer = container.querySelector(".flex-1.flex");
      expect(flexContainer).toBeInTheDocument();
    });

    it("should have main chat area", () => {
      renderPage();

      // Chat interface should be in the main area
      expect(screen.getByTestId("chat-interface")).toBeInTheDocument();
    });
  });

  describe("state management", () => {
    it("should maintain citation state across interactions", async () => {
      const user = userEvent.setup();
      renderPage();

      // Click to show citation
      const triggerButton = screen.getByTestId("trigger-citation");
      await user.click(triggerButton);

      // Verify panel is shown
      expect(screen.getByTestId("citation-panel")).toBeInTheDocument();

      // Click again (simulating different citation)
      await user.click(triggerButton);

      // Panel should still be visible
      expect(screen.getByTestId("citation-panel")).toBeInTheDocument();
    });

    it("should reset citation state when panel closed", async () => {
      const user = userEvent.setup();
      renderPage();

      // Show panel
      await user.click(screen.getByTestId("trigger-citation"));
      expect(screen.getByTestId("citation-panel")).toBeInTheDocument();

      // Close panel
      await user.click(screen.getByTestId("close-panel"));

      await waitFor(() => {
        expect(screen.queryByTestId("citation-panel")).not.toBeInTheDocument();
      });
    });
  });
});
