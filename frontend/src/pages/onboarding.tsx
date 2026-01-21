/**
 * Onboarding page for first-time users.
 * Guides users through connecting their data sources and personalization.
 */

import { useState, useEffect, useCallback } from "react";
import { useLocation } from "wouter";
import { Button } from "@/components/ui/button";
import { Loader2, LogOut } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import {
  useOnboarding,
  useIntegrations,
  useGoogleOAuth,
  useLinkedInImport,
  useManualNotes,
} from "@/hooks/use-onboarding";
import { ProgressIndicator } from "@/components/onboarding/ProgressIndicator";
import {
  WelcomeStep,
  SourcesStep,
  PersonalizeStep,
  CompleteStep,
} from "@/components/onboarding/steps";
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

  // Get current step index for progress indicator
  const stepIndex =
    step === "welcome" ? 0 : step === "sources" ? 1 : step === "personalize" ? 2 : 3;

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
          currentStep={stepIndex}
        />

        {/* Step content */}
        {step === "welcome" && (
          <WelcomeStep onContinue={() => setStep("sources")} />
        )}

        {step === "sources" && (
          <SourcesStep
            googleServices={googleServices}
            setGoogleServices={setGoogleServices}
            onGoogleConnect={handleGoogleConnect}
            isRedirecting={isRedirecting}
            integrations={integrations}
            onLinkedInImport={handleLinkedInImport}
            isImportingLinkedIn={isImportingLinkedIn}
            linkedInError={linkedInError?.message}
            isLinkedInConnected={isSourceConnected("linkedin_import")}
            onAddNotes={handleAddNotes}
            isAddingNotes={isAddingNotes}
            notesError={notesError?.message}
            isNotesConnected={isSourceConnected("manual_notes")}
            hasConnectedSource={hasConnectedSource}
            onContinue={handleContinueToPersonalize}
          />
        )}

        {step === "personalize" && (
          <PersonalizeStep
            isSyncing={isSyncing}
            isSyncComplete={isSyncComplete}
            hasSyncErrors={hasSyncErrors}
            totalSources={totalSources}
            syncProgress={syncProgress}
            onChatComplete={handleChatComplete}
            isCompleting={isCompleting}
          />
        )}

        {step === "complete" && <CompleteStep />}
      </div>
    </div>
  );
}
