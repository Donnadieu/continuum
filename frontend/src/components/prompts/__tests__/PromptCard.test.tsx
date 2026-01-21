/**
 * Tests for PromptCard component.
 * Tests prompt display, user interactions, and respond/skip/dismiss actions.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { PromptCard } from "../PromptCard";
import type { Prompt, PromptOption } from "@/types";

// Mock framer-motion to avoid animation issues in tests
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

describe("PromptCard", () => {
  const createPrompt = (overrides: Partial<Prompt> = {}): Prompt => ({
    id: "prompt-1",
    promptType: "relationship",
    question: "How do you know John Doe?",
    context: "You met John at several meetings last month",
    entityId: "entity-1",
    entityType: "person",
    entityName: "John Doe",
    options: [
      { value: "colleague", label: "Colleague" },
      { value: "friend", label: "Friend" },
      { value: "family", label: "Family" },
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

  const createDefaultProps = () => ({
    prompt: createPrompt(),
    onRespond: vi.fn().mockResolvedValue(undefined),
    onSkip: vi.fn().mockResolvedValue(undefined),
    onDismiss: vi.fn().mockResolvedValue(undefined),
    isLoading: false,
  });

  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("rendering", () => {
    it("should render the question", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(screen.getByText("How do you know John Doe?")).toBeInTheDocument();
    });

    it("should render the context when provided", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(
        screen.getByText("You met John at several meetings last month")
      ).toBeInTheDocument();
    });

    it("should not render context when not provided", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ context: null });
      render(<PromptCard {...props} />);

      expect(
        screen.queryByText("You met John at several meetings last month")
      ).not.toBeInTheDocument();
    });

    it("should render entity badge with type and name", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(screen.getByText("person: John Doe")).toBeInTheDocument();
    });

    it("should not render entity badge when entityName is not provided", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ entityName: null, entityType: null });
      render(<PromptCard {...props} />);

      expect(screen.queryByText(/person:/)).not.toBeInTheDocument();
    });

    it("should render all options as radio buttons", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(screen.getByText("Colleague")).toBeInTheDocument();
      expect(screen.getByText("Friend")).toBeInTheDocument();
      expect(screen.getByText("Family")).toBeInTheDocument();
    });

    it("should render Other option when allowCustom is true", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(screen.getByText("Other")).toBeInTheDocument();
    });

    it("should not render Other option when allowCustom is false", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ allowCustom: false });
      render(<PromptCard {...props} />);

      expect(screen.queryByText("Other")).not.toBeInTheDocument();
    });

    it("should render skip button", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(screen.getByText("Skip for now")).toBeInTheDocument();
    });

    it("should render submit button", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(screen.getByRole("button", { name: /submit/i })).toBeInTheDocument();
    });

    it("should render dismiss button", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(screen.getByTitle("Dismiss permanently")).toBeInTheDocument();
    });
  });

  describe("prompt type icons", () => {
    it("should render icon for relationship type", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ promptType: "relationship" });
      const { container } = render(<PromptCard {...props} />);

      const iconContainer = container.querySelector(".text-blue-500");
      expect(iconContainer).toBeInTheDocument();
    });

    it("should render icon for significance type", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ promptType: "significance" });
      const { container } = render(<PromptCard {...props} />);

      const iconContainer = container.querySelector(".text-purple-500");
      expect(iconContainer).toBeInTheDocument();
    });

    it("should render icon for confirmation type", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ promptType: "confirmation" });
      const { container } = render(<PromptCard {...props} />);

      const iconContainer = container.querySelector(".text-green-500");
      expect(iconContainer).toBeInTheDocument();
    });

    it("should render icon for disambiguation type", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ promptType: "disambiguation" });
      const { container } = render(<PromptCard {...props} />);

      const iconContainer = container.querySelector(".text-orange-500");
      expect(iconContainer).toBeInTheDocument();
    });

    it("should render icon for preference type", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ promptType: "preference" });
      const { container } = render(<PromptCard {...props} />);

      const iconContainer = container.querySelector(".text-pink-500");
      expect(iconContainer).toBeInTheDocument();
    });
  });

  describe("option selection", () => {
    it("should allow selecting an option", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Colleague"));

      const radioButton = screen.getByRole("radio", { name: "Colleague" });
      expect(radioButton).toBeChecked();
    });

    it("should allow changing selection", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Colleague"));
      await user.click(screen.getByText("Friend"));

      expect(screen.getByRole("radio", { name: "Colleague" })).not.toBeChecked();
      expect(screen.getByRole("radio", { name: "Friend" })).toBeChecked();
    });

    it("should highlight selected option with border styling", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      const option = screen.getByText("Colleague").closest("div");
      expect(option).not.toHaveClass("border-primary");

      await user.click(screen.getByText("Colleague"));

      // The parent div should now have the selected styling
      expect(option).toHaveClass("border-primary");
    });

    it("should show custom input when Other is selected", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(
        screen.queryByPlaceholderText("Enter your answer...")
      ).not.toBeInTheDocument();

      await user.click(screen.getByText("Other"));

      expect(
        screen.getByPlaceholderText("Enter your answer...")
      ).toBeInTheDocument();
    });

    it("should allow typing in custom input", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Other"));
      const input = screen.getByPlaceholderText("Enter your answer...");
      await user.type(input, "Business partner");

      expect(input).toHaveValue("Business partner");
    });
  });

  describe("submit action", () => {
    it("should be disabled when no option is selected", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      expect(screen.getByRole("button", { name: /submit/i })).toBeDisabled();
    });

    it("should be enabled when an option is selected", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Colleague"));

      expect(screen.getByRole("button", { name: /submit/i })).not.toBeDisabled();
    });

    it("should be disabled when Other is selected but no custom input", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Other"));

      expect(screen.getByRole("button", { name: /submit/i })).toBeDisabled();
    });

    it("should be enabled when Other is selected with custom input", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Other"));
      await user.type(
        screen.getByPlaceholderText("Enter your answer..."),
        "Business partner"
      );

      expect(screen.getByRole("button", { name: /submit/i })).not.toBeDisabled();
    });

    it("should call onRespond with answer when submitted", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Colleague"));
      await user.click(screen.getByRole("button", { name: /submit/i }));

      await waitFor(() => {
        expect(props.onRespond).toHaveBeenCalledWith("colleague", undefined);
      });
    });

    it("should call onRespond with answer and customInput when Other is submitted", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Other"));
      await user.type(
        screen.getByPlaceholderText("Enter your answer..."),
        "Business partner"
      );
      await user.click(screen.getByRole("button", { name: /submit/i }));

      await waitFor(() => {
        expect(props.onRespond).toHaveBeenCalledWith("other", "Business partner");
      });
    });
  });

  describe("skip action", () => {
    it("should call onSkip when skip button is clicked", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Skip for now"));

      await waitFor(() => {
        expect(props.onSkip).toHaveBeenCalled();
      });
    });

    it("should not require selecting an option to skip", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      // Skip button should be enabled without selecting anything
      expect(screen.getByText("Skip for now")).not.toBeDisabled();

      await user.click(screen.getByText("Skip for now"));

      await waitFor(() => {
        expect(props.onSkip).toHaveBeenCalled();
      });
    });
  });

  describe("dismiss action", () => {
    it("should call onDismiss when dismiss button is clicked", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByTitle("Dismiss permanently"));

      await waitFor(() => {
        expect(props.onDismiss).toHaveBeenCalled();
      });
    });
  });

  describe("loading state", () => {
    it("should disable all buttons when isLoading is true", () => {
      const props = createDefaultProps();
      props.isLoading = true;
      render(<PromptCard {...props} />);

      expect(screen.getByRole("button", { name: /submit/i })).toBeDisabled();
      expect(screen.getByText("Skip for now")).toBeDisabled();
      expect(screen.getByTitle("Dismiss permanently")).toBeDisabled();
    });

    it("should disable radio buttons when isLoading is true", () => {
      const props = createDefaultProps();
      props.isLoading = true;
      render(<PromptCard {...props} />);

      const radioButtons = screen.getAllByRole("radio");
      radioButtons.forEach((radio) => {
        expect(radio).toBeDisabled();
      });
    });

    it("should disable option clicks when isLoading is true", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      props.isLoading = true;
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Colleague"));

      // Radio should still not be checked since disabled
      expect(screen.getByRole("radio", { name: "Colleague" })).not.toBeChecked();
    });
  });

  describe("submitting state", () => {
    it("should disable buttons during submit", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      // Make onRespond wait so we can check disabled state
      props.onRespond = vi.fn(
        () => new Promise((resolve) => setTimeout(resolve, 100))
      );
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Colleague"));
      await user.click(screen.getByRole("button", { name: /submit/i }));

      // While submitting, buttons should be disabled
      await waitFor(() => {
        expect(screen.getByTitle("Dismiss permanently")).toBeDisabled();
      });
    });

    it("should re-enable buttons after submit completes", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Colleague"));
      await user.click(screen.getByRole("button", { name: /submit/i }));

      await waitFor(() => {
        expect(props.onRespond).toHaveBeenCalled();
      });

      // Buttons should be re-enabled after completion
      await waitFor(() => {
        expect(screen.getByTitle("Dismiss permanently")).not.toBeDisabled();
      });
    });
  });

  describe("no options", () => {
    it("should not crash when options is empty", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ options: [] });

      expect(() => render(<PromptCard {...props} />)).not.toThrow();
    });

    it("should not crash when options is null", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ options: null });

      expect(() => render(<PromptCard {...props} />)).not.toThrow();
    });

    it("should not render Other option when options is empty (no RadioGroup)", () => {
      const props = createDefaultProps();
      props.prompt = createPrompt({ options: [], allowCustom: true });
      render(<PromptCard {...props} />);

      // RadioGroup only renders when options has items, so Other won't show
      expect(screen.queryByText("Other")).not.toBeInTheDocument();
    });
  });

  describe("callback invocations", () => {
    it("should call onRespond exactly once per submit", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Colleague"));
      await user.click(screen.getByRole("button", { name: /submit/i }));

      await waitFor(() => {
        expect(props.onRespond).toHaveBeenCalledTimes(1);
      });
    });

    it("should call onSkip exactly once per skip click", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByText("Skip for now"));

      await waitFor(() => {
        expect(props.onSkip).toHaveBeenCalledTimes(1);
      });
    });

    it("should call onDismiss exactly once per dismiss click", async () => {
      const user = userEvent.setup();
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      await user.click(screen.getByTitle("Dismiss permanently"));

      await waitFor(() => {
        expect(props.onDismiss).toHaveBeenCalledTimes(1);
      });
    });
  });

  describe("accessibility", () => {
    it("should have proper radio group structure", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      const radioGroup = screen.getByRole("radiogroup");
      expect(radioGroup).toBeInTheDocument();
    });

    it("should have labels associated with radio buttons", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      const colleagueLabel = screen.getByText("Colleague");
      expect(colleagueLabel.tagName).toBe("LABEL");
    });

    it("should have accessible dismiss button", () => {
      const props = createDefaultProps();
      render(<PromptCard {...props} />);

      const dismissButton = screen.getByTitle("Dismiss permanently");
      expect(dismissButton).toHaveAttribute("title", "Dismiss permanently");
    });
  });
});
