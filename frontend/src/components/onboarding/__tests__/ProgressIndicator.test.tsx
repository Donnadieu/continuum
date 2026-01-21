/**
 * Tests for ProgressIndicator component.
 */

import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProgressIndicator } from "../ProgressIndicator";

describe("ProgressIndicator", () => {
  const defaultSteps = ["Connect Sources", "Personalize", "Finish"];

  describe("rendering", () => {
    it("should render all step labels", () => {
      render(<ProgressIndicator steps={defaultSteps} currentStep={0} />);

      expect(screen.getByText("Connect Sources")).toBeInTheDocument();
      expect(screen.getByText("Personalize")).toBeInTheDocument();
      expect(screen.getByText("Finish")).toBeInTheDocument();
    });

    it("should render step numbers for pending steps", () => {
      render(<ProgressIndicator steps={defaultSteps} currentStep={0} />);

      // First step is current (shows 1), second and third are pending (show 2 and 3)
      expect(screen.getByText("1")).toBeInTheDocument();
      expect(screen.getByText("2")).toBeInTheDocument();
      expect(screen.getByText("3")).toBeInTheDocument();
    });

    it("should render connector lines between steps", () => {
      const { container } = render(
        <ProgressIndicator steps={defaultSteps} currentStep={0} />
      );

      // There should be 2 connector lines (between 3 steps)
      const connectorLines = container.querySelectorAll(".h-0\\.5");
      expect(connectorLines).toHaveLength(2);
    });
  });

  describe("current step highlighting", () => {
    it("should highlight current step with primary color", () => {
      const { container } = render(
        <ProgressIndicator steps={defaultSteps} currentStep={1} />
      );

      const stepCircles = container.querySelectorAll(
        ".rounded-full.flex.items-center"
      );

      // First step (index 0, completed) should have primary background
      expect(stepCircles[0]).toHaveClass("bg-primary");
      // Second step (index 1, current) should have primary background
      expect(stepCircles[1]).toHaveClass("bg-primary");
      // Third step (index 2, pending) should have secondary background
      expect(stepCircles[2]).toHaveClass("bg-secondary");
    });

    it("should show checkmark icon for completed steps", () => {
      render(<ProgressIndicator steps={defaultSteps} currentStep={2} />);

      // Steps 0 and 1 are completed (current is 2), so they should have checkmarks
      // The number "1" and "2" should NOT be visible as they're replaced by checkmarks
      expect(screen.queryByText("1")).not.toBeInTheDocument();
      expect(screen.queryByText("2")).not.toBeInTheDocument();
      // Current step (3) should show its number
      expect(screen.getByText("3")).toBeInTheDocument();
    });
  });

  describe("step states", () => {
    it("should render first step as current when currentStep is 0", () => {
      const { container } = render(
        <ProgressIndicator steps={defaultSteps} currentStep={0} />
      );

      const firstStepCircle = container.querySelector(
        ".rounded-full.flex.items-center"
      );
      expect(firstStepCircle).toHaveClass("bg-primary");
    });

    it("should render all steps with primary color when on last step", () => {
      const { container } = render(
        <ProgressIndicator steps={defaultSteps} currentStep={2} />
      );

      const stepCircles = container.querySelectorAll(
        ".rounded-full.flex.items-center"
      );

      // All steps should have primary background when on last step
      expect(stepCircles[0]).toHaveClass("bg-primary");
      expect(stepCircles[1]).toHaveClass("bg-primary");
      expect(stepCircles[2]).toHaveClass("bg-primary");
    });

    it("should apply muted text color to future steps", () => {
      render(<ProgressIndicator steps={defaultSteps} currentStep={0} />);

      // Future steps should have muted text
      const personalizeLabel = screen.getByText("Personalize");
      const finishLabel = screen.getByText("Finish");

      expect(personalizeLabel).toHaveClass("text-muted-foreground");
      expect(finishLabel).toHaveClass("text-muted-foreground");
    });

    it("should apply foreground text color to current and past steps", () => {
      render(<ProgressIndicator steps={defaultSteps} currentStep={1} />);

      // Current and past steps should have foreground text
      const connectLabel = screen.getByText("Connect Sources");
      const personalizeLabel = screen.getByText("Personalize");

      expect(connectLabel).toHaveClass("text-foreground");
      expect(personalizeLabel).toHaveClass("text-foreground");
    });
  });

  describe("connector line states", () => {
    it("should apply primary color to connector lines before current step", () => {
      const { container } = render(
        <ProgressIndicator steps={defaultSteps} currentStep={2} />
      );

      const connectorLines = container.querySelectorAll(".h-0\\.5");

      // Both connector lines should be primary (all steps completed or current)
      expect(connectorLines[0]).toHaveClass("bg-primary");
      expect(connectorLines[1]).toHaveClass("bg-primary");
    });

    it("should apply secondary color to connector lines after current step", () => {
      const { container } = render(
        <ProgressIndicator steps={defaultSteps} currentStep={0} />
      );

      const connectorLines = container.querySelectorAll(".h-0\\.5");

      // Both connector lines should be secondary (current is first step)
      expect(connectorLines[0]).toHaveClass("bg-secondary");
      expect(connectorLines[1]).toHaveClass("bg-secondary");
    });
  });

  describe("edge cases", () => {
    it("should handle single step", () => {
      render(<ProgressIndicator steps={["Only Step"]} currentStep={0} />);

      expect(screen.getByText("Only Step")).toBeInTheDocument();
      expect(screen.getByText("1")).toBeInTheDocument();
    });

    it("should not render connector lines for single step", () => {
      const { container } = render(
        <ProgressIndicator steps={["Only Step"]} currentStep={0} />
      );

      const connectorLines = container.querySelectorAll(".h-0\\.5");
      expect(connectorLines).toHaveLength(0);
    });

    it("should handle many steps", () => {
      const manySteps = ["Step 1", "Step 2", "Step 3", "Step 4", "Step 5"];
      render(<ProgressIndicator steps={manySteps} currentStep={2} />);

      manySteps.forEach((step) => {
        expect(screen.getByText(step)).toBeInTheDocument();
      });
    });

    it("should handle empty steps array", () => {
      const { container } = render(
        <ProgressIndicator steps={[]} currentStep={0} />
      );

      // Should render container but no steps
      expect(container.querySelector(".mb-8")).toBeInTheDocument();
    });
  });
});
