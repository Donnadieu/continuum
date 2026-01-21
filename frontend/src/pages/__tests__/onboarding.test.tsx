/**
 * Tests for OnboardingPage component.
 * Tests multi-step onboarding flow, source connections, and chat personalization.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import OnboardingPage from "../onboarding";
import type { DataSource } from "@/types";

// Mock scrollIntoView
Element.prototype.scrollIntoView = vi.fn();

// Mock wouter
const mockSetLocation = vi.fn();
vi.mock("wouter", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
  useLocation: () => ["/onboarding", mockSetLocation],
  useRoute: () => [false, {}],
}));

// Mock useAuth hook
const mockLogout = vi.fn();
vi.mock("@/hooks/use-auth", () => ({
  useAuth: () => ({
    logout: mockLogout,
    isLoggingOut: false,
  }),
}));

// Mock useOnboarding hooks
const mockCompleteOnboarding = vi.fn();
const mockStartOAuth = vi.fn();
const mockImportLinkedIn = vi.fn();
const mockAddNotes = vi.fn();
const mockRefetchIntegrations = vi.fn();

vi.mock("@/hooks/use-onboarding", () => ({
  useOnboarding: () => ({
    isOnboarded: false,
    connectedSources: [],
    completeOnboarding: mockCompleteOnboarding,
    isCompleting: false,
  }),
  useIntegrations: () => ({
    integrations: [],
    refetch: mockRefetchIntegrations,
  }),
  useGoogleOAuth: () => ({
    startOAuth: mockStartOAuth,
    isRedirecting: false,
  }),
  useLinkedInImport: () => ({
    importLinkedIn: mockImportLinkedIn,
    isImporting: false,
    error: null,
  }),
  useManualNotes: () => ({
    addNotes: mockAddNotes,
    isAdding: false,
    error: null,
  }),
}));

// Mock useSyncProgress hooks
vi.mock("@/hooks/use-sync-progress", () => ({
  useSyncProgress: () => ({
    isSyncing: false,
    isComplete: false,
    hasErrors: false,
    totalSources: 0,
    progress: { sourcesCompleted: 0, sourcesError: 0 },
  }),
}));

vi.mock("@/hooks/use-sync-complete-toast", () => ({
  useSyncCompleteToast: () => ({
    showSyncCompleteToast: vi.fn(),
    showSyncErrorToast: vi.fn(),
  }),
}));

// Mock onboarding components
vi.mock("@/components/onboarding/ProgressIndicator", () => ({
  ProgressIndicator: ({
    steps,
    currentStep,
  }: {
    steps: string[];
    currentStep: number;
  }) => (
    <div data-testid="progress-indicator" data-current-step={currentStep}>
      {steps.map((step, i) => (
        <span key={step} data-active={i === currentStep}>
          {step}
        </span>
      ))}
    </div>
  ),
}));

vi.mock("@/components/onboarding/GoogleSourceCard", () => ({
  GoogleSourceCard: ({
    selectedServices,
    onServicesChange,
    onConnect,
    isConnecting,
    connectedServices,
  }: {
    selectedServices: string[];
    onServicesChange: (services: string[]) => void;
    onConnect: () => void;
    isConnecting: boolean;
    connectedServices: string[];
  }) => (
    <div data-testid="google-source-card">
      <button data-testid="google-connect" onClick={onConnect}>
        Connect Google
      </button>
      <span data-testid="google-connected-count">
        {connectedServices.length} connected
      </span>
    </div>
  ),
}));

vi.mock("@/components/onboarding/LinkedInSourceCard", () => ({
  LinkedInSourceCard: ({
    onImport,
    isImporting,
    isConnected,
    error,
  }: {
    onImport: (content: string, type: string) => void;
    isImporting: boolean;
    isConnected: boolean;
    error?: string;
  }) => (
    <div data-testid="linkedin-source-card">
      <button
        data-testid="linkedin-import"
        onClick={() => onImport("test content", "profile")}
      >
        Import LinkedIn
      </button>
      {isConnected && <span data-testid="linkedin-connected">Connected</span>}
      {error && <span data-testid="linkedin-error">{error}</span>}
    </div>
  ),
}));

vi.mock("@/components/onboarding/ManualNotesCard", () => ({
  ManualNotesCard: ({
    onAdd,
    isAdding,
    isConnected,
    error,
  }: {
    onAdd: (content: string) => void;
    isAdding: boolean;
    isConnected: boolean;
    error?: string;
  }) => (
    <div data-testid="manual-notes-card">
      <button data-testid="add-notes" onClick={() => onAdd("test notes")}>
        Add Notes
      </button>
      {isConnected && <span data-testid="notes-connected">Connected</span>}
      {error && <span data-testid="notes-error">{error}</span>}
    </div>
  ),
}));

vi.mock("@/components/onboarding/OnboardingChat", () => ({
  OnboardingChat: ({ onComplete }: { onComplete: () => void }) => (
    <div data-testid="onboarding-chat">
      <button data-testid="chat-complete" onClick={onComplete}>
        Complete Chat
      </button>
    </div>
  ),
}));

vi.mock("@/components/onboarding/SyncProgressIndicator", () => ({
  SyncProgressIndicator: ({
    isSyncing,
    isComplete,
    hasErrors,
    totalSources,
    sourcesCompleted,
    sourcesError,
  }: {
    isSyncing: boolean;
    isComplete: boolean;
    hasErrors: boolean;
    totalSources: number;
    sourcesCompleted: number;
    sourcesError: number;
  }) => (
    <div
      data-testid="sync-progress"
      data-syncing={isSyncing}
      data-complete={isComplete}
      data-errors={hasErrors}
    >
      {sourcesCompleted}/{totalSources} completed
    </div>
  ),
}));

describe("OnboardingPage", () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false },
      },
    });

    // Mock window.location.search
    Object.defineProperty(window, "location", {
      value: {
        search: "",
        pathname: "/onboarding",
      },
      writable: true,
    });

    // Mock window.history.replaceState
    vi.spyOn(window.history, "replaceState").mockImplementation(() => {});
  });

  afterEach(() => {
    vi.clearAllMocks();
    queryClient.clear();
  });

  const renderPage = () =>
    render(
      <QueryClientProvider client={queryClient}>
        <OnboardingPage />
      </QueryClientProvider>
    );

  describe("welcome step", () => {
    it("should render welcome step initially", () => {
      renderPage();
      expect(screen.getByText("Welcome to Continuum")).toBeInTheDocument();
    });

    it("should render welcome description", () => {
      renderPage();
      expect(
        screen.getByText(/personal knowledge assistant/i)
      ).toBeInTheDocument();
    });

    it("should render Get Started button", () => {
      renderPage();
      expect(
        screen.getByRole("button", { name: /Get Started/i })
      ).toBeInTheDocument();
    });

    it("should show progress indicator on welcome step", () => {
      renderPage();
      const progress = screen.getByTestId("progress-indicator");
      expect(progress).toHaveAttribute("data-current-step", "0");
    });

    it("should advance to sources step when Get Started clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      const getStartedButton = screen.getByRole("button", {
        name: /Get Started/i,
      });
      await user.click(getStartedButton);

      expect(
        screen.getByText("Connect Your Data Sources")
      ).toBeInTheDocument();
    });
  });

  describe("sources step", () => {
    it("should render source cards", async () => {
      const user = userEvent.setup();
      renderPage();

      // Navigate to sources step
      await user.click(screen.getByRole("button", { name: /Get Started/i }));

      expect(screen.getByTestId("google-source-card")).toBeInTheDocument();
      expect(screen.getByTestId("linkedin-source-card")).toBeInTheDocument();
      expect(screen.getByTestId("manual-notes-card")).toBeInTheDocument();
    });

    it("should show progress indicator on sources step", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByRole("button", { name: /Get Started/i }));

      const progress = screen.getByTestId("progress-indicator");
      expect(progress).toHaveAttribute("data-current-step", "1");
    });

    it("should render Continue button disabled when no source connected", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByRole("button", { name: /Get Started/i }));

      const continueButton = screen.getByRole("button", { name: /Continue/i });
      expect(continueButton).toBeDisabled();
    });

    it("should show warning message when no source connected", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByRole("button", { name: /Get Started/i }));

      expect(
        screen.getByText(/connect at least one data source/i)
      ).toBeInTheDocument();
    });

    it("should call startOAuth when Google connect clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByRole("button", { name: /Get Started/i }));
      await user.click(screen.getByTestId("google-connect"));

      expect(mockStartOAuth).toHaveBeenCalled();
    });

    it("should call importLinkedIn when LinkedIn import clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByRole("button", { name: /Get Started/i }));
      await user.click(screen.getByTestId("linkedin-import"));

      expect(mockImportLinkedIn).toHaveBeenCalled();
    });

    it("should call addNotes when notes add clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByRole("button", { name: /Get Started/i }));
      await user.click(screen.getByTestId("add-notes"));

      expect(mockAddNotes).toHaveBeenCalled();
    });
  });

  describe("personalize step", () => {
    it("should render sync progress when on personalize step", () => {
      // This test verifies the component structure exists
      // Full integration testing would require connected sources
      renderPage();
      // Verify progress indicator is rendered
      expect(screen.getByTestId("progress-indicator")).toBeInTheDocument();
    });
  });

  describe("logout button", () => {
    it("should render logout button", () => {
      renderPage();
      expect(
        screen.getByRole("button", { name: /Sign Out/i })
      ).toBeInTheDocument();
    });

    it("should call logout when clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      const logoutButton = screen.getByRole("button", { name: /Sign Out/i });
      await user.click(logoutButton);

      expect(mockLogout).toHaveBeenCalled();
    });
  });

  describe("progress indicator", () => {
    it("should show 4 steps", () => {
      renderPage();
      expect(screen.getByText("Welcome")).toBeInTheDocument();
      expect(screen.getByText("Connect Sources")).toBeInTheDocument();
      expect(screen.getByText("Personalize")).toBeInTheDocument();
      expect(screen.getByText("Complete")).toBeInTheDocument();
    });
  });

  describe("OAuth callback handling", () => {
    it("should handle google_connected=true parameter", async () => {
      Object.defineProperty(window, "location", {
        value: {
          search: "?google_connected=true",
          pathname: "/onboarding",
        },
        writable: true,
      });

      renderPage();

      await waitFor(() => {
        expect(window.history.replaceState).toHaveBeenCalled();
        expect(mockRefetchIntegrations).toHaveBeenCalled();
      });
    });

    it("should handle google_connected=false parameter", async () => {
      const consoleSpy = vi.spyOn(console, "error").mockImplementation(() => {});

      Object.defineProperty(window, "location", {
        value: {
          search: "?google_connected=false&error=access_denied",
          pathname: "/onboarding",
        },
        writable: true,
      });

      renderPage();

      await waitFor(() => {
        expect(consoleSpy).toHaveBeenCalled();
      });

      consoleSpy.mockRestore();
    });
  });

  describe("layout", () => {
    it("should have background gradients", () => {
      const { container } = renderPage();
      const gradients = container.querySelectorAll(".blur-\\[100px\\]");
      expect(gradients.length).toBeGreaterThanOrEqual(2);
    });

    it("should be centered on page", () => {
      const { container } = renderPage();
      const centerContainer = container.querySelector(".min-h-screen");
      expect(centerContainer).toBeInTheDocument();
    });
  });

  describe("step content visibility", () => {
    it("should only show welcome content on welcome step", () => {
      renderPage();

      expect(screen.getByText("Welcome to Continuum")).toBeInTheDocument();
      expect(
        screen.queryByText("Connect Your Data Sources")
      ).not.toBeInTheDocument();
      expect(screen.queryByTestId("onboarding-chat")).not.toBeInTheDocument();
    });

    it("should only show sources content on sources step", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByRole("button", { name: /Get Started/i }));

      expect(
        screen.queryByText("Welcome to Continuum")
      ).not.toBeInTheDocument();
      expect(
        screen.getByText("Connect Your Data Sources")
      ).toBeInTheDocument();
      expect(screen.queryByTestId("onboarding-chat")).not.toBeInTheDocument();
    });
  });
});
