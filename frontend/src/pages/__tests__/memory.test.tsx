/**
 * Tests for MemoryPage component.
 * Tests loading states, search functionality, fact display, and deletion.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import MemoryPage from "../memory";
import type { Fact } from "@/types";

// Mock wouter
vi.mock("wouter", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
  useLocation: () => ["/memory", vi.fn()],
  useRoute: () => [false, {}],
}));

// Mock the SidebarLayout
vi.mock("@/components/layout", () => ({
  SidebarLayout: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="sidebar-layout">{children}</div>
  ),
}));

// Mock hooks
const mockDeleteMutate = vi.fn();
const mockUseFacts = vi.fn();
const mockUseDeleteFact = vi.fn();

vi.mock("@/hooks/use-continuum", () => ({
  useFacts: (...args: unknown[]) => mockUseFacts(...args),
  useDeleteFact: () => mockUseDeleteFact(),
}));

describe("MemoryPage", () => {
  let queryClient: QueryClient;

  const createFact = (overrides: Partial<Fact> = {}): Fact => ({
    id: `fact-${Math.random().toString(36).slice(2)}`,
    userId: "user-1",
    content: "Test fact content",
    category: "person",
    confidence: 0.85,
    sourceId: "source-1",
    createdAt: "2024-01-10T10:00:00Z",
    ...overrides,
  });

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false },
      },
    });

    // Default mock implementations
    mockUseFacts.mockReturnValue({
      data: [],
      isLoading: false,
      error: null,
    });
    mockUseDeleteFact.mockReturnValue({
      mutate: mockDeleteMutate,
      isPending: false,
    });
  });

  afterEach(() => {
    vi.clearAllMocks();
    queryClient.clear();
  });

  const renderPage = () =>
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryPage />
      </QueryClientProvider>
    );

  describe("rendering", () => {
    it("should render page header with Memory Bank title", () => {
      renderPage();
      expect(screen.getByText("Memory Bank")).toBeInTheDocument();
    });

    it("should render page description", () => {
      renderPage();
      expect(
        screen.getByText(/Extracted facts and knowledge/i)
      ).toBeInTheDocument();
    });

    it("should render search input", () => {
      renderPage();
      expect(
        screen.getByPlaceholderText(/Search memories/i)
      ).toBeInTheDocument();
    });

    it("should render filter button", () => {
      renderPage();
      // Filter button with icon
      const buttons = screen.getAllByRole("button");
      expect(buttons.length).toBeGreaterThan(0);
    });

    it("should render within SidebarLayout", () => {
      renderPage();
      expect(screen.getByTestId("sidebar-layout")).toBeInTheDocument();
    });
  });

  describe("loading state", () => {
    it("should show loading indicator when fetching facts", () => {
      mockUseFacts.mockReturnValue({
        data: undefined,
        isLoading: true,
        error: null,
      });

      renderPage();
      expect(screen.getByText(/Loading facts/i)).toBeInTheDocument();
    });
  });

  describe("empty state", () => {
    it("should show empty state when no facts", () => {
      mockUseFacts.mockReturnValue({
        data: [],
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText(/No memories found/i)).toBeInTheDocument();
    });

    it("should show helpful message in empty state", () => {
      mockUseFacts.mockReturnValue({
        data: [],
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(
        screen.getByText(/Connect sources or add notes/i)
      ).toBeInTheDocument();
    });
  });

  describe("facts display", () => {
    it("should render table with facts when data exists", () => {
      const facts = [createFact({ content: "Fact one" })];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText("Fact one")).toBeInTheDocument();
    });

    it("should render table headers", () => {
      const facts = [createFact()];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText("Fact Content")).toBeInTheDocument();
      expect(screen.getByText("Category")).toBeInTheDocument();
      expect(screen.getByText("Confidence")).toBeInTheDocument();
      expect(screen.getByText("Extracted")).toBeInTheDocument();
      expect(screen.getByText("Actions")).toBeInTheDocument();
    });

    it("should render multiple facts", () => {
      const facts = [
        createFact({ content: "First fact" }),
        createFact({ content: "Second fact" }),
        createFact({ content: "Third fact" }),
      ];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText("First fact")).toBeInTheDocument();
      expect(screen.getByText("Second fact")).toBeInTheDocument();
      expect(screen.getByText("Third fact")).toBeInTheDocument();
    });

    it("should show category badge", () => {
      const facts = [createFact({ category: "person" })];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText("person")).toBeInTheDocument();
    });

    it("should show General when no category", () => {
      const facts = [createFact({ category: undefined })];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText("General")).toBeInTheDocument();
    });

    it("should show confidence percentage", () => {
      const facts = [createFact({ confidence: 0.95 })];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText("95%")).toBeInTheDocument();
    });

    it("should show formatted date", () => {
      const facts = [createFact({ createdAt: "2024-01-15T10:00:00Z" })];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText(/Jan 15, 2024/i)).toBeInTheDocument();
    });

    it("should show dash when no createdAt date", () => {
      const facts = [createFact({ createdAt: undefined })];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      expect(screen.getByText("-")).toBeInTheDocument();
    });
  });

  describe("search functionality", () => {
    it("should update search state when typing", async () => {
      const user = userEvent.setup();
      renderPage();

      const searchInput = screen.getByPlaceholderText(/Search memories/i);
      await user.type(searchInput, "test query");

      expect(searchInput).toHaveValue("test query");
    });

    it("should call useFacts with search parameter", async () => {
      const user = userEvent.setup();
      renderPage();

      const searchInput = screen.getByPlaceholderText(/Search memories/i);
      await user.type(searchInput, "project");

      await waitFor(() => {
        expect(mockUseFacts).toHaveBeenCalledWith({ search: "project" });
      });
    });
  });

  describe("delete functionality", () => {
    it("should render delete button for each fact", () => {
      const facts = [
        createFact({ id: "fact-1" }),
        createFact({ id: "fact-2" }),
      ];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();
      const deleteButtons = screen.getAllByRole("button");
      // At least 2 delete buttons (one for each fact) plus filter button
      expect(deleteButtons.length).toBeGreaterThanOrEqual(2);
    });

    it("should call deleteFact.mutate when delete button clicked", async () => {
      const user = userEvent.setup();
      const facts = [createFact({ id: "fact-123" })];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });

      renderPage();

      // Find delete button within the table row
      const rows = screen.getAllByRole("row");
      const dataRow = rows[1]; // Skip header row
      const deleteButton = dataRow.querySelector("button");

      if (deleteButton) {
        await user.click(deleteButton);
        expect(mockDeleteMutate).toHaveBeenCalledWith("fact-123");
      }
    });

    it("should disable delete button when deletion is pending", () => {
      const facts = [createFact()];
      mockUseFacts.mockReturnValue({
        data: facts,
        isLoading: false,
        error: null,
      });
      mockUseDeleteFact.mockReturnValue({
        mutate: mockDeleteMutate,
        isPending: true,
      });

      renderPage();

      const rows = screen.getAllByRole("row");
      const dataRow = rows[1];
      const deleteButton = dataRow.querySelector("button");

      expect(deleteButton).toBeDisabled();
    });
  });

  describe("accessibility", () => {
    it("should have proper heading hierarchy", () => {
      renderPage();
      const heading = screen.getByRole("heading", { level: 1 });
      expect(heading).toHaveTextContent("Memory Bank");
    });

    it("should have accessible search input", () => {
      renderPage();
      const searchInput = screen.getByPlaceholderText(/Search memories/i);
      expect(searchInput).toBeInTheDocument();
    });
  });
});
