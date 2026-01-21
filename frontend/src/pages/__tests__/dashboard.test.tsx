/**
 * Tests for DashboardPage component.
 * Tests stats display, quick query, recent prompts, and quick actions.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import DashboardPage from "../dashboard";
import type { Prompt, PromptStats, PromptListResponse } from "@/types";

// Mock wouter
vi.mock("wouter", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href} data-testid={`link-${href.replace("/", "")}`}>
      {children}
    </a>
  ),
  useLocation: () => ["/dashboard", vi.fn()],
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

// Mock PromptQueue component
vi.mock("@/components/prompts", () => ({
  PromptQueue: ({
    maxDisplay,
    defaultCollapsed,
  }: {
    maxDisplay?: number;
    defaultCollapsed?: boolean;
  }) => (
    <div
      data-testid="prompt-queue"
      data-max-display={maxDisplay}
      data-default-collapsed={defaultCollapsed}
    >
      PromptQueue Component
    </div>
  ),
}));

describe("DashboardPage", () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false },
      },
    });
    // Mock console.log for quick query handler
    vi.spyOn(console, "log").mockImplementation(() => {});
  });

  afterEach(() => {
    vi.clearAllMocks();
    queryClient.clear();
  });

  const renderPage = () =>
    render(
      <QueryClientProvider client={queryClient}>
        <DashboardPage />
      </QueryClientProvider>
    );

  describe("rendering", () => {
    it("should render within SidebarLayout", () => {
      renderPage();
      expect(screen.getByTestId("sidebar-layout")).toBeInTheDocument();
    });

    it("should render page header with Dashboard title", () => {
      renderPage();
      expect(screen.getByText("Dashboard")).toBeInTheDocument();
    });

    it("should render page description", () => {
      renderPage();
      expect(
        screen.getByText(/Your personal knowledge at a glance/i)
      ).toBeInTheDocument();
    });
  });

  describe("quick query section", () => {
    it("should render Ask Anything card", () => {
      renderPage();
      expect(screen.getByText("Ask Anything")).toBeInTheDocument();
    });

    it("should render query description", () => {
      renderPage();
      expect(
        screen.getByText(/Query your personal knowledge base/i)
      ).toBeInTheDocument();
    });

    it("should render search input", () => {
      renderPage();
      expect(
        screen.getByPlaceholderText(/Who did I meet last week/i)
      ).toBeInTheDocument();
    });

    it("should render submit button", () => {
      renderPage();
      const submitButtons = screen.getAllByRole("button");
      expect(submitButtons.length).toBeGreaterThan(0);
    });

    it("should update input value when typing", async () => {
      const user = userEvent.setup();
      renderPage();

      const input = screen.getByPlaceholderText(/Who did I meet last week/i);
      await user.type(input, "test query");

      expect(input).toHaveValue("test query");
    });

    it("should disable submit when input is empty", () => {
      renderPage();

      // Find submit button by type="submit" within the form
      const form = document.querySelector("form");
      const submitButton = form?.querySelector('button[type="submit"]');

      expect(submitButton).toBeDisabled();
    });

    it("should enable submit when input has content", async () => {
      const user = userEvent.setup();
      renderPage();

      const input = screen.getByPlaceholderText(/Who did I meet last week/i);
      await user.type(input, "test");

      const form = document.querySelector("form");
      const submitButton = form?.querySelector('button[type="submit"]');

      expect(submitButton).not.toBeDisabled();
    });

    it("should clear input after form submission", async () => {
      const user = userEvent.setup();
      renderPage();

      const input = screen.getByPlaceholderText(/Who did I meet last week/i);
      await user.type(input, "test query");

      const form = document.querySelector("form");
      const submitButton = form?.querySelector('button[type="submit"]');
      if (submitButton) {
        await user.click(submitButton);
      }

      await waitFor(() => {
        expect(input).toHaveValue("");
      });
    });

    it("should log query to console on submit", async () => {
      const user = userEvent.setup();
      renderPage();

      const input = screen.getByPlaceholderText(/Who did I meet last week/i);
      await user.type(input, "test query");

      const form = document.querySelector("form");
      const submitButton = form?.querySelector('button[type="submit"]');
      if (submitButton) {
        await user.click(submitButton);
      }

      expect(console.log).toHaveBeenCalledWith("Quick query:", "test query");
    });
  });

  describe("prompt queue section", () => {
    it("should render PromptQueue component", () => {
      renderPage();
      expect(screen.getByTestId("prompt-queue")).toBeInTheDocument();
    });

    it("should pass maxDisplay prop to PromptQueue", () => {
      renderPage();
      const promptQueue = screen.getByTestId("prompt-queue");
      expect(promptQueue).toHaveAttribute("data-max-display", "3");
    });

    it("should pass defaultCollapsed prop to PromptQueue", () => {
      renderPage();
      const promptQueue = screen.getByTestId("prompt-queue");
      expect(promptQueue).toHaveAttribute("data-default-collapsed", "false");
    });
  });

  describe("memory stats section", () => {
    it("should render Memory Overview heading", () => {
      renderPage();
      expect(screen.getByText("Memory Overview")).toBeInTheDocument();
    });

    it("should render People stat card", () => {
      renderPage();
      expect(screen.getByText("People")).toBeInTheDocument();
      expect(screen.getByText("47")).toBeInTheDocument();
    });

    it("should render Events stat card", () => {
      renderPage();
      expect(screen.getByText("Events")).toBeInTheDocument();
      expect(screen.getByText("128")).toBeInTheDocument();
    });

    it("should render Knowledge stat card", () => {
      renderPage();
      expect(screen.getByText("Knowledge")).toBeInTheDocument();
      expect(screen.getByText("312")).toBeInTheDocument();
    });

    it("should render Sources stat card", () => {
      renderPage();
      expect(screen.getByText("Sources")).toBeInTheDocument();
      expect(screen.getByText("5")).toBeInTheDocument();
    });

    it("should show stat descriptions", () => {
      renderPage();
      expect(screen.getByText("Contacts & relationships")).toBeInTheDocument();
      expect(screen.getByText("Meetings & activities")).toBeInTheDocument();
      expect(screen.getByText("Facts & insights")).toBeInTheDocument();
      expect(screen.getByText("Connected integrations")).toBeInTheDocument();
    });

    it("should show trend badges for stats with trends", () => {
      renderPage();
      expect(screen.getByText("+5 this week")).toBeInTheDocument();
      expect(screen.getByText("+12 this week")).toBeInTheDocument();
      expect(screen.getByText("+28 this week")).toBeInTheDocument();
    });
  });

  describe("recent queries section", () => {
    it("should render Recent Queries heading", () => {
      renderPage();
      expect(screen.getByText("Recent Queries")).toBeInTheDocument();
    });

    it("should render View All link", () => {
      renderPage();
      expect(screen.getByText("View All")).toBeInTheDocument();
    });

    it("should render View All link pointing to chat", () => {
      renderPage();
      const chatLinks = screen.getAllByTestId("link-chat");
      expect(chatLinks.length).toBeGreaterThan(0);
    });

    it("should render recent prompt cards", () => {
      renderPage();
      expect(
        screen.getByText("What projects am I working on?")
      ).toBeInTheDocument();
      expect(screen.getByText("Who is Sarah Chen?")).toBeInTheDocument();
      expect(
        screen.getByText(
          "When is my next meeting with the design team?"
        )
      ).toBeInTheDocument();
      expect(
        screen.getByText("What did I discuss with Mike last week?")
      ).toBeInTheDocument();
    });

    it("should render timestamps for recent prompts", () => {
      renderPage();
      expect(screen.getByText("2 hours ago")).toBeInTheDocument();
      expect(screen.getByText("Yesterday")).toBeInTheDocument();
      expect(screen.getByText("2 days ago")).toBeInTheDocument();
      expect(screen.getByText("3 days ago")).toBeInTheDocument();
    });

    it("should render response previews", () => {
      renderPage();
      expect(
        screen.getByText(/You're currently working on three main projects/i)
      ).toBeInTheDocument();
    });
  });

  describe("quick actions section", () => {
    it("should render Quick Actions heading", () => {
      renderPage();
      expect(screen.getByText("Quick Actions")).toBeInTheDocument();
    });

    it("should render Start Chat action", () => {
      renderPage();
      expect(screen.getByText("Start Chat")).toBeInTheDocument();
      expect(screen.getByText("Ask your AI assistant")).toBeInTheDocument();
    });

    it("should render Browse Memory action", () => {
      renderPage();
      expect(screen.getByText("Browse Memory")).toBeInTheDocument();
      expect(screen.getByText("View extracted facts")).toBeInTheDocument();
    });

    it("should render Add Sources action", () => {
      renderPage();
      expect(screen.getByText("Add Sources")).toBeInTheDocument();
      expect(screen.getByText("Connect more data")).toBeInTheDocument();
    });

    it("should have links to chat page", () => {
      renderPage();
      const chatLinks = screen.getAllByTestId("link-chat");
      expect(chatLinks.length).toBeGreaterThan(0);
    });

    it("should have link to memory page", () => {
      renderPage();
      const memoryLinks = screen.getAllByTestId("link-memory");
      expect(memoryLinks.length).toBeGreaterThan(0);
    });

    it("should have link to sources page", () => {
      renderPage();
      const sourcesLinks = screen.getAllByTestId("link-sources");
      expect(sourcesLinks.length).toBeGreaterThan(0);
    });
  });

  describe("layout structure", () => {
    it("should have proper heading hierarchy", () => {
      renderPage();
      const mainHeading = screen.getByRole("heading", { level: 1 });
      expect(mainHeading).toHaveTextContent("Dashboard");
    });

    it("should have section headings at level 2", () => {
      renderPage();
      const h2Headings = screen.getAllByRole("heading", { level: 2 });
      expect(h2Headings.length).toBeGreaterThanOrEqual(3);
    });
  });

  describe("accessibility", () => {
    it("should have accessible search input", () => {
      renderPage();
      const input = screen.getByPlaceholderText(/Who did I meet last week/i);
      expect(input).toBeInTheDocument();
    });

    it("should have form for quick query", () => {
      renderPage();
      const form = document.querySelector("form");
      expect(form).toBeInTheDocument();
    });
  });
});
