/**
 * Tests for SourcesPage component.
 * Tests source categories, connection modals, disconnect flow, and OAuth handling.
 */

import "@testing-library/jest-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import SourcesPage from "../sources";
import type { DataSource } from "@/types";

// Mock wouter
vi.mock("wouter", () => ({
  Link: ({ href, children }: { href: string; children: React.ReactNode }) => (
    <a href={href}>{children}</a>
  ),
  useLocation: () => ["/sources", vi.fn()],
  useRoute: () => [false, {}],
}));

// Mock the SidebarLayout
vi.mock("@/components/layout", () => ({
  SidebarLayout: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="sidebar-layout">{children}</div>
  ),
}));

// Mock useToast hook
const mockToast = vi.fn();
vi.mock("@/hooks/use-toast", () => ({
  useToast: () => ({
    toast: mockToast,
  }),
}));

// Mock useSources and useDisconnectSource hooks
const mockRefetch = vi.fn();
const mockDisconnectMutate = vi.fn();
let mockConnectedSources: DataSource[] = [];

vi.mock("@/hooks/use-continuum", () => ({
  useSources: () => ({
    data: mockConnectedSources,
    isLoading: false,
    refetch: mockRefetch,
  }),
  useDisconnectSource: () => ({
    mutate: mockDisconnectMutate,
    isPending: false,
  }),
}));

// Mock source config
vi.mock("@/config/sources", () => ({
  SOURCE_CATEGORIES: {
    communication: {
      id: "communication",
      name: "Communication",
      description: "Email and messaging",
    },
    productivity: {
      id: "productivity",
      name: "Productivity",
      description: "Calendars and tasks",
    },
    social_professional: {
      id: "social_professional",
      name: "Social & Professional",
      description: "Social networks",
    },
    health_fitness: {
      id: "health_fitness",
      name: "Health & Fitness",
      description: "Health data",
    },
    media: {
      id: "media",
      name: "Media",
      description: "Photos and videos",
    },
    manual: {
      id: "manual",
      name: "Manual",
      description: "Manual input",
    },
  },
  getSourcesByCategory: () => ({
    communication: [
      {
        id: "gmail",
        name: "Gmail",
        sourceType: "google_gmail",
        category: "communication",
        available: true,
      },
    ],
    productivity: [
      {
        id: "google_calendar",
        name: "Google Calendar",
        sourceType: "google_calendar",
        category: "productivity",
        available: true,
      },
    ],
    social_professional: [
      {
        id: "linkedin",
        name: "LinkedIn",
        sourceType: "linkedin_import",
        category: "social_professional",
        available: true,
      },
    ],
    health_fitness: [],
    media: [],
    manual: [
      {
        id: "manual_notes",
        name: "Manual Notes",
        sourceType: "manual_notes",
        category: "manual",
        available: true,
      },
    ],
  }),
}));

// Mock source components
vi.mock("@/components/sources", () => ({
  SourceCard: ({
    source,
    connectedSource,
    onConnect,
    onDisconnect,
  }: {
    source: { id: string; name: string };
    connectedSource?: DataSource;
    onConnect: (source: { id: string; name: string }) => void;
    onDisconnect: (
      source: { id: string; name: string },
      dataSource: DataSource
    ) => void;
  }) => (
    <div data-testid={`source-card-${source.id}`}>
      <span>{source.name}</span>
      <button
        data-testid={`connect-${source.id}`}
        onClick={() => onConnect(source)}
      >
        Connect
      </button>
      {connectedSource && (
        <button
          data-testid={`disconnect-${source.id}`}
          onClick={() => onDisconnect(source, connectedSource)}
        >
          Disconnect
        </button>
      )}
    </div>
  ),
  SourceCategorySection: ({
    category,
    children,
  }: {
    category: { id: string; name: string };
    children: React.ReactNode;
  }) => (
    <div data-testid={`category-${category.id}`}>
      <h2>{category.name}</h2>
      {children}
    </div>
  ),
  GoogleServicesModal: ({
    open,
    onOpenChange,
    preSelectedService,
    connectedSources,
  }: {
    open: boolean;
    onOpenChange: (open: boolean) => void;
    preSelectedService?: string;
    connectedSources?: DataSource[];
  }) =>
    open ? (
      <div data-testid="google-modal">
        <span data-testid="preselected">{preSelectedService}</span>
        <button data-testid="close-google-modal" onClick={() => onOpenChange(false)}>
          Close
        </button>
      </div>
    ) : null,
  LinkedInImportModal: ({
    open,
    onOpenChange,
    onSuccess,
  }: {
    open: boolean;
    onOpenChange: (open: boolean) => void;
    onSuccess: () => void;
  }) =>
    open ? (
      <div data-testid="linkedin-modal">
        <button data-testid="close-linkedin-modal" onClick={() => onOpenChange(false)}>
          Close
        </button>
        <button data-testid="linkedin-success" onClick={onSuccess}>
          Import
        </button>
      </div>
    ) : null,
  ManualNotesModal: ({
    open,
    onOpenChange,
    onSuccess,
  }: {
    open: boolean;
    onOpenChange: (open: boolean) => void;
    onSuccess: () => void;
  }) =>
    open ? (
      <div data-testid="manual-notes-modal">
        <button
          data-testid="close-manual-notes-modal"
          onClick={() => onOpenChange(false)}
        >
          Close
        </button>
        <button data-testid="manual-notes-success" onClick={onSuccess}>
          Save
        </button>
      </div>
    ) : null,
  ConnectedSourcesList: ({
    connectedSources,
    isLoading,
    onDisconnect,
  }: {
    connectedSources?: DataSource[];
    isLoading: boolean;
    onDisconnect: (
      source: { id: string; name: string },
      dataSource: DataSource
    ) => void;
  }) => (
    <div data-testid="connected-sources-list">
      <span data-testid="connected-count">
        {connectedSources?.length ?? 0} connected
      </span>
    </div>
  ),
  DisconnectConfirmDialog: ({
    open,
    onOpenChange,
    sourceName,
    onConfirm,
    isDisconnecting,
  }: {
    open: boolean;
    onOpenChange: (open: boolean) => void;
    sourceName: string;
    onConfirm: (deleteData: boolean) => void;
    isDisconnecting: boolean;
  }) =>
    open ? (
      <div data-testid="disconnect-dialog">
        <span data-testid="disconnect-source-name">{sourceName}</span>
        <button
          data-testid="confirm-disconnect"
          onClick={() => onConfirm(false)}
        >
          Disconnect
        </button>
        <button
          data-testid="confirm-disconnect-delete"
          onClick={() => onConfirm(true)}
        >
          Disconnect & Delete
        </button>
        <button data-testid="cancel-disconnect" onClick={() => onOpenChange(false)}>
          Cancel
        </button>
      </div>
    ) : null,
}));

describe("SourcesPage", () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
        mutations: { retry: false },
      },
    });
    mockConnectedSources = [];

    // Mock window.location.search
    Object.defineProperty(window, "location", {
      value: {
        search: "",
        pathname: "/sources",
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
        <SourcesPage />
      </QueryClientProvider>
    );

  describe("rendering", () => {
    it("should render within SidebarLayout", () => {
      renderPage();
      expect(screen.getByTestId("sidebar-layout")).toBeInTheDocument();
    });

    it("should render page header with Data Sources title", () => {
      renderPage();
      expect(screen.getByText("Data Sources")).toBeInTheDocument();
    });

    it("should render page description", () => {
      renderPage();
      expect(
        screen.getByText(/Connect your digital life/i)
      ).toBeInTheDocument();
    });

    it("should render category sections", () => {
      renderPage();
      expect(screen.getByTestId("category-communication")).toBeInTheDocument();
      expect(screen.getByTestId("category-productivity")).toBeInTheDocument();
      expect(
        screen.getByTestId("category-social_professional")
      ).toBeInTheDocument();
      expect(screen.getByTestId("category-manual")).toBeInTheDocument();
    });

    it("should not render empty categories", () => {
      renderPage();
      expect(
        screen.queryByTestId("category-health_fitness")
      ).not.toBeInTheDocument();
      expect(screen.queryByTestId("category-media")).not.toBeInTheDocument();
    });

    it("should render source cards within categories", () => {
      renderPage();
      expect(screen.getByTestId("source-card-gmail")).toBeInTheDocument();
      expect(
        screen.getByTestId("source-card-google_calendar")
      ).toBeInTheDocument();
      expect(screen.getByTestId("source-card-linkedin")).toBeInTheDocument();
      expect(
        screen.getByTestId("source-card-manual_notes")
      ).toBeInTheDocument();
    });

    it("should render connected sources list", () => {
      renderPage();
      expect(screen.getByTestId("connected-sources-list")).toBeInTheDocument();
    });
  });

  describe("Google modal", () => {
    it("should open Google modal when Gmail connect clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-gmail"));

      expect(screen.getByTestId("google-modal")).toBeInTheDocument();
    });

    it("should preselect gmail service", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-gmail"));

      expect(screen.getByTestId("preselected")).toHaveTextContent("gmail");
    });

    it("should open Google modal when Calendar connect clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-google_calendar"));

      expect(screen.getByTestId("google-modal")).toBeInTheDocument();
    });

    it("should preselect calendar service", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-google_calendar"));

      expect(screen.getByTestId("preselected")).toHaveTextContent("calendar");
    });

    it("should close Google modal", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-gmail"));
      expect(screen.getByTestId("google-modal")).toBeInTheDocument();

      await user.click(screen.getByTestId("close-google-modal"));

      await waitFor(() => {
        expect(screen.queryByTestId("google-modal")).not.toBeInTheDocument();
      });
    });
  });

  describe("LinkedIn modal", () => {
    it("should open LinkedIn modal when LinkedIn connect clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-linkedin"));

      expect(screen.getByTestId("linkedin-modal")).toBeInTheDocument();
    });

    it("should close LinkedIn modal", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-linkedin"));
      await user.click(screen.getByTestId("close-linkedin-modal"));

      await waitFor(() => {
        expect(screen.queryByTestId("linkedin-modal")).not.toBeInTheDocument();
      });
    });

    it("should refetch and show toast on LinkedIn success", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-linkedin"));
      await user.click(screen.getByTestId("linkedin-success"));

      expect(mockRefetch).toHaveBeenCalled();
      expect(mockToast).toHaveBeenCalledWith({
        title: "LinkedIn data imported",
        description: expect.any(String),
      });
    });
  });

  describe("Manual Notes modal", () => {
    it("should open Manual Notes modal when connect clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-manual_notes"));

      expect(screen.getByTestId("manual-notes-modal")).toBeInTheDocument();
    });

    it("should close Manual Notes modal", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-manual_notes"));
      await user.click(screen.getByTestId("close-manual-notes-modal"));

      await waitFor(() => {
        expect(
          screen.queryByTestId("manual-notes-modal")
        ).not.toBeInTheDocument();
      });
    });

    it("should refetch and show toast on Manual Notes success", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("connect-manual_notes"));
      await user.click(screen.getByTestId("manual-notes-success"));

      expect(mockRefetch).toHaveBeenCalled();
      expect(mockToast).toHaveBeenCalledWith({
        title: "Notes added",
        description: expect.any(String),
      });
    });
  });

  describe("disconnect flow", () => {
    beforeEach(() => {
      mockConnectedSources = [
        {
          id: "source-1",
          sourceType: "google_gmail",
          syncStatus: "completed",
          createdAt: "2024-01-10T10:00:00Z",
          lastSyncAt: "2024-01-10T10:00:00Z",
        },
      ];
    });

    it("should show disconnect button for connected sources", () => {
      renderPage();
      expect(screen.getByTestId("disconnect-gmail")).toBeInTheDocument();
    });

    it("should open disconnect dialog when disconnect clicked", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("disconnect-gmail"));

      expect(screen.getByTestId("disconnect-dialog")).toBeInTheDocument();
    });

    it("should show source name in disconnect dialog", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("disconnect-gmail"));

      expect(screen.getByTestId("disconnect-source-name")).toHaveTextContent(
        "Gmail"
      );
    });

    it("should close disconnect dialog on cancel", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("disconnect-gmail"));
      await user.click(screen.getByTestId("cancel-disconnect"));

      await waitFor(() => {
        expect(
          screen.queryByTestId("disconnect-dialog")
        ).not.toBeInTheDocument();
      });
    });

    it("should call disconnect mutation on confirm", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("disconnect-gmail"));
      await user.click(screen.getByTestId("confirm-disconnect"));

      expect(mockDisconnectMutate).toHaveBeenCalledWith(
        { sourceId: "source-1", deleteData: false },
        expect.any(Object)
      );
    });

    it("should call disconnect mutation with deleteData on confirm delete", async () => {
      const user = userEvent.setup();
      renderPage();

      await user.click(screen.getByTestId("disconnect-gmail"));
      await user.click(screen.getByTestId("confirm-disconnect-delete"));

      expect(mockDisconnectMutate).toHaveBeenCalledWith(
        { sourceId: "source-1", deleteData: true },
        expect.any(Object)
      );
    });
  });

  describe("OAuth callback handling", () => {
    it("should handle oauth_success=true parameter", async () => {
      Object.defineProperty(window, "location", {
        value: {
          search: "?oauth_success=true",
          pathname: "/sources",
        },
        writable: true,
      });

      renderPage();

      await waitFor(() => {
        expect(mockRefetch).toHaveBeenCalled();
        expect(mockToast).toHaveBeenCalledWith({
          title: "Google account connected",
          description: expect.any(String),
        });
        expect(window.history.replaceState).toHaveBeenCalled();
      });
    });

    it("should handle oauth_error=true parameter", async () => {
      Object.defineProperty(window, "location", {
        value: {
          search: "?oauth_error=true&error_message=Access%20denied",
          pathname: "/sources",
        },
        writable: true,
      });

      renderPage();

      await waitFor(() => {
        expect(mockToast).toHaveBeenCalledWith({
          title: "Connection failed",
          description: "Access denied",
          variant: "destructive",
        });
        expect(window.history.replaceState).toHaveBeenCalled();
      });
    });

    it("should show default error message when no error_message", async () => {
      Object.defineProperty(window, "location", {
        value: {
          search: "?oauth_error=true",
          pathname: "/sources",
        },
        writable: true,
      });

      renderPage();

      await waitFor(() => {
        expect(mockToast).toHaveBeenCalledWith({
          title: "Connection failed",
          description: expect.stringContaining("Failed to connect"),
          variant: "destructive",
        });
      });
    });
  });

  describe("connected sources display", () => {
    it("should show connected count", () => {
      mockConnectedSources = [
        {
          id: "source-1",
          sourceType: "google_gmail",
          syncStatus: "completed",
          createdAt: "2024-01-10T10:00:00Z",
          lastSyncAt: "2024-01-10T10:00:00Z",
        },
        {
          id: "source-2",
          sourceType: "linkedin_import",
          syncStatus: "completed",
          createdAt: "2024-01-10T10:00:00Z",
          lastSyncAt: "2024-01-10T10:00:00Z",
        },
      ];

      renderPage();
      expect(screen.getByTestId("connected-count")).toHaveTextContent(
        "2 connected"
      );
    });

    it("should show 0 connected when no sources", () => {
      mockConnectedSources = [];
      renderPage();
      expect(screen.getByTestId("connected-count")).toHaveTextContent(
        "0 connected"
      );
    });
  });

  describe("accessibility", () => {
    it("should have proper heading hierarchy", () => {
      renderPage();
      const mainHeading = screen.getByRole("heading", { level: 1 });
      expect(mainHeading).toHaveTextContent("Data Sources");
    });

    it("should have category headings", () => {
      renderPage();
      expect(screen.getByText("Communication")).toBeInTheDocument();
      expect(screen.getByText("Productivity")).toBeInTheDocument();
    });
  });
});
