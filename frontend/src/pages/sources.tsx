/**
 * Data Sources page - displays all available and coming-soon data sources organized by category.
 */

import { useState, useEffect } from "react";
import { SidebarLayout } from "@/components/layout";
import { useSources, useDisconnectSource } from "@/hooks/use-continuum";
import { integrationsApi } from "@/lib/api";
import { Database } from "lucide-react";
import {
  SourceCard,
  SourceCategorySection,
  GoogleServicesModal,
  LinkedInImportModal,
  ManualNotesModal,
  ConnectedSourcesList,
  DisconnectConfirmDialog,
} from "@/components/sources";
import {
  SOURCE_CATEGORIES,
  getSourcesByCategory,
  type SourceCategory,
  type SourceConfig,
} from "@/config/sources";
import type { DataSource } from "@/types";
import { useToast } from "@/hooks/use-toast";

/**
 * Order of category sections to display.
 */
const CATEGORY_ORDER: SourceCategory[] = [
  "communication",
  "productivity",
  "social_professional",
  "health_fitness",
  "media",
  "manual",
];

/**
 * Find a connected data source matching the source config's sourceType.
 */
function findConnectedSource(
  sourceConfig: SourceConfig,
  connectedSources: DataSource[] | undefined
): DataSource | undefined {
  if (!connectedSources) return undefined;
  return connectedSources.find(
    (ds) => ds.sourceType === sourceConfig.sourceType
  );
}

/** Google source IDs for OAuth flow */
const GOOGLE_SOURCE_IDS = ["gmail", "google_calendar", "google_contacts"];

/** Map source IDs to Google service IDs */
const SOURCE_ID_TO_GOOGLE_SERVICE: Record<string, string> = {
  gmail: "gmail",
  google_calendar: "calendar",
  google_contacts: "contacts",
};

export default function SourcesPage() {
  const { data: connectedSources, isLoading, refetch } = useSources();
  const sourcesByCategory = getSourcesByCategory();
  const { toast } = useToast();

  // State for Google Services modal
  const [googleModalOpen, setGoogleModalOpen] = useState(false);
  const [googlePreSelectedService, setGooglePreSelectedService] = useState<
    string | undefined
  >(undefined);

  // State for LinkedIn import modal
  const [linkedInModalOpen, setLinkedInModalOpen] = useState(false);

  // State for Manual Notes modal
  const [manualNotesModalOpen, setManualNotesModalOpen] = useState(false);

  // State for Disconnect confirmation dialog
  const [disconnectDialogOpen, setDisconnectDialogOpen] = useState(false);
  const [sourceToDisconnect, setSourceToDisconnect] = useState<{
    source: SourceConfig;
    dataSource: DataSource;
  } | null>(null);

  // Disconnect mutation
  const disconnectMutation = useDisconnectSource();

  // Track which sources are currently syncing
  const [syncingSourceIds, setSyncingSourceIds] = useState<Set<string>>(new Set());

  // Handle OAuth callback URL parameters
  useEffect(() => {
    const searchParams = new URLSearchParams(window.location.search);
    const oauthSuccess = searchParams.get("oauth_success");
    const oauthError = searchParams.get("oauth_error");
    const errorMessage = searchParams.get("error_message");

    if (oauthSuccess === "true") {
      // Refetch sources to get the newly connected source
      refetch();
      toast({
        title: "Google account connected",
        description: "Your Google services have been connected successfully.",
      });
      // Clear URL params by replacing history state
      window.history.replaceState({}, "", window.location.pathname);
    } else if (oauthError === "true") {
      toast({
        title: "Connection failed",
        description: errorMessage || "Failed to connect Google account. Please try again.",
        variant: "destructive",
      });
      // Clear URL params by replacing history state
      window.history.replaceState({}, "", window.location.pathname);
    }
  }, [refetch, toast]);

  // Handle connect click based on source type
  const handleConnect = (source: SourceConfig) => {
    // Google sources open the Google Services modal
    if (GOOGLE_SOURCE_IDS.includes(source.id)) {
      const googleServiceId = SOURCE_ID_TO_GOOGLE_SERVICE[source.id];
      setGooglePreSelectedService(googleServiceId);
      setGoogleModalOpen(true);
      return;
    }

    // LinkedIn opens the import modal
    if (source.id === "linkedin") {
      setLinkedInModalOpen(true);
      return;
    }

    // Manual Notes opens the notes modal
    if (source.id === "manual_notes") {
      setManualNotesModalOpen(true);
      return;
    }

    console.log("Connect clicked:", source.id);
  };

  // Handle clicking disconnect - opens confirmation dialog
  const handleDisconnect = (source: SourceConfig, dataSource: DataSource) => {
    setSourceToDisconnect({ source, dataSource });
    setDisconnectDialogOpen(true);
  };

  // Handle sync click - triggers sync for a specific source
  const handleSync = async (source: SourceConfig, dataSource: DataSource) => {
    // Add to syncing set
    setSyncingSourceIds((prev) => new Set(prev).add(dataSource.id));

    try {
      await integrationsApi.syncSource(dataSource.id);
      toast({
        title: "Sync started",
        description: `Syncing ${source.name}. This may take a moment.`,
      });
      // Refetch to get updated sync status
      refetch();
    } catch (error) {
      toast({
        title: "Sync failed",
        description: error instanceof Error ? error.message : "Failed to start sync.",
        variant: "destructive",
      });
    } finally {
      // Remove from syncing set after a delay to allow status to update
      setTimeout(() => {
        setSyncingSourceIds((prev) => {
          const next = new Set(prev);
          next.delete(dataSource.id);
          return next;
        });
        // Refetch again to get final status
        refetch();
      }, 2000);
    }
  };

  // Handle confirming disconnect - calls API
  const handleConfirmDisconnect = (deleteData: boolean) => {
    if (!sourceToDisconnect) return;

    disconnectMutation.mutate(
      { sourceId: sourceToDisconnect.dataSource.id, deleteData },
      {
        onSuccess: (result) => {
          setDisconnectDialogOpen(false);
          setSourceToDisconnect(null);
          toast({
            title: "Source disconnected",
            description: result.data_deleted
              ? `${sourceToDisconnect.source.name} has been disconnected and all related data has been deleted.`
              : `${sourceToDisconnect.source.name} has been disconnected successfully.`,
          });
        },
        onError: (error) => {
          toast({
            title: "Failed to disconnect",
            description: error instanceof Error ? error.message : "An error occurred while disconnecting.",
            variant: "destructive",
          });
        },
      }
    );
  };

  // Handle LinkedIn import success
  const handleLinkedInSuccess = () => {
    refetch();
    toast({
      title: "LinkedIn data imported",
      description: "Your LinkedIn profile has been imported successfully.",
    });
  };

  // Handle Manual Notes success
  const handleManualNotesSuccess = () => {
    refetch();
    toast({
      title: "Notes added",
      description: "Your personal notes have been added successfully.",
    });
  };

  return (
    <SidebarLayout>
      <div className="flex flex-col h-full max-w-5xl mx-auto w-full p-4 sm:p-6 md:p-8 space-y-6 sm:space-y-8 overflow-y-auto">
        {/* Hero Section */}
        <div>
          <h1 className="text-xl sm:text-2xl font-bold flex items-center gap-2">
            <Database className="w-5 h-5 sm:w-6 sm:h-6 text-primary shrink-0" />
            Data Sources
          </h1>
          <p className="text-sm sm:text-base text-muted-foreground mt-1">
            Connect your digital life to feed Continuum's memory. Available
            sources can be connected now; others are coming soon.
          </p>
        </div>

        {/* Loading State */}
        {isLoading && (
          <div className="text-center text-muted-foreground py-8">
            Loading sources...
          </div>
        )}

        {/* Category Sections */}
        {!isLoading &&
          CATEGORY_ORDER.map((categoryKey) => {
            const sources = sourcesByCategory[categoryKey];
            const categoryInfo = SOURCE_CATEGORIES[categoryKey];

            // Skip empty categories
            if (sources.length === 0) return null;

            return (
              <SourceCategorySection
                key={categoryKey}
                category={categoryInfo}
              >
                {sources.map((source) => (
                  <SourceCard
                    key={source.id}
                    source={source}
                    connectedSource={findConnectedSource(
                      source,
                      connectedSources
                    )}
                    onConnect={handleConnect}
                    onDisconnect={handleDisconnect}
                  />
                ))}
              </SourceCategorySection>
            );
          })}

        {/* Connected Sources Summary */}
        <ConnectedSourcesList
          connectedSources={connectedSources}
          isLoading={isLoading}
          onDisconnect={handleDisconnect}
          onSync={handleSync}
          syncingSourceIds={syncingSourceIds}
        />
      </div>

      {/* Google Services Modal */}
      <GoogleServicesModal
        open={googleModalOpen}
        onOpenChange={setGoogleModalOpen}
        preSelectedService={googlePreSelectedService}
        connectedSources={connectedSources}
      />

      {/* LinkedIn Import Modal */}
      <LinkedInImportModal
        open={linkedInModalOpen}
        onOpenChange={setLinkedInModalOpen}
        onSuccess={handleLinkedInSuccess}
      />

      {/* Manual Notes Modal */}
      <ManualNotesModal
        open={manualNotesModalOpen}
        onOpenChange={setManualNotesModalOpen}
        onSuccess={handleManualNotesSuccess}
      />

      {/* Disconnect Confirmation Dialog */}
      <DisconnectConfirmDialog
        open={disconnectDialogOpen}
        onOpenChange={(open) => {
          setDisconnectDialogOpen(open);
          if (!open) setSourceToDisconnect(null);
        }}
        sourceName={sourceToDisconnect?.source.name ?? ""}
        onConfirm={handleConfirmDisconnect}
        isDisconnecting={disconnectMutation.isPending}
      />
    </SidebarLayout>
  );
}
