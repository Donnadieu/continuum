/**
 * Onboarding page for first-time users.
 * Guides users through connecting their data sources.
 */

import { useState, useEffect } from "react";
import { useLocation } from "wouter";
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

type OnboardingStep = "welcome" | "sources" | "complete";

export default function OnboardingPage() {
  const [, setLocation] = useLocation();
  const [step, setStep] = useState<OnboardingStep>("welcome");
  const [googleServices, setGoogleServices] = useState<string[]>([
    "gmail",
    "calendar",
    "contacts",
  ]);

  // Hooks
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

  // Handle completing onboarding
  const handleComplete = () => {
    if (hasConnectedSource) {
      completeOnboarding(undefined, {
        onSuccess: () => {
          setStep("complete");
          setTimeout(() => setLocation("/"), 2000);
        },
      });
    }
  };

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
    <div className="min-h-screen bg-gradient-to-b from-gray-900 to-gray-800 flex items-center justify-center p-4">
      <div className="w-full max-w-2xl">
        {/* Progress indicator */}
        <ProgressIndicator
          steps={["Welcome", "Connect Sources", "Complete"]}
          currentStep={
            step === "welcome" ? 0 : step === "sources" ? 1 : 2
          }
        />

        {/* Welcome step */}
        {step === "welcome" && (
          <div className="bg-gray-800 rounded-lg p-8 text-center">
            <h1 className="text-3xl font-bold text-white mb-4">
              Welcome to Continuum
            </h1>
            <p className="text-gray-300 mb-6">
              Continuum is your personal knowledge assistant. It learns from
              your data to help you recall important information about the
              people and organizations in your life.
            </p>
            <p className="text-gray-400 mb-8">
              To get started, connect at least one data source so Continuum can
              begin learning about your world.
            </p>
            <button
              onClick={() => setStep("sources")}
              className="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition-colors"
            >
              Get Started
            </button>
          </div>
        )}

        {/* Sources step */}
        {step === "sources" && (
          <div className="space-y-4">
            <div className="bg-gray-800 rounded-lg p-6">
              <h2 className="text-2xl font-bold text-white mb-2">
                Connect Your Data Sources
              </h2>
              <p className="text-gray-400 mb-6">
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
              <button
                onClick={handleComplete}
                disabled={!hasConnectedSource || isCompleting}
                className={`px-6 py-3 rounded-lg font-medium transition-colors ${
                  hasConnectedSource
                    ? "bg-blue-600 hover:bg-blue-700 text-white"
                    : "bg-gray-700 text-gray-400 cursor-not-allowed"
                }`}
              >
                {isCompleting ? "Completing..." : "Continue to Continuum"}
              </button>
            </div>

            {!hasConnectedSource && (
              <p className="text-center text-amber-400 text-sm">
                Please connect at least one data source to continue.
              </p>
            )}
          </div>
        )}

        {/* Complete step */}
        {step === "complete" && (
          <div className="bg-gray-800 rounded-lg p-8 text-center">
            <div className="w-16 h-16 bg-green-600 rounded-full flex items-center justify-center mx-auto mb-4">
              <svg
                className="w-8 h-8 text-white"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M5 13l4 4L19 7"
                />
              </svg>
            </div>
            <h2 className="text-2xl font-bold text-white mb-2">
              You're All Set!
            </h2>
            <p className="text-gray-300 mb-4">
              Continuum is now learning from your connected sources. This may
              take a few minutes.
            </p>
            <p className="text-gray-400">Redirecting to dashboard...</p>
          </div>
        )}
      </div>
    </div>
  );
}
