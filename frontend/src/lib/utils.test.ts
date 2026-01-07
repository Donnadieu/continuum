/**
 * Tests for utility functions.
 */

import { describe, expect, it } from "vitest";
import { cn } from "./utils";

describe("cn (class name utility)", () => {
  describe("basic class merging", () => {
    it("should merge multiple class strings", () => {
      const result = cn("foo", "bar");
      expect(result).toBe("foo bar");
    });

    it("should handle single class", () => {
      const result = cn("foo");
      expect(result).toBe("foo");
    });

    it("should handle empty inputs", () => {
      const result = cn();
      expect(result).toBe("");
    });

    it("should filter out falsy values", () => {
      const result = cn("foo", null, undefined, false, "bar");
      expect(result).toBe("foo bar");
    });
  });

  describe("conditional classes", () => {
    it("should include class when condition is true", () => {
      const isActive = true;
      const result = cn("base", isActive && "active");
      expect(result).toBe("base active");
    });

    it("should exclude class when condition is false", () => {
      const isActive = false;
      const result = cn("base", isActive && "active");
      expect(result).toBe("base");
    });

    it("should handle object syntax for conditionals", () => {
      const result = cn("base", { active: true, disabled: false });
      expect(result).toBe("base active");
    });
  });

  describe("tailwind class merging", () => {
    it("should merge conflicting tailwind classes", () => {
      // twMerge should keep the last conflicting class
      const result = cn("px-2", "px-4");
      expect(result).toBe("px-4");
    });

    it("should merge conflicting text colors", () => {
      const result = cn("text-red-500", "text-blue-500");
      expect(result).toBe("text-blue-500");
    });

    it("should merge conflicting background colors", () => {
      const result = cn("bg-white", "bg-gray-100");
      expect(result).toBe("bg-gray-100");
    });

    it("should preserve non-conflicting classes", () => {
      const result = cn("px-2 py-4", "text-sm font-bold");
      expect(result).toBe("px-2 py-4 text-sm font-bold");
    });

    it("should handle complex tailwind merging", () => {
      const result = cn(
        "rounded-lg border p-4",
        "hover:bg-gray-50",
        "text-sm",
        "p-6" // Should override p-4
      );
      expect(result).toContain("rounded-lg");
      expect(result).toContain("border");
      expect(result).toContain("p-6");
      expect(result).not.toContain("p-4");
    });
  });

  describe("array inputs", () => {
    it("should handle array of classes", () => {
      const result = cn(["foo", "bar"]);
      expect(result).toBe("foo bar");
    });

    it("should handle nested arrays", () => {
      const result = cn(["foo", ["bar", "baz"]]);
      expect(result).toBe("foo bar baz");
    });
  });

  describe("real-world usage patterns", () => {
    it("should work for button variants", () => {
      const variant = "primary";
      const size = "lg";

      const result = cn(
        "rounded font-medium transition-colors",
        variant === "primary" && "bg-blue-500 text-white",
        variant === "secondary" && "bg-gray-200 text-gray-800",
        size === "sm" && "px-2 py-1 text-sm",
        size === "lg" && "px-6 py-3 text-lg"
      );

      expect(result).toContain("rounded");
      expect(result).toContain("bg-blue-500");
      expect(result).toContain("px-6");
      expect(result).not.toContain("bg-gray-200");
      expect(result).not.toContain("px-2");
    });

    it("should work for responsive classes", () => {
      const result = cn("w-full", "md:w-1/2", "lg:w-1/3");
      expect(result).toBe("w-full md:w-1/2 lg:w-1/3");
    });

    it("should work for state classes", () => {
      const result = cn(
        "border",
        "focus:ring-2 focus:ring-blue-500",
        "hover:border-gray-400"
      );
      expect(result).toContain("focus:ring-2");
      expect(result).toContain("hover:border-gray-400");
    });
  });
});
