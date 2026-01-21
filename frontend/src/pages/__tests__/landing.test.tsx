/**
 * Tests for LandingPage component.
 * Tests hero section, feature grid, auth modal, and navigation.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import LandingPage from "../landing";

// Mock scrollIntoView
Element.prototype.scrollIntoView = vi.fn();

// Mock useAuth hook
const mockLogin = vi.fn();
const mockSignup = vi.fn();
const mockOauthLogin = vi.fn();

vi.mock("@/hooks/use-auth", () => ({
  useAuth: () => ({
    login: mockLogin,
    signup: mockSignup,
    oauthLogin: mockOauthLogin,
    isLoggingIn: false,
    isSigningUp: false,
    loginError: null,
    signupError: null,
  }),
}));

// Mock useToast hook
const mockToast = vi.fn();
vi.mock("@/hooks/use-toast", () => ({
  useToast: () => ({
    toast: mockToast,
  }),
}));

describe("LandingPage", () => {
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
        <LandingPage />
      </QueryClientProvider>
    );

  describe("rendering", () => {
    it("should render page title - Continuum", () => {
      renderPage();
      expect(screen.getByText("Continuum")).toBeInTheDocument();
    });

    it("should render hero heading", () => {
      renderPage();
      // The heading contains "Your Personal" and "Context Engine" in separate elements
      const heading = screen.getByRole("heading", { level: 1 });
      expect(heading).toHaveTextContent(/Your Personal/i);
      expect(heading).toHaveTextContent(/Context Engine/i);
    });

    it("should render hero description", () => {
      renderPage();
      expect(
        screen.getByText(/AI that remembers your relationships/i)
      ).toBeInTheDocument();
    });

    it("should render Get Started button", () => {
      renderPage();
      const getStartedButtons = screen.getAllByRole("button", {
        name: /Get Started/i,
      });
      expect(getStartedButtons.length).toBeGreaterThan(0);
    });

    it("should render How it works button", () => {
      renderPage();
      expect(
        screen.getByRole("button", { name: /How it works/i })
      ).toBeInTheDocument();
    });

    it("should render Sign In button in nav", () => {
      renderPage();
      expect(
        screen.getByRole("button", { name: /Sign In/i })
      ).toBeInTheDocument();
    });
  });

  describe("feature grid", () => {
    it("should render Universal Ingestion feature", () => {
      renderPage();
      expect(screen.getByText("Universal Ingestion")).toBeInTheDocument();
      expect(screen.getByText(/Connects to your existing tools/i)).toBeInTheDocument();
    });

    it("should render Active Memory feature", () => {
      renderPage();
      expect(screen.getByText("Active Memory")).toBeInTheDocument();
      expect(
        screen.getByText(/Extracts facts and entities automatically/i)
      ).toBeInTheDocument();
    });

    it("should render Provenance First feature", () => {
      renderPage();
      expect(screen.getByText("Provenance First")).toBeInTheDocument();
      expect(screen.getByText(/Every answer is cited/i)).toBeInTheDocument();
    });
  });

  describe("how it works section", () => {
    it("should render How It Works heading", () => {
      renderPage();
      expect(screen.getByText("How It Works")).toBeInTheDocument();
    });

    it("should render step 1 - Connect Your Data", () => {
      renderPage();
      expect(screen.getByText("Connect Your Data")).toBeInTheDocument();
    });

    it("should render step 2 - AI Extracts Facts", () => {
      renderPage();
      expect(screen.getByText("AI Extracts Facts")).toBeInTheDocument();
    });

    it("should render step 3 - Ask Anything", () => {
      renderPage();
      expect(screen.getByText("Ask Anything")).toBeInTheDocument();
    });

    it("should render step descriptions", () => {
      renderPage();
      expect(screen.getByText(/Link your Gmail/i)).toBeInTheDocument();
      expect(screen.getByText(/Our AI identifies people/i)).toBeInTheDocument();
      expect(screen.getByText(/When did I last talk to Sarah/i)).toBeInTheDocument();
    });

    it("should render call to action at bottom", () => {
      renderPage();
      expect(
        screen.getByText(/Ready to remember everything/i)
      ).toBeInTheDocument();
    });
  });

  describe("navigation", () => {
    it("should scroll to how it works section when button clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      const howItWorksButton = screen.getByRole("button", {
        name: /How it works/i,
      });
      await user.click(howItWorksButton);

      expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith({
        behavior: "smooth",
      });
    });
  });

  describe("auth modal", () => {
    it("should not show auth modal initially", () => {
      renderPage();
      expect(screen.queryByText("Welcome Back")).not.toBeInTheDocument();
      expect(screen.queryByText("Create Account")).not.toBeInTheDocument();
    });

    it("should show auth modal when Sign In clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      expect(screen.getByText("Welcome Back")).toBeInTheDocument();
    });

    it("should show signup modal when Get Started clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      const getStartedButtons = screen.getAllByRole("button", {
        name: /Get Started/i,
      });
      await user.click(getStartedButtons[0]);

      expect(screen.getByText("Create Account")).toBeInTheDocument();
    });

    it("should render email input in modal", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      expect(screen.getByPlaceholderText("Email")).toBeInTheDocument();
    });

    it("should render password input in modal", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      expect(screen.getByPlaceholderText("Password")).toBeInTheDocument();
    });

    it("should render Google login button in modal", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      expect(
        screen.getByRole("button", { name: /Google/i })
      ).toBeInTheDocument();
    });

    it("should toggle to signup mode when link clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      // Open sign in modal - first Sign In button is in nav
      const navButtons = screen.getAllByRole("button", { name: /Sign In/i });
      await user.click(navButtons[0]);
      expect(screen.getByText("Welcome Back")).toBeInTheDocument();

      // Click Sign Up link inside modal - it's a button element styled as link
      const signUpText = screen.getByText("Sign Up");
      await user.click(signUpText);
      expect(screen.getByText("Create Account")).toBeInTheDocument();
    });

    it("should toggle back to login mode when link clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      // Open signup modal directly
      const getStartedButtons = screen.getAllByRole("button", {
        name: /Get Started/i,
      });
      await user.click(getStartedButtons[0]);
      expect(screen.getByText("Create Account")).toBeInTheDocument();

      // Click Sign In link inside modal - find all Sign In buttons and get the one in modal
      const signInButtons = screen.getAllByRole("button", { name: /Sign In/i });
      // The modal link is the last one (inside the modal)
      await user.click(signInButtons[signInButtons.length - 1]);
      expect(screen.getByText("Welcome Back")).toBeInTheDocument();
    });

    it("should close modal when clicking backdrop", async () => {
      const user = userEvent.setup();
      renderPage();

      // Click nav sign in button
      const navButtons = screen.getAllByRole("button", { name: /Sign In/i });
      await user.click(navButtons[0]);
      expect(screen.getByText("Welcome Back")).toBeInTheDocument();

      // Click backdrop
      const backdrop = document.querySelector(".fixed.inset-0.z-50");
      if (backdrop) {
        await user.click(backdrop);
      }

      await waitFor(() => {
        expect(screen.queryByText("Welcome Back")).not.toBeInTheDocument();
      });
    });

    it("should not close modal when clicking modal content", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      // Click on modal content
      const modalContent = screen.getByText("Welcome Back").closest("div");
      if (modalContent) {
        await user.click(modalContent);
      }

      // Modal should still be visible
      expect(screen.getByText("Welcome Back")).toBeInTheDocument();
    });
  });

  describe("form submission", () => {
    it("should call login with credentials on sign in submit", async () => {
      const user = userEvent.setup();
      renderPage();

      // Click nav sign in button
      const navButtons = screen.getAllByRole("button", { name: /Sign In/i });
      await user.click(navButtons[0]);

      const emailInput = screen.getByPlaceholderText("Email");
      const passwordInput = screen.getByPlaceholderText("Password");

      // Find the submit button inside the modal (should be a submit type button)
      const modal = screen.getByText("Welcome Back").closest("div");
      const submitButton = modal?.querySelector('button[type="submit"]');

      await user.type(emailInput, "test@example.com");
      await user.type(passwordInput, "password123");
      if (submitButton) {
        await user.click(submitButton);
      }

      expect(mockLogin).toHaveBeenCalledWith(
        { email: "test@example.com", password: "password123" },
        expect.any(Object)
      );
    });

    it("should call signup with credentials on sign up submit", async () => {
      const user = userEvent.setup();
      renderPage();

      const getStartedButtons = screen.getAllByRole("button", {
        name: /Get Started/i,
      });
      await user.click(getStartedButtons[0]);

      const emailInput = screen.getByPlaceholderText("Email");
      const passwordInput = screen.getByPlaceholderText("Password");

      // Find the submit button inside the modal
      const modal = screen.getByText("Create Account").closest("div");
      const submitButton = modal?.querySelector('button[type="submit"]');

      await user.type(emailInput, "new@example.com");
      await user.type(passwordInput, "newpassword123");
      if (submitButton) {
        await user.click(submitButton);
      }

      expect(mockSignup).toHaveBeenCalledWith(
        { email: "new@example.com", password: "newpassword123" },
        expect.any(Object)
      );
    });

    it("should call oauthLogin when Google button clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      // Click nav sign in button
      const navButtons = screen.getAllByRole("button", { name: /Sign In/i });
      await user.click(navButtons[0]);

      const googleButton = screen.getByRole("button", { name: /Google/i });
      await user.click(googleButton);

      expect(mockOauthLogin).toHaveBeenCalledWith("google");
    });
  });

  describe("input validation", () => {
    it("should require email field", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      const emailInput = screen.getByPlaceholderText("Email");
      expect(emailInput).toHaveAttribute("required");
    });

    it("should require password field", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      const passwordInput = screen.getByPlaceholderText("Password");
      expect(passwordInput).toHaveAttribute("required");
    });

    it("should have minimum password length", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      const passwordInput = screen.getByPlaceholderText("Password");
      expect(passwordInput).toHaveAttribute("minLength", "6");
    });

    it("should have correct email input type", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      const emailInput = screen.getByPlaceholderText("Email");
      expect(emailInput).toHaveAttribute("type", "email");
    });

    it("should have correct password input type", async () => {
      const user = userEvent.setup();
      renderPage();

      const signInButton = screen.getByRole("button", { name: /Sign In/i });
      await user.click(signInButton);

      const passwordInput = screen.getByPlaceholderText("Password");
      expect(passwordInput).toHaveAttribute("type", "password");
    });
  });

  describe("status indicator", () => {
    it("should show operational status badge", () => {
      renderPage();
      expect(screen.getByText(/System Operational/i)).toBeInTheDocument();
    });
  });

  describe("layout", () => {
    it("should have background gradients", () => {
      const { container } = renderPage();
      const gradients = container.querySelectorAll(".blur-\\[100px\\]");
      expect(gradients.length).toBeGreaterThanOrEqual(2);
    });

    it("should have navigation bar", () => {
      const { container } = renderPage();
      const nav = container.querySelector("nav");
      expect(nav).toBeInTheDocument();
    });

    it("should have main content area", () => {
      const { container } = renderPage();
      const main = container.querySelector("main");
      expect(main).toBeInTheDocument();
    });
  });
});
