/**
 * Onboarding page for first-time users.
 * Guides users through connecting their data sources and personalization.
 */

import { useState, useEffect, useCallback } from "react";
import { useLocation } from "wouter";
import { Button } from "@/components/ui/button";
import { ArrowRight, Loader2, Check, LogOut } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import {
  useOnboarding,
  useIntegrations,
  useGoogleOAuth,
  useLinkedInImport,
  useManualNotes,
} from "@/hooks/use-onboarding";
import { GoogleSourceCard } from "@/components/onboarding/GoogleSourceCard";
import { LinkedInSourceCard } from "@/components/onboarding/LinkedInSourceCard";
import { ManualNotesCard } from "@/components/onboarding/ManualNotesCard";
import { ProgressIndicator } from "@/components/onboarding/ProgressIndicator";
import { OnboardingChat } from "@/components/onboarding/OnboardingChat";
import { SyncProgressIndicator } from "@/components/onboarding/SyncProgressIndicator";
import { useSyncProgress } from "@/hooks/use-sync-progress";
import { useSyncCompleteToast } from "@/hooks/use-sync-complete-toast";

type OnboardingStep = "welcome" | "sources" | "personalize" | "complete";

export default function OnboardingPage() {
  const [, setLocation] = useLocation();
  const [step, setStep] = useState<OnboardingStep>("welcome");
  const [googleServices, setGoogleServices] = useState<string[]>([
    "gmail",
    "calendar",
    "contacts",
  ]);

  // Hooks
  const { logout, isLoggingOut } = useAuth();
  const { isOnboarded, connectedSources, completeOnboarding, isCompleting } =
    useOnboarding();
  const { integrations, refetch: refetchIntegrations } = useIntegrations();
  const { startOAuth, isRedirecting } = useGoogleOAuth();
  const {
    importLinkedIn,
    isImporting: isImportingLinkedIn,
    error: linkedInError,
  } = useLinkedInImport();
  const {
    addNotes,
    isAdding: isAddingNotes,
    error: notesError,
  } = useManualNotes();

  // Sync progress hooks (only enabled during personalize step)
  const { showSyncCompleteToast, showSyncErrorToast } = useSyncCompleteToast();
  const {
    isSyncing,
    isComplete: isSyncComplete,
    hasErrors: hasSyncErrors,
    totalSources,
    progress: syncProgress,
  } = useSyncProgress({
    enabled: step === "personalize",
    onComplete: showSyncCompleteToast,
    onError: showSyncErrorToast,
  });

  // Check for OAuth callback parameters
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const googleConnected = params.get("google_connected");

    if (googleConnected === "true") {
      // Clear URL params
      window.history.replaceState({}, "", "/onboarding");
      // Refetch integrations
      refetchIntegrations();
      // Move to sources step to show success
      setStep("sources");
    } else if (googleConnected === "false") {
      const error = params.get("error");
      console.error("Google OAuth failed:", error);
      window.history.replaceState({}, "", "/onboarding");
    }
  }, [refetchIntegrations]);

  // Redirect if already onboarded
  useEffect(() => {
    if (isOnboarded) {
      setLocation("/");
    }
  }, [isOnboarded, setLocation]);

  // Check if user has at least one source connected
  const hasConnectedSource =
    connectedSources.length > 0 || integrations.length > 0;

  // Handle moving from sources to personalize step
  const handleContinueToPersonalize = () => {
    if (hasConnectedSource) {
      setStep("personalize");
    }
  };

  // Handle completing onboarding chat
  const handleChatComplete = useCallback(() => {
    completeOnboarding(undefined, {
      onSuccess: () => {
        setStep("complete");
        setTimeout(() => setLocation("/"), 2000);
      },
    });
  }, [completeOnboarding, setLocation]);

  // Handle Google OAuth
  const handleGoogleConnect = () => {
    startOAuth(googleServices);
  };

  // Handle LinkedIn import
  const handleLinkedInImport = (content: string, importType: string) => {
    importLinkedIn(
      { content, importType },
      {
        onSuccess: () => {
          refetchIntegrations();
        },
      }
    );
  };

  // Handle manual notes
  const handleAddNotes = (content: string) => {
    addNotes(content, {
      onSuccess: () => {
        refetchIntegrations();
      },
    });
  };

  // Check if a source type is connected
  const isSourceConnected = (sourceType: string): boolean => {
    return (
      connectedSources.includes(sourceType) ||
      integrations.some((i) => i.sourceType === sourceType)
    );
  };

  return (
    <div className="min-h-screen bg-background text-foreground flex items-center justify-center p-4">
      {/* Background Gradients */}
      <div className="fixed inset-0 z-0 pointer-events-none">
        <div className="absolute top-0 left-1/4 w-[500px] h-[500px] bg-primary/10 rounded-full blur-[100px]" />
        <div className="absolute bottom-0 right-1/4 w-[500px] h-[500px] bg-purple-500/10 rounded-full blur-[100px]" />
      </div>

      {/* Logout Button */}
      <div className="fixed top-4 right-4 z-20">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => logout()}
          disabled={isLoggingOut}
          className="text-muted-foreground hover:text-foreground"
        >
          {isLoggingOut ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <>
              <LogOut className="w-4 h-4 mr-2" />
              Sign Out
            </>
          )}
        </Button>
      </div>

      <div className="relative z-10 w-full max-w-2xl">
        {/* Progress indicator */}
        <ProgressIndicator
          steps={["Welcome", "Connect Sources", "Personalize", "Complete"]}
          currentStep={
            step === "welcome"
              ? 0
              : step === "sources"
                ? 1
                : step === "personalize"
                  ? 2
                  : 3
          }
        />

        {/* Welcome step */}
        {step === "welcome" && (
          <div className="bg-card border border-border rounded-2xl p-8 text-center">
            <h1 className="text-3xl font-bold mb-4">Welcome to Continuum</h1>
            <p className="text-muted-foreground mb-6">
              Continuum is your personal knowledge assistant. It learns from
              your data to help you recall important information about the
              people and organizations in your life.
            </p>
            <p className="text-muted-foreground mb-8">
              To get started, connect at least one data source so Continuum can
              begin learning about your world.
            </p>
            <Button
              size="lg"
              className="rounded-full px-8"
              onClick={() => setStep("sources")}
            >
              Get Started <ArrowRight className="ml-2 w-4 h-4" />
            </Button>
          </div>
        )}

        {/* Sources step */}
        {step === "sources" && (
          <div className="space-y-4">
            <div className="bg-card border border-border rounded-2xl p-6">
              <h2 className="text-2xl font-bold mb-2">
                Connect Your Data Sources
              </h2>
              <p className="text-muted-foreground mb-6">
                Connect at least one source to continue. You can always add more
                later.
              </p>

              {/* Google Source Card */}
              <GoogleSourceCard
                selectedServices={googleServices}
                onServicesChange={setGoogleServices}
                onConnect={handleGoogleConnect}
                isConnecting={isRedirecting}
                connectedServices={integrations
                  .filter((i) => i.sourceType.startsWith("google_"))
                  .map((i) => i.sourceType.replace("google_", ""))}
              />

              {/* LinkedIn Source Card */}
              <LinkedInSourceCard
                onImport={handleLinkedInImport}
                isImporting={isImportingLinkedIn}
                isConnected={isSourceConnected("linkedin_import")}
                error={linkedInError?.message}
              />

              {/* Manual Notes Card */}
              <ManualNotesCard
                onAdd={handleAddNotes}
                isAdding={isAddingNotes}
                isConnected={isSourceConnected("manual_notes")}
                error={notesError?.message}
              />
            </div>

            {/* Continue button */}
            <div className="flex justify-end">
              <Button
                size="lg"
                className="rounded-full px-8"
                onClick={handleContinueToPersonalize}
                disabled={!hasConnectedSource}
              >
                Continue <ArrowRight className="ml-2 w-4 h-4" />
              </Button>
            </div>

            {!hasConnectedSource && (
              <p className="text-center text-yellow-500 text-sm">
                Please connect at least one data source to continue.
              </p>
            )}
          </div>
        )}

        {/* Personalize step */}
        {step === "personalize" && (
          <div className="space-y-4">
            {/* Sync Progress Card */}
            <div className="bg-card border border-border rounded-2xl p-6">
              <h2 className="text-xl font-bold mb-4">Data Sync Status</h2>
              <SyncProgressIndicator
                isSyncing={isSyncing}
                isComplete={isSyncComplete}
                hasErrors={hasSyncErrors}
                totalSources={totalSources}
                sourcesCompleted={syncProgress?.sourcesCompleted ?? 0}
                sourcesError={syncProgress?.sourcesError ?? 0}
              />
            </div>

            {/* Onboarding Chat Card */}
            <div className="bg-card border border-border rounded-2xl overflow-hidden h-[500px]">
              <OnboardingChat onComplete={handleChatComplete} />
            </div>

            {/* Skip button */}
            <div className="flex justify-end">
              <Button
                variant="ghost"
                size="sm"
                onClick={handleChatComplete}
                disabled={isCompleting}
                className="text-muted-foreground hover:text-foreground"
              >
                {isCompleting ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    Completing...
                  </>
                ) : (
                  <>Skip for now</>
                )}
              </Button>
            </div>
          </div>
        )}

        {/* Complete step */}
        {step === "complete" && (
          <div className="bg-card border border-border rounded-2xl p-8 text-center">
            <div className="w-16 h-16 bg-green-500/20 rounded-full flex items-center justify-center mx-auto mb-4">
              <Check className="w-8 h-8 text-green-500" />
            </div>
            <h2 className="text-2xl font-bold mb-2">You're All Set!</h2>
            <p className="text-muted-foreground mb-4">
              Continuum is now learning from your connected sources. This may
              take a few minutes.
            </p>
            <p className="text-muted-foreground text-sm">
              Redirecting to dashboard...
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
