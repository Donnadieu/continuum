/**
 * Sources step component for onboarding.
 */

import { Button } from "@/components/ui/button";
import { ArrowRight } from "lucide-react";
import { GoogleSourceCard } from "@/components/onboarding/GoogleSourceCard";
import { LinkedInSourceCard } from "@/components/onboarding/LinkedInSourceCard";
import { ManualNotesCard } from "@/components/onboarding/ManualNotesCard";
import type { DataSource } from "@/types";

interface SourcesStepProps {
  googleServices: string[];
  setGoogleServices: (services: string[]) => void;
  onGoogleConnect: () => void;
  isRedirecting: boolean;
  integrations: DataSource[];
  onLinkedInImport: (content: string, importType: string) => void;
  isImportingLinkedIn: boolean;
  linkedInError?: string;
  isLinkedInConnected: boolean;
  onAddNotes: (content: string) => void;
  isAddingNotes: boolean;
  notesError?: string;
  isNotesConnected: boolean;
  hasConnectedSource: boolean;
  onContinue: () => void;
}

export function SourcesStep({
  googleServices,
  setGoogleServices,
  onGoogleConnect,
  isRedirecting,
  integrations,
  onLinkedInImport,
  isImportingLinkedIn,
  linkedInError,
  isLinkedInConnected,
  onAddNotes,
  isAddingNotes,
  notesError,
  isNotesConnected,
  hasConnectedSource,
  onContinue,
}: SourcesStepProps) {
  return (
    <div className="space-y-4">
      <div className="bg-card border border-border rounded-2xl p-6">
        <h2 className="text-2xl font-bold mb-2">Connect Your Data Sources</h2>
        <p className="text-muted-foreground mb-6">
          Connect at least one source to continue. You can always add more
          later.
        </p>

        {/* Google Source Card */}
        <GoogleSourceCard
          selectedServices={googleServices}
          onServicesChange={setGoogleServices}
          onConnect={onGoogleConnect}
          isConnecting={isRedirecting}
          connectedServices={integrations
            .filter((i) => i.sourceType.startsWith("google_"))
            .map((i) => i.sourceType.replace("google_", ""))}
        />

        {/* LinkedIn Source Card */}
        <LinkedInSourceCard
          onImport={onLinkedInImport}
          isImporting={isImportingLinkedIn}
          isConnected={isLinkedInConnected}
          error={linkedInError}
        />

        {/* Manual Notes Card */}
        <ManualNotesCard
          onAdd={onAddNotes}
          isAdding={isAddingNotes}
          isConnected={isNotesConnected}
          error={notesError}
        />
      </div>

      {/* Continue button */}
      <div className="flex justify-end">
        <Button
          size="lg"
          className="rounded-full px-8"
          onClick={onContinue}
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
  );
}
