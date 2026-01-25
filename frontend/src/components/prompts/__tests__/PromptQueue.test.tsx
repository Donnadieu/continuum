/**
 * Tests for PromptQueue component.
 * Tests loading states, error handling, prompt management, and API interactions.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PromptQueue } from "../PromptQueue";
import { promptsApi } from "@/lib/api";
import type { Prompt, PromptStats, PromptListResponse } from "@/types";

// Mock framer-motion
vi.mock("framer-motion", () => ({
  motion: {
    div: ({
      children,
      ...props
    }: {
      children?: React.ReactNode;
      [key: string]: unknown;
    }) => <div {...props}>{children}</div>,
  },
  AnimatePresence: ({ children }: { children?: React.ReactNode }) => (
    <>{children}</>
  ),
}));

// Mock the API module
vi.mock("@/lib/api", () => ({
  promptsApi: {
    list: vi.fn(),
    getStats: vi.fn(),
    respond: vi.fn(),
    skip: vi.fn(),
    dismiss: vi.fn(),
    batch: vi.fn(),
  },
}));

// Cast for type safety using Vitest's Mock type
const mockPromptsApi = vi.mocked(promptsApi);

describe("PromptQueue", () => {
  let queryClient: QueryClient;

  const createPrompt = (overrides: Partial<Prompt> = {}): Prompt => ({
    id: `prompt-${Math.random().toString(36).slice(2)}`,
    promptType: "relationship",
    question: "How do you know this person?",
    context: "Based on your emails",
    entityId: "entity-1",
    entityType: "person",
    entityName: "Jane Doe",
    options: [
      { value: "colleague", label: "Colleague" },
      { value: "friend", label: "Friend" },
    ],
    allowCustom: true,
    status: "pending",
    priority: 1,
    answer: null,
    customInput: null,
    answeredAt: null,
    showAfter: null,
    createdAt: "2024-01-15T10:00:00Z",
    updatedAt: "2024-01-15T10:00:00Z",
    ...overrides,
  });

  const createPromptListResponse = (
    prompts: Prompt[] = []
  ): PromptListResponse => ({
    items: prompts,
    pagination: {
      page: 1,
      pageSize: 10,
      total: prompts.length,
      totalPages: 1,
      hasMore: false,
    },
  });

  const createStats = (overrides: Partial<PromptStats> = {}): PromptStats => ({
    totalPending: 5,
    totalAnswered: 10,
    totalSkipped: 2,
    totalDismissed: 1,
    byType: { relationship: 3, preference: 2 },
    ...overrides,
  });

  const createApplyAnswerResponse = (prompt: Prompt) => ({
    success: true,
    message: "Answer applied",
    prompt,
  });

  const renderWithClient = (ui: React.ReactElement) => {
    return render(
      <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>
    );
  };

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: {
        queries: {
          retry: false,
          gcTime: 0,
        },
      },
    });
  });

  afterEach(() => {
    queryClient.clear();
  });

  describe("loading state", () => {
    it("should show loading skeleton initially", async () => {
      // Make the promise never resolve to keep loading state
      mockPromptsApi.list.mockReturnValue(new Promise(() => {}));
      mockPromptsApi.getStats.mockReturnValue(new Promise(() => {}));

      renderWithClient(<PromptQueue />);

      // Check for skeleton elements
      const skeletons = document.querySelectorAll(".animate-pulse");
      expect(skeletons.length).toBeGreaterThan(0);
    });

    it("should render prompt cards after loading", async () => {
      const prompts = [createPrompt({ question: "Test question 1" })];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Test question 1")).toBeInTheDocument();
      });
    });
  });

  describe("error state", () => {
    it("should show error message when loading fails", async () => {
      mockPromptsApi.list.mockRejectedValue(new Error("Failed to load"));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(
          screen.getByText("Failed to load prompts. Please try again.")
        ).toBeInTheDocument();
      });
    });

    it("should show retry button on error", async () => {
      mockPromptsApi.list.mockRejectedValue(new Error("Failed to load"));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
      });
    });

    it("should retry fetch when retry button is clicked", async () => {
      const user = userEvent.setup();
      mockPromptsApi.list.mockRejectedValueOnce(new Error("Failed to load"));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
      });

      // Setup successful response for retry
      const prompts = [createPrompt({ question: "After retry" })];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));

      await user.click(screen.getByRole("button", { name: /retry/i }));

      await waitFor(() => {
        expect(screen.getByText("After retry")).toBeInTheDocument();
      });
    });
  });

  describe("all complete state", () => {
    it("should show completion message when no prompts", async () => {
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse([]));
      mockPromptsApi.getStats.mockResolvedValue(createStats({ totalPending: 0 }));

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("All caught up!")).toBeInTheDocument();
      });
    });

    it("should show verification message", async () => {
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse([]));
      mockPromptsApi.getStats.mockResolvedValue(createStats({ totalPending: 0 }));

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(
          screen.getByText("No pending prompts. Your knowledge graph is verified.")
        ).toBeInTheDocument();
      });
    });

    it("should show check for new items button", async () => {
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse([]));
      mockPromptsApi.getStats.mockResolvedValue(createStats({ totalPending: 0 }));

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(
          screen.getByRole("button", { name: /check for new items/i })
        ).toBeInTheDocument();
      });
    });

    it("should call onAllComplete callback", async () => {
      const onAllComplete = vi.fn();
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse([]));
      mockPromptsApi.getStats.mockResolvedValue(createStats({ totalPending: 0 }));

      renderWithClient(<PromptQueue onAllComplete={onAllComplete} />);

      await waitFor(() => {
        expect(onAllComplete).toHaveBeenCalled();
      });
    });

    it("should call batch API when check for new items is clicked", async () => {
      const user = userEvent.setup();
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse([]));
      mockPromptsApi.getStats.mockResolvedValue(createStats({ totalPending: 0 }));
      mockPromptsApi.batch.mockResolvedValue({ promptsCreated: 5, message: "ok" });

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(
          screen.getByRole("button", { name: /check for new items/i })
        ).toBeInTheDocument();
      });

      await user.click(screen.getByRole("button", { name: /check for new items/i }));

      await waitFor(() => {
        expect(mockPromptsApi.batch).toHaveBeenCalledWith(20);
      });
    });
  });

  describe("prompts display", () => {
    it("should display multiple prompt cards", async () => {
      const prompts = [
        createPrompt({ id: "p1", question: "Question 1" }),
        createPrompt({ id: "p2", question: "Question 2" }),
        createPrompt({ id: "p3", question: "Question 3" }),
      ];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Question 1")).toBeInTheDocument();
        expect(screen.getByText("Question 2")).toBeInTheDocument();
        expect(screen.getByText("Question 3")).toBeInTheDocument();
      });
    });

    it("should respect maxDisplay prop", async () => {
      const prompts = [
        createPrompt({ id: "p1", question: "Q1" }),
        createPrompt({ id: "p2", question: "Q2" }),
      ];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue maxDisplay={2} />);

      await waitFor(() => {
        expect(mockPromptsApi.list).toHaveBeenCalledWith({ pageSize: 2 });
      });
    });

    it("should show count message when more prompts than displayed", async () => {
      const prompts = [createPrompt({ id: "p1", question: "Q1" })];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(
        createStats({ totalPending: 10 })
      );

      renderWithClient(<PromptQueue maxDisplay={3} />);

      await waitFor(() => {
        expect(screen.getByText(/showing 1 of 10/i)).toBeInTheDocument();
      });
    });
  });

  describe("stats display", () => {
    it("should display answered count", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(
        createStats({ totalAnswered: 15 })
      );

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("15")).toBeInTheDocument();
        expect(screen.getByText("answered")).toBeInTheDocument();
      });
    });

    it("should display skipped count", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats({ totalSkipped: 3 }));

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("3")).toBeInTheDocument();
        expect(screen.getByText("skipped")).toBeInTheDocument();
      });
    });

    it("should display dismissed count", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(
        createStats({ totalDismissed: 7 })
      );

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("7")).toBeInTheDocument();
        expect(screen.getByText("dismissed")).toBeInTheDocument();
      });
    });

    it("should display pending badge", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(
        createStats({ totalPending: 8 })
      );

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("8 pending")).toBeInTheDocument();
      });
    });
  });

  describe("respond mutation", () => {
    it("should call respond API when submitting answer", async () => {
      const user = userEvent.setup();
      const prompts = [
        createPrompt({
          id: "prompt-123",
          question: "Test question",
          options: [{ value: "yes", label: "Yes" }],
        }),
      ];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());
      mockPromptsApi.respond.mockResolvedValue(
        createApplyAnswerResponse(prompts[0])
      );

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Test question")).toBeInTheDocument();
      });

      await user.click(screen.getByText("Yes"));
      await user.click(screen.getByRole("button", { name: /submit/i }));

      await waitFor(() => {
        expect(mockPromptsApi.respond).toHaveBeenCalledWith("prompt-123", {
          answer: "yes",
          customInput: undefined,
        });
      });
    });

    it("should invalidate queries after responding", async () => {
      const user = userEvent.setup();
      const prompts = [
        createPrompt({
          id: "prompt-123",
          question: "Test question",
          options: [{ value: "yes", label: "Yes" }],
        }),
      ];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());
      mockPromptsApi.respond.mockResolvedValue(
        createApplyAnswerResponse(prompts[0])
      );

      const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Test question")).toBeInTheDocument();
      });

      await user.click(screen.getByText("Yes"));
      await user.click(screen.getByRole("button", { name: /submit/i }));

      await waitFor(() => {
        expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ["prompts"] });
        expect(invalidateSpy).toHaveBeenCalledWith({
          queryKey: ["prompts-stats"],
        });
      });
    });
  });

  describe("skip mutation", () => {
    it("should call skip API when skip is clicked", async () => {
      const user = userEvent.setup();
      const prompts = [
        createPrompt({
          id: "prompt-456",
          question: "Skippable question",
        }),
      ];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());
      mockPromptsApi.skip.mockResolvedValue(prompts[0]);

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Skippable question")).toBeInTheDocument();
      });

      await user.click(screen.getByText("Skip for now"));

      await waitFor(() => {
        expect(mockPromptsApi.skip).toHaveBeenCalledWith("prompt-456");
      });
    });
  });

  describe("dismiss mutation", () => {
    it("should call dismiss API when dismiss is clicked", async () => {
      const user = userEvent.setup();
      const prompts = [
        createPrompt({
          id: "prompt-789",
          question: "Dismissable question",
        }),
      ];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());
      mockPromptsApi.dismiss.mockResolvedValue(prompts[0]);

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Dismissable question")).toBeInTheDocument();
      });

      await user.click(screen.getByTitle("Dismiss permanently"));

      await waitFor(() => {
        expect(mockPromptsApi.dismiss).toHaveBeenCalledWith("prompt-789");
      });
    });
  });

  describe("collapsible behavior", () => {
    it("should start expanded by default", async () => {
      const prompts = [createPrompt({ question: "Visible question" })];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Visible question")).toBeInTheDocument();
      });
    });

    it("should start collapsed when defaultCollapsed is true", async () => {
      const prompts = [createPrompt({ question: "Hidden question" })];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue defaultCollapsed={true} />);

      // The header should still be visible
      await waitFor(() => {
        expect(screen.getByText("Help Us Learn")).toBeInTheDocument();
      });

      // The prompt should be hidden in collapsed state
      // Note: Collapsible content may still be in DOM but hidden
      // Check for actual collapsed state
      await waitFor(() => {
        expect(screen.queryByText("Hidden question")).not.toBeInTheDocument();
      });
    });

    it("should toggle collapse when header is clicked", async () => {
      const user = userEvent.setup();
      const prompts = [createPrompt({ question: "Toggle question" })];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Toggle question")).toBeInTheDocument();
      });

      // Click the header to collapse
      await user.click(screen.getByText("Help Us Learn"));

      await waitFor(() => {
        expect(screen.queryByText("Toggle question")).not.toBeInTheDocument();
      });

      // Click again to expand
      await user.click(screen.getByText("Help Us Learn"));

      await waitFor(() => {
        expect(screen.getByText("Toggle question")).toBeInTheDocument();
      });
    });

    it("should show up chevron when expanded", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      const { container } = renderWithClient(<PromptQueue />);

      await waitFor(() => {
        // ChevronUp has a class that rotates it
        const chevronUp = container.querySelector("svg.lucide-chevron-up");
        expect(chevronUp).toBeInTheDocument();
      });
    });

    it("should show down chevron when collapsed", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      const { container } = renderWithClient(
        <PromptQueue defaultCollapsed={true} />
      );

      await waitFor(() => {
        const chevronDown = container.querySelector("svg.lucide-chevron-down");
        expect(chevronDown).toBeInTheDocument();
      });
    });
  });

  describe("refresh functionality", () => {
    it("should have refresh button", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByRole("button", { name: /refresh/i })).toBeInTheDocument();
      });
    });

    it("should refetch when refresh is clicked", async () => {
      const user = userEvent.setup();
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByRole("button", { name: /refresh/i })).toBeInTheDocument();
      });

      // Clear mock call count
      mockPromptsApi.list.mockClear();

      await user.click(screen.getByRole("button", { name: /refresh/i }));

      await waitFor(() => {
        expect(mockPromptsApi.list).toHaveBeenCalled();
      });
    });
  });

  describe("header content", () => {
    it("should display title", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Help Us Learn")).toBeInTheDocument();
      });
    });

    it("should display description", async () => {
      const prompts = [createPrompt()];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(
          screen.getByText("Answer a few questions to improve your memory")
        ).toBeInTheDocument();
      });
    });
  });

  describe("loading states during mutations", () => {
    it("should disable prompt cards during respond mutation", async () => {
      const user = userEvent.setup();
      const prompts = [
        createPrompt({
          id: "p1",
          question: "Question 1",
          options: [{ value: "yes", label: "Yes" }],
        }),
        createPrompt({ id: "p2", question: "Question 2" }),
      ];
      mockPromptsApi.list.mockResolvedValue(createPromptListResponse(prompts));
      mockPromptsApi.getStats.mockResolvedValue(createStats());

      // Create a deferred promise that we control
      let resolveRespond: (value: ReturnType<typeof createApplyAnswerResponse>) => void;
      const respondPromise = new Promise<ReturnType<typeof createApplyAnswerResponse>>((resolve) => {
        resolveRespond = resolve;
      });
      mockPromptsApi.respond.mockReturnValue(respondPromise);

      renderWithClient(<PromptQueue />);

      await waitFor(() => {
        expect(screen.getByText("Question 1")).toBeInTheDocument();
      });

      // Select and submit
      await user.click(screen.getByText("Yes"));
      await user.click(screen.getAllByRole("button", { name: /submit/i })[0]);

      // During mutation, cards should show loading state
      // Other skip buttons should be disabled
      await waitFor(() => {
        const skipButtons = screen.getAllByText("Skip for now");
        skipButtons.forEach((btn) => {
          expect(btn).toBeDisabled();
        });
      });

      // Clean up: resolve the promise so the test can complete
      resolveRespond!(createApplyAnswerResponse(prompts[0]));
    });
  });
});
