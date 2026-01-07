/**
 * Tests for authentication utilities.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { isUnauthorizedError, redirectToLogin } from "./auth-utils";

describe("isUnauthorizedError", () => {
  describe("with 401 unauthorized errors", () => {
    it("should return true for 401 Unauthorized error", () => {
      const error = new Error("401: Unauthorized");
      expect(isUnauthorizedError(error)).toBe(true);
    });

    it("should return true for 401 with additional message", () => {
      const error = new Error("401: Unauthorized - Invalid token");
      expect(isUnauthorizedError(error)).toBe(true);
    });

    it("should return true for 401 with details", () => {
      const error = new Error("401: Unauthorized access to resource");
      expect(isUnauthorizedError(error)).toBe(true);
    });
  });

  describe("with other errors", () => {
    it("should return false for 403 Forbidden", () => {
      const error = new Error("403: Forbidden");
      expect(isUnauthorizedError(error)).toBe(false);
    });

    it("should return false for 404 Not Found", () => {
      const error = new Error("404: Not Found");
      expect(isUnauthorizedError(error)).toBe(false);
    });

    it("should return false for 500 Server Error", () => {
      const error = new Error("500: Internal Server Error");
      expect(isUnauthorizedError(error)).toBe(false);
    });

    it("should return false for generic error", () => {
      const error = new Error("Something went wrong");
      expect(isUnauthorizedError(error)).toBe(false);
    });

    it("should return false for network error", () => {
      const error = new Error("Network request failed");
      expect(isUnauthorizedError(error)).toBe(false);
    });
  });

  describe("edge cases", () => {
    it("should return false for empty error message", () => {
      const error = new Error("");
      expect(isUnauthorizedError(error)).toBe(false);
    });

    it("should return false for partial match", () => {
      // "401:" without "Unauthorized" should not match
      const error = new Error("Error code 401");
      expect(isUnauthorizedError(error)).toBe(false);
    });

    it("should return false for case mismatch", () => {
      // Regex is case-sensitive
      const error = new Error("401: unauthorized");
      expect(isUnauthorizedError(error)).toBe(false);
    });
  });
});

describe("redirectToLogin", () => {
  let originalLocation: Location;

  beforeEach(() => {
    // Save original location
    originalLocation = window.location;

    // Mock location
    Object.defineProperty(window, "location", {
      value: { href: "" },
      writable: true,
    });

    // Use fake timers
    vi.useFakeTimers();
  });

  afterEach(() => {
    // Restore original location
    Object.defineProperty(window, "location", {
      value: originalLocation,
      writable: true,
    });

    // Restore real timers
    vi.useRealTimers();
  });

  it("should redirect to login after delay", () => {
    redirectToLogin();

    // Should not redirect immediately
    expect(window.location.href).toBe("");

    // Advance timers by 500ms
    vi.advanceTimersByTime(500);

    // Now should redirect
    expect(window.location.href).toBe("/api/login");
  });

  it("should call toast when provided", () => {
    const mockToast = vi.fn();

    redirectToLogin(mockToast);

    expect(mockToast).toHaveBeenCalledWith({
      title: "Unauthorized",
      description: "You are logged out. Logging in again...",
      variant: "destructive",
    });
  });

  it("should work without toast", () => {
    // Should not throw when toast is not provided
    expect(() => redirectToLogin()).not.toThrow();

    vi.advanceTimersByTime(500);
    expect(window.location.href).toBe("/api/login");
  });

  it("should show toast before redirecting", () => {
    const mockToast = vi.fn();

    redirectToLogin(mockToast);

    // Toast should be called immediately
    expect(mockToast).toHaveBeenCalled();

    // But redirect happens after delay
    expect(window.location.href).toBe("");

    vi.advanceTimersByTime(500);
    expect(window.location.href).toBe("/api/login");
  });
});
