/**
 * Tests for NotFound (404) page component.
 */

import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import NotFound from "../not-found";

describe("NotFound", () => {
  describe("rendering", () => {
    it("should render 404 heading", () => {
      render(<NotFound />);
      expect(
        screen.getByRole("heading", { name: /404 Page Not Found/i })
      ).toBeInTheDocument();
    });

    it("should render helpful message", () => {
      render(<NotFound />);
      expect(
        screen.getByText(/Did you forget to add the page to the router/i)
      ).toBeInTheDocument();
    });

    it("should render error icon", () => {
      const { container } = render(<NotFound />);
      const svg = container.querySelector("svg");
      expect(svg).toBeInTheDocument();
    });

    it("should render within a card", () => {
      const { container } = render(<NotFound />);
      // Card has specific max-width class
      const card = container.querySelector(".max-w-md");
      expect(card).toBeInTheDocument();
    });
  });

  describe("layout", () => {
    it("should be centered on page", () => {
      const { container } = render(<NotFound />);
      const wrapper = container.firstChild;
      expect(wrapper).toHaveClass("flex");
      expect(wrapper).toHaveClass("items-center");
      expect(wrapper).toHaveClass("justify-center");
    });

    it("should take full viewport height", () => {
      const { container } = render(<NotFound />);
      const wrapper = container.firstChild;
      expect(wrapper).toHaveClass("min-h-screen");
    });
  });

  describe("accessibility", () => {
    it("should have proper heading hierarchy", () => {
      render(<NotFound />);
      const heading = screen.getByRole("heading", { level: 1 });
      expect(heading).toBeInTheDocument();
    });
  });
});
